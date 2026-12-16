import base64
import hashlib
import hmac
import os
import time

import jwt
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update

from . import db
from .settings import get_settings

_settings = get_settings()

SECRET = _settings.jwt_secret
PROD = _settings.prod

TTL = 7 * 24 * 60 * 60
RESET_TTL = 30 * 60

COOKIE = "c2c_token"

bearer = HTTPBearer(auto_error=False)


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
    )


def hash_pw(password: str) -> str:
    salt = os.urandom(16)
    derived = _scrypt(password, salt)
    return base64.b64encode(salt + derived).decode("ascii")


def check_pw(password: str, stored: str) -> bool:
    try:
        raw = base64.b64decode(stored, validate=True)

        # 16-byte salt + 64-byte scrypt result.
        if len(raw) != 80:
            return False

        expected = _scrypt(password, raw[:16])
        return hmac.compare_digest(raw[16:], expected)

    except (ValueError, TypeError, UnicodeError):
        return False


# Run a real scrypt check for unknown emails to reduce timing differences.
DUMMY_HASH = hash_pw("not-a-real-password")


def get_token_version(uid: int) -> int | None:
    with db.engine.connect() as connection:
        value = connection.execute(select(db.User.token_version).where(db.User.id == uid)).scalar_one_or_none()

    return value


def bump_token_version(uid: int) -> None:
    """Revoke all previously issued access tokens for this user."""
    with db.engine.begin() as connection:
        result = connection.execute(
            update(db.User).where(db.User.id == uid).values(token_version=db.User.token_version + 1)
        )

        if result.rowcount != 1:
            raise HTTPException(401, "user not found")


def make_token(uid: int) -> str:
    version = get_token_version(uid)

    if version is None:
        raise HTTPException(401, "user not found")

    payload = {
        "sub": str(uid),
        "ver": version,
        "iat": int(time.time()),
        "exp": int(time.time()) + TTL,
    }

    return jwt.encode(payload, SECRET, algorithm="HS256")


def fingerprint(pw_hash: str) -> str:
    return hashlib.sha256(pw_hash.encode("utf-8")).hexdigest()[:16]


def reset_token(uid: int, pw_hash: str) -> str:
    """Create a reset token invalidated by any password change."""
    payload = {
        "sub": str(uid),
        "pur": "reset",
        "pf": fingerprint(pw_hash),
        "iat": int(time.time()),
        "exp": int(time.time()) + RESET_TTL,
    }

    return jwt.encode(payload, SECRET, algorithm="HS256")


def read_reset(token: str) -> tuple[int, str]:
    payload = jwt.decode(
        token,
        SECRET,
        algorithms=["HS256"],
    )

    if payload.get("pur") != "reset":
        raise ValueError("not a reset token")

    return int(payload["sub"]), str(payload["pf"])


def set_cookie(res: Response, token: str) -> None:
    res.set_cookie(
        key=COOKIE,
        value=token,
        max_age=TTL,
        httponly=True,
        secure=PROD,
        samesite="lax",
        path="/",
    )


def clear_cookie(res: Response) -> None:
    res.delete_cookie(
        key=COOKIE,
        path="/",
        httponly=True,
        secure=PROD,
        samesite="lax",
    )


def current_user(
    request: Request,
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> int:
    token = cred.credentials if cred else request.cookies.get(COOKIE)

    if not token:
        raise HTTPException(401, "login required")

    try:
        payload = jwt.decode(
            token,
            SECRET,
            algorithms=["HS256"],
        )

        # Access tokens must not be password-reset tokens.
        if payload.get("pur"):
            raise ValueError("wrong token purpose")

        uid = int(payload["sub"])
        token_version = int(payload["ver"])

        current_version = get_token_version(uid)

        if current_version is None or token_version != current_version:
            raise ValueError("revoked token")

        return uid

    except Exception:
        raise HTTPException(401, "invalid, expired, or revoked token")
