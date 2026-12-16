import json
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .settings import get_settings

log = logging.getLogger("cash2cart")
_EXTRA = ("request_id", "method", "path", "status", "ms")
_UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        d = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        d.update({k: getattr(record, k) for k in _EXTRA if hasattr(record, k)})
        if record.exc_info:
            d["exc"] = self.formatException(record.exc_info)
        return json.dumps(d)


def setup_logging() -> None:
    h = logging.StreamHandler()
    h.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [h]
    root.setLevel(logging.INFO)


def _err(status: int, code: str, message: str, detail=None, rid: str | None = None) -> JSONResponse:
    # "detail" kept so the existing frontend (lib/api.ts) keeps working
    body = {"detail": detail if detail is not None else message, "code": code, "message": message}
    if rid:
        body["request_id"] = rid
    return JSONResponse(body, status_code=status)


def install(app: FastAPI) -> None:
    s = get_settings()

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        request.state.rid = rid
        t0 = time.perf_counter()
        # CSRF defence in depth on top of SameSite=Lax: browsers always send Origin on cross-site POSTs
        origin = request.headers.get("origin")
        if request.method in _UNSAFE and origin and origin.rstrip("/") not in s.allowed_origins:
            res = _err(403, "bad_origin", "origin not allowed", rid=rid)
        else:
            res = await call_next(request)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        res.headers["x-request-id"] = rid
        log.info(
            "request",
            extra={
                "request_id": rid,
                "method": request.method,
                "path": request.url.path,
                "status": res.status_code,
                "ms": ms,
            },
        )
        return res

    @app.exception_handler(StarletteHTTPException)
    async def http_exc(request: Request, exc: StarletteHTTPException):
        msg = exc.detail if isinstance(exc.detail, str) else "request failed"
        res = _err(exc.status_code, f"http_{exc.status_code}", msg, rid=getattr(request.state, "rid", None))
        for k, v in (exc.headers or {}).items():
            res.headers[k] = v
        return res

    @app.exception_handler(RequestValidationError)
    async def validation_exc(request: Request, exc: RequestValidationError):
        errs = [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
        msg = errs[0]["msg"] if errs else "invalid request"
        return _err(422, "validation_error", msg, detail=errs, rid=getattr(request.state, "rid", None))

    @app.exception_handler(Exception)
    async def crash(request: Request, exc: Exception):
        rid = getattr(request.state, "rid", None)
        log.exception("unhandled error", extra={"request_id": rid, "path": request.url.path})
        return _err(500, "internal_error", "internal error", rid=rid)
