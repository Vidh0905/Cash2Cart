"""Business glue shared by routers. State here is in-process: run ONE worker (see README)."""

import json
import logging
import secrets
import threading

import pandas as pd
from fastapi import HTTPException
from sqlalchemy import select

from . import auth, db, festivals, forecast, ingest, sample

log = logging.getLogger("cash2cart")

_cache: dict = {}  # uid -> (key, value)
_ver: dict = {}  # uid -> int, bumped on any data change

# Ek user ke liye forecast ek hi baar bane. Dashboard, insights aur accuracy ek saath aayein
# to baaki do wait karke ready result le lete hain (pehle teeno alag-alag fit karte the).
_locks: dict = {}
_locks_guard = threading.Lock()


def _lock(uid: int, name: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault((uid, name), threading.Lock())


def bump(uid: int) -> None:
    _ver[uid] = _ver.get(uid, 0) + 1
    _cache.pop(uid, None)


def forget(uid: int) -> None:
    _ver.pop(uid, None)
    _cache.pop(uid, None)
    _acc.pop(uid, None)
    with _locks_guard:
        for k in [k for k in _locks if k[0] == uid]:
            _locks.pop(k, None)


def reset_all() -> None:
    _cache.clear()
    _ver.clear()
    _acc.clear()
    with _locks_guard:
        _locks.clear()


def get_festivals(uid: int) -> tuple[str, ...]:
    """Festivals this shop wants in its forecast. Everything is on until the owner changes it."""
    with db.engine.connect() as c:
        row = c.execute(
            select(db.TABLES["prefs"].c.value).where(
                db.TABLES["prefs"].c.user_id == uid, db.TABLES["prefs"].c.key == "festivals"
            )
        ).first()
    if not row:
        return festivals.normalize(None)
    try:
        return festivals.normalize(json.loads(row[0]))
    except ValueError:
        return festivals.normalize(None)


def set_festivals(uid: int, keys) -> tuple[str, ...]:
    chosen = festivals.normalize(keys)
    t = db.TABLES["prefs"]
    with db.engine.begin() as c:
        c.execute(t.delete().where(t.c.user_id == uid, t.c.key == "festivals"))
        c.execute(t.insert().values(user_id=uid, key="festivals", value=json.dumps(list(chosen))))
    bump(uid)
    return chosen


def stockouts(uid: int) -> dict:
    """{sku: [dates the shelf was empty]} from the optional stock history file."""
    sh = ingest.load("stock_history", uid)
    if sh is None:
        return {}
    out = sh[sh.stock <= 0].groupby("sku").date.apply(list)
    return {k: v for k, v in out.items()}


def products(uid: int) -> dict:
    """{sku: {name, category, gst_rate, moq, pack_size, lead_time_sd, supplier, ...}} (missing values dropped)."""
    df = ingest.load("products", uid)
    if df is None:
        return {}
    return {r["sku"]: {k: v for k, v in r.items() if k != "sku" and pd.notna(v)} for r in df.to_dict("records")}


def state(uid: int, horizon: int, festivals_on=None):
    fest = tuple(festivals_on) if festivals_on is not None else get_festivals(uid)
    key = (_ver.get(uid, 0), horizon, fest)
    hit = _cache.get(uid)
    if hit and hit[0] == key:
        return hit[1]
    with _lock(uid, "state"):
        # lock milne tak koi aur ye kaam kar chuka ho sakta hai
        key = (_ver.get(uid, 0), horizon, fest)
        hit = _cache.get(uid)
        if hit and hit[0] == key:
            return hit[1]
        sales = ingest.load("sales", uid)
        if sales is None:
            raise HTTPException(409, "upload sales data first (or load demo data)")
        fc = _forecast(sales, horizon, fest, stockouts(uid))
        val = (sales, fc, forecast.prices(sales))
        if len(_cache) > 200:
            _cache.pop(next(iter(_cache)))
        _cache[uid] = (key, val)
        return val


_acc: dict = {}  # uid -> (version, result)


def accuracy(uid: int) -> dict:
    ver = _ver.get(uid, 0)
    hit = _acc.get(uid)
    if hit and hit[0] == ver:
        return hit[1]
    with _lock(uid, "acc"):
        ver = _ver.get(uid, 0)
        hit = _acc.get(uid)
        if hit and hit[0] == ver:
            return hit[1]
        sales = ingest.load("sales", uid)
        if sales is None:
            raise HTTPException(409, "upload sales data first (or load demo data)")
        res = forecast.accuracy_words(sales, stockouts(uid))
        if len(_acc) > 200:
            _acc.pop(next(iter(_acc)))
        _acc[uid] = (ver, res)
        return res


def prewarm(uid: int, horizon: int = 90) -> None:
    """Demo shuru hote hi forecast peeche background mein bana lo.
    Jab tak browser dashboard page kholta hai, result taiyaar milta hai."""

    def work():
        try:
            state(uid, horizon)
            pass
        except Exception:
            log.debug("prewarm skipped for user %s", uid, exc_info=True)

    threading.Thread(target=work, daemon=True, name=f"prewarm-{uid}").start()


def new_user(email: str, password: str) -> int:
    with db.engine.begin() as c:
        if c.execute(select(db.User.id).where(db.User.email == email)).first():
            raise HTTPException(409, "email already registered")
        r = c.execute(db.User.__table__.insert().values(email=email, pw_hash=auth.hash_pw(password)))
        return r.inserted_primary_key[0]


def new_guest() -> int:
    uid = new_user(f"guest-{secrets.token_hex(6)}@demo.local", secrets.token_urlsafe(16))
    load_demo(uid)
    return uid


def load_demo(uid: int) -> int:
    s, i, e = sample.generate(n_skus=12, days=400)
    for k, d in (("sales", s), ("inventory", i), ("expenses", e.assign(amount=e.amount * 0.4))):
        ingest.save(k, d, uid)
    ingest.save_products(sample.products(12), uid)
    bump(uid)
    return len(s)


def actions(plan, cf) -> list[dict]:
    out = []
    if cf["runway_days"] is not None:
        days = cf["runway_days"]
        when = f"in {days} days" if days > 0 else "today"
        msg = f"Your cash will run out {when}. Cut spending or delay supplier orders."
        out.append({"level": "danger", "text": msg})
    for p in plan:
        who = f"{p['name']} ({p['sku']})" if p.get("name") else p["sku"]
        if p["status"] == "critical":
            when = f"on {p['stockout_date']}" if p["stockout_date"] else "very soon"
            msg = f"Order {p['order_qty']} units of {who} today. You will run out of stock {when}."
            out.append({"level": "danger", "text": msg})
        elif p["status"] == "reorder":
            msg = f"Order {p['order_qty']} units of {who} this week. Stock is getting low."
            out.append({"level": "warn", "text": msg})
    if not out:
        out.append({"level": "info", "text": "Nothing urgent. Your stock and cash look healthy."})
    return out[:5]


_memo: dict = {}
_memo_lock = threading.Lock()


def _forecast(sales, horizon, fest, out):
    """Same data gives the same forecast, so demo guests share one result."""
    import hashlib

    rows = sales.sort_values(["sku", "date"])
    digest = hashlib.sha1(pd.util.hash_pandas_object(rows, index=False).values.tobytes()).hexdigest()
    key = (digest, horizon, fest, repr(out))
    with _memo_lock:
        if key not in _memo:
            if len(_memo) >= 8:
                _memo.pop(next(iter(_memo)))
            _memo[key] = forecast.forecast_all(sales, horizon, fest, out)
        return _memo[key]
