import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select, update

from .. import auth, db, mailer, services
from ..ratelimit import Limiter
from ..schemas import (
    AuthOut,
    Creds,
    Forgot,
    MeOut,
    OkOut,
    Reset,
    SignupCreds,
)
from ..settings import get_settings

log = logging.getLogger("cash2cart")

router = APIRouter(prefix="/api", tags=["auth"])

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

RL_SIGNUP = Limiter(10, 60, "signup")
RL_LOGIN = Limiter(30, 60, "login")
RL_GUEST = Limiter(30, 60, "guest")
RL_FORGOT = Limiter(5, 60, "forgot")
RL_RESET = Limiter(5, 60, "reset")


def _auth_body(token: str, email: str) -> dict:
    # Cookie is the real login. Token in body only when EXPOSE_TOKEN is on.
    body = {"email": email}

    if get_settings().expose_token:
        body["token"] = token

    return body


def _user_row(email: str):
    with db.engine.connect() as connection:
        return connection.execute(
            select(
                db.User.id,
                db.User.pw_hash,
            ).where(db.User.email == email)
        ).first()


@router.post("/signup", response_model=AuthOut, response_model_exclude_none=True)
def signup(
    c: SignupCreds,
    res: Response,
    _rl=Depends(RL_SIGNUP),
):
    email = c.email.strip().lower()

    if not EMAIL.match(email) or email.endswith("@demo.local"):
        raise HTTPException(422, "invalid email")

    uid = services.new_user(email, c.password)

    token = auth.make_token(uid)
    auth.set_cookie(res, token)

    return _auth_body(token, email)


@router.post("/login", response_model=AuthOut, response_model_exclude_none=True)
def login(
    c: Creds,
    res: Response,
    _rl=Depends(RL_LOGIN),
):
    email = c.email.strip().lower()
    row = _user_row(email)

    stored_hash = row.pw_hash if row else auth.DUMMY_HASH
    password_ok = auth.check_pw(c.password, stored_hash)

    if not row or not password_ok:
        raise HTTPException(401, "wrong email or password")

    token = auth.make_token(row.id)
    auth.set_cookie(res, token)

    return _auth_body(token, email)


@router.post("/guest", response_model=AuthOut, response_model_exclude_none=True)
def guest(
    res: Response,
    _rl=Depends(RL_GUEST),
):
    uid = services.new_guest()
    services.prewarm(uid)  # forecast background mein shuru, dashboard khulne tak ready

    token = auth.make_token(uid)
    auth.set_cookie(res, token)

    return _auth_body(token, "demo guest")


@router.post("/logout", response_model=OkOut)
def logout(
    res: Response,
    uid: int = Depends(auth.current_user),
):
    # Revokes bearer tokens and cookies issued before this logout.
    auth.bump_token_version(uid)
    auth.clear_cookie(res)

    return {"ok": True}


@router.post("/forgot", response_model=OkOut)
def forgot(
    f: Forgot,
    _rl=Depends(RL_FORGOT),
):
    email = f.email.strip().lower()

    if not EMAIL.match(email):
        # Same response as unknown accounts to avoid account enumeration.
        return {"ok": True}

    row = _user_row(email)

    if row:
        link = f"{get_settings().app_url}/reset?token={auth.reset_token(row.id, row.pw_hash)}"

        try:
            mailer.send(
                email,
                "Reset your Cash2Cart password",
                f"Open this link (valid for 30 minutes):\n{link}\n",
            )
        except Exception:
            log.exception("reset mail failed")

    return {"ok": True}


@router.post("/reset", response_model=OkOut)
def reset(
    r: Reset,
    _rl=Depends(RL_RESET),
):
    try:
        uid, password_fingerprint = auth.read_reset(r.token)
    except Exception:
        raise HTTPException(400, "invalid or expired link")

    with db.engine.begin() as connection:
        row = connection.execute(select(db.User.pw_hash).where(db.User.id == uid)).first()

        if not row:
            raise HTTPException(400, "invalid or expired link")

        if auth.fingerprint(row.pw_hash) != password_fingerprint:
            raise HTTPException(400, "invalid or expired link")

        # Compare-and-update prevents two concurrent uses of the same reset
        # token from both changing the password.
        result = connection.execute(
            update(db.User)
            .where(
                db.User.id == uid,
                db.User.pw_hash == row.pw_hash,
            )
            .values(
                pw_hash=auth.hash_pw(r.password),
                token_version=db.User.token_version + 1,
            )
        )

        if result.rowcount != 1:
            raise HTTPException(400, "invalid or expired link")

    services.forget(uid)

    return {"ok": True}


@router.get("/me", response_model=MeOut)
def me(
    uid: int = Depends(auth.current_user),
):
    with db.engine.connect() as connection:
        row = connection.execute(select(db.User.email).where(db.User.id == uid)).first()

    if not row:
        raise HTTPException(401, "user not found")

    return {"email": row.email}


@router.delete("/account", response_model=OkOut)
def delete_account(
    res: Response,
    uid: int = Depends(auth.current_user),
):
    db.delete_user(uid)
    services.forget(uid)
    auth.clear_cookie(res)

    return {"ok": True}
