from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Table,
    Text,
    create_engine,
    delete,
    func,
    inspect,
    select,
    text,
)
from sqlalchemy.orm import declarative_base

from .settings import get_settings

_settings = get_settings()

URL = _settings.database_url or (f"sqlite:///{Path(__file__).resolve().parent.parent / 'cash2cart.db'}")


def normalize_url(url: str) -> str:
    """Neon/Render hand out postgres:// or postgresql:// URLs. SQLAlchemy 2.1 would then look for the newer
    psycopg (v3) driver, but this project installs psycopg2, so name the driver explicitly."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


URL = normalize_url(URL)

engine = create_engine(
    URL,
    connect_args={"check_same_thread": False, "timeout": 30} if URL.startswith("sqlite") else {},
    pool_pre_ping=True,
)

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    pw_hash = Column(String(255), nullable=False)
    created = Column(DateTime, server_default=func.now())

    # Incrementing this value revokes every previously issued JWT for this user.
    token_version = Column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )


def _t(name, *cols_and_idx):
    return Table(
        name,
        Base.metadata,
        Column("id", Integer, primary_key=True),
        Column(
            "user_id",
            Integer,
            ForeignKey("users.id", ondelete="CASCADE"),
            index=True,
            nullable=False,
        ),
        *cols_and_idx,
    )


TABLES = {
    "sales": _t(
        "sales",
        Column("date", DateTime),
        Column("sku", String(100)),
        Column("quantity", Float),
        Column("unit_price", Float),
        Column("unit_cost", Float),
        Index("ix_sales_user_sku_date", "user_id", "sku", "date"),
    ),
    "inventory": _t(
        "inventory",
        Column("sku", String(100)),
        Column("current_stock", Float),
        Column("lead_time_days", Integer),
    ),
    "expenses": _t(
        "expenses",
        Column("date", DateTime),
        Column("category", String(100)),
        Column("amount", Float),
    ),
    # Optional daily closing stock per product. Used to spot days the shelf was empty.
    "stock_history": _t(
        "stock_history",
        Column("date", DateTime),
        Column("sku", String(100)),
        Column("stock", Float),
        Index("ix_stock_user_sku_date", "user_id", "sku", "date"),
    ),
    # Optional per-product details: display name, GST rate, ordering rules, supplier.
    "products": _t(
        "products",
        Column("sku", String(100)),
        Column("name", String(200)),
        Column("gst_rate", Float),
        Column("moq", Float),
        Column("pack_size", Float),
        Column("lead_time_sd", Float),
        Column("supplier", String(200)),
        Column("supplier_phone", String(30)),
        Column("category", String(100)),
    ),
    # Small per-shop settings (e.g. which festivals matter to this shop).
    "prefs": _t(
        "prefs",
        Column("key", String(100)),
        Column("value", String(2000)),
    ),
    # Background jobs (imports etc). `blob` holds the uploaded file until the job finishes.
    "jobs": _t(
        "jobs",
        Column("kind", String(50), nullable=False),
        Column("status", String(20), nullable=False, server_default="queued"),
        Column("progress", Float, server_default="0"),
        Column("message", String(300)),
        Column("payload", Text),
        Column("result", Text),
        Column("error", String(500)),
        Column("blob", LargeBinary),
        Column("created", DateTime, server_default=func.now()),
        Column("started", DateTime),
        Column("finished", DateTime),
        Index("ix_jobs_status", "status"),
    ),
    # Who changed what, and when (uploads, setting changes, exports).
    "audit_log": _t(
        "audit_log",
        Column("at", DateTime, server_default=func.now()),
        Column("action", String(100)),
        Column("detail", String(500)),
    ),
}


def audit(uid: int, action: str, detail: str = "") -> None:
    """Best effort: an audit failure must never break the request."""
    try:
        with engine.begin() as connection:
            connection.execute(
                TABLES["audit_log"].insert().values(user_id=uid, action=action[:100], detail=detail[:500])
            )
    except Exception:
        pass


def init() -> None:
    """Bring the schema up to date. Alembic owns the schema; create_all is only a fallback when auto_migrate is off."""
    if _settings.auto_migrate:
        from . import migrate

        migrate.upgrade()
    else:
        Base.metadata.create_all(engine)

    if not inspect(engine).has_table("users"):
        raise RuntimeError("users table was not created")


def delete_user(uid: int) -> None:
    """Delete a user and all rows owned by that user."""
    with engine.begin() as connection:
        for table in TABLES.values():
            connection.execute(delete(table).where(table.c.user_id == uid))

        connection.execute(delete(User).where(User.id == uid))


def cleanup_guests(hours: int = 24) -> int:
    if hours < 1:
        raise ValueError("hours must be at least 1")

    cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=hours)

    with engine.begin() as connection:
        ids = [
            row[0]
            for row in connection.execute(
                select(User.id).where(
                    User.email.like("guest-%@demo.local"),
                    User.created < cutoff,
                )
            )
        ]

        if not ids:
            return 0

        for table in TABLES.values():
            connection.execute(delete(table).where(table.c.user_id.in_(ids)))

        connection.execute(delete(User).where(User.id.in_(ids)))

        return len(ids)
