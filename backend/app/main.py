import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from sqlalchemy import text

from . import db, jobs, observability, tasks  # noqa: F401  (tasks registers job handlers)
from .routers import account, analytics, auth, data, imports, items
from .settings import get_settings

observability.setup_logging()
log = logging.getLogger("cash2cart")
settings = get_settings()
db.init()


@asynccontextmanager
async def lifespan(_app):
    jobs.start()  # worker threads + scheduler (guest cleanup, old-job cleanup, ...)
    yield
    jobs.stop()


app = FastAPI(
    title="Cash2Cart",
    lifespan=lifespan,
    docs_url=None if settings.prod else "/docs",
    redoc_url=None,
    openapi_url=None if settings.prod else "/openapi.json",
)
if settings.cors_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
# JSON responses (dashboard, forecast) kaafi chhote ho jayenge
app.add_middleware(GZipMiddleware, minimum_size=800, compresslevel=5)
observability.install(app)
for r in (auth.router, data.router, imports.router, analytics.router, items.router, account.router):
    app.include_router(r)


@app.get("/")
def root():
    return {"name": "Cash2Cart API", "health": "/health"}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/health/ready")
def ready():
    with db.engine.connect() as c:
        c.execute(text("select 1"))
    return {"ok": True, "db": True}
