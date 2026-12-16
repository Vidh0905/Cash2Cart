"""Small background job runner. No Redis, no Celery: jobs live in the `jobs` table and run in threads.

Why this is enough here: the app already runs ONE process (cache and rate limiter are in memory), so a
DB-backed queue plus a couple of threads gives us "upload now, process in the background" and recurring tasks
without new infrastructure. Jobs survive a restart (running jobs are put back in the queue).

    @jobs.handler("import")                 # runs once per enqueue()
    def run(uid, payload, blob, progress): ...

    @jobs.schedule("anomaly-scan", every=3600)   # runs on a timer, for all users
    def scan(): ...
"""

import json
import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from . import db
from .settings import get_settings

log = logging.getLogger("cash2cart")

HANDLERS: dict[str, Callable] = {}
SCHEDULES: list[dict] = []

_stop = threading.Event()
_wake = threading.Event()
_threads: list[threading.Thread] = []


class JobFailed(Exception):
    """Raise from a handler with a message that is safe to show the user."""


def handler(kind: str):
    def deco(fn):
        HANDLERS[kind] = fn
        return fn

    return deco


def schedule(name: str, every: int):
    def deco(fn):
        SCHEDULES[:] = [s for s in SCHEDULES if s["name"] != name]
        SCHEDULES.append({"name": name, "every": every, "fn": fn, "last": 0.0})
        return fn

    return deco


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _table():
    return db.TABLES["jobs"]


def _public(row) -> dict:
    m = row._mapping
    return {
        "id": m["id"],
        "kind": m["kind"],
        "status": m["status"],
        "progress": float(m["progress"] or 0),
        "message": m["message"],
        "result": json.loads(m["result"]) if m["result"] else None,
        "error": m["error"],
        "created": m["created"].isoformat() if m["created"] else None,
        "finished": m["finished"].isoformat() if m["finished"] else None,
    }


_PUBLIC_COLS = ("id", "kind", "status", "progress", "message", "result", "error", "created", "finished")


def _cols():
    t = _table()
    return [t.c[c] for c in _PUBLIC_COLS]


def active_count(uid: int) -> int:
    t = _table()
    with db.engine.connect() as c:
        return c.execute(
            select(func.count()).select_from(t).where(t.c.user_id == uid, t.c.status.in_(("queued", "running")))
        ).scalar_one()


def enqueue(uid: int, kind: str, payload: dict | None = None, blob: bytes | None = None) -> int:
    if kind.split(":")[0] not in HANDLERS:
        raise ValueError(f"unknown job kind: {kind}")
    t = _table()
    with db.engine.begin() as c:
        r = c.execute(
            t.insert().values(
                user_id=uid, kind=kind, status="queued", progress=0.0, payload=json.dumps(payload or {}), blob=blob
            )
        )
        job_id = r.inserted_primary_key[0]
    _wake.set()
    return job_id


def get(uid: int, job_id: int) -> dict | None:
    t = _table()
    with db.engine.connect() as c:
        row = c.execute(select(*_cols()).where(t.c.id == job_id, t.c.user_id == uid)).first()
    return _public(row) if row else None


def recent(uid: int, limit: int = 20) -> list[dict]:
    t = _table()
    with db.engine.connect() as c:
        rows = c.execute(select(*_cols()).where(t.c.user_id == uid).order_by(t.c.id.desc()).limit(limit)).all()
    return [_public(r) for r in rows]


def _claim(job_id: int | None = None):
    """Atomically move one queued job to running. Returns the full row or None."""
    t = _table()
    with db.engine.begin() as c:
        q = select(t.c.id).where(t.c.status == "queued").order_by(t.c.id).limit(1)
        if job_id is not None:
            q = select(t.c.id).where(t.c.id == job_id, t.c.status == "queued")
        row = c.execute(q).first()
        if not row:
            return None
        res = c.execute(
            update(t).where(t.c.id == row[0], t.c.status == "queued").values(status="running", started=_now())
        )
        if res.rowcount != 1:
            return None
        return c.execute(select(t).where(t.c.id == row[0])).first()


def _finish(job_id: int, **values) -> None:
    t = _table()
    with db.engine.begin() as c:
        c.execute(update(t).where(t.c.id == job_id).values(finished=_now(), blob=None, **values))


def _progress(job_id: int):
    t = _table()

    def report(fraction: float, message: str = "") -> None:
        try:
            with db.engine.begin() as c:
                c.execute(
                    update(t)
                    .where(t.c.id == job_id)
                    .values(progress=max(0.0, min(1.0, float(fraction))), message=message[:300])
                )
        except Exception:
            log.exception("job progress update failed")

    return report


def _execute(row) -> None:
    m = row._mapping
    fn = HANDLERS.get(m["kind"].split(":")[0])
    job_id = m["id"]
    try:
        if fn is None:
            raise JobFailed("This kind of job is not supported any more.")
        payload = json.loads(m["payload"] or "{}")
        payload.setdefault("kind", m["kind"])
        result = fn(m["user_id"], payload, m["blob"], _progress(job_id))
        _finish(job_id, status="done", progress=1.0, result=json.dumps(result or {}, default=str))
    except (JobFailed, ValueError) as e:
        _finish(job_id, status="failed", error=str(e)[:500])
    except Exception:
        log.exception("job %s (%s) crashed", job_id, m["kind"])
        _finish(job_id, status="failed", error="Something went wrong while processing. Please try again.")


def run_one(job_id: int | None = None) -> bool:
    row = _claim(job_id)
    if row is None:
        return False
    _execute(row)
    return True


def run_pending(limit: int = 1000) -> int:
    """Run queued jobs on the calling thread until none are left. Used by tests and `?background=false`."""
    n = 0
    while n < limit and run_one():
        n += 1
    return n


def _worker() -> None:
    while not _stop.is_set():
        try:
            if not run_one():
                _wake.wait(3600)
                _wake.clear()
        except Exception:
            log.exception("job worker error")
            _stop.wait(2.0)


def _scheduler() -> None:
    import time

    while not _stop.wait(1.0):
        now = time.monotonic()
        for s in SCHEDULES:
            if s["last"] and now - s["last"] < s["every"]:
                continue
            s["last"] = now
            try:
                s["fn"]()
            except Exception:
                log.exception("scheduled task %s failed", s["name"])


def recover() -> int:
    """After a restart, jobs that were running did not finish: put them back in the queue."""
    t = _table()
    with db.engine.begin() as c:
        return c.execute(update(t).where(t.c.status == "running").values(status="queued", started=None)).rowcount


def cleanup(days: int = 7) -> int:
    t = _table()
    cutoff = _now() - timedelta(days=days)
    with db.engine.begin() as c:
        return c.execute(t.delete().where(t.c.status.in_(("done", "failed")), t.c.finished < cutoff)).rowcount


def start() -> None:
    s = get_settings()
    if not s.jobs_enabled or _threads:
        return
    _stop.clear()
    n = recover()
    if n:
        log.info("re-queued %d interrupted jobs", n)
    for i in range(max(1, s.jobs_workers)):
        th = threading.Thread(target=_worker, name=f"job-worker-{i}", daemon=True)
        th.start()
        _threads.append(th)
    th = threading.Thread(target=_scheduler, name="job-scheduler", daemon=True)
    th.start()
    _threads.append(th)
    _wake.set()


def stop() -> None:
    _stop.set()
    _wake.set()
    for th in _threads:
        th.join(timeout=3)
    _threads.clear()
