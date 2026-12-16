"""baseline: the schema Cash2Cart MVP v2 shipped with

Idempotent on purpose: databases created by the old `create_all()` already have these tables,
so each one is created only if missing. Those databases then get stamped and move on to 0002.

Revision ID: 0001
Revises:
Create Date: 2026-12-09
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _owned(name: str, *cols, idx=()):
    """A per-user table: id + user_id (cascade) + the given columns."""
    insp = sa.inspect(op.get_bind())
    if insp.has_table(name):
        return
    op.create_table(
        name,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        *cols,
    )
    op.create_index(f"ix_{name}_user_id", name, ["user_id"])
    for index_name, columns in idx:
        op.create_index(index_name, name, columns)


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if not insp.has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("pw_hash", sa.String(255), nullable=False),
            sa.Column("created", sa.DateTime, server_default=sa.func.now()),
            sa.Column("token_version", sa.Integer, nullable=False, server_default=sa.text("0")),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)
    elif "token_version" not in {c["name"] for c in insp.get_columns("users")}:
        op.add_column("users", sa.Column("token_version", sa.Integer, nullable=False, server_default=sa.text("0")))

    _owned(
        "sales",
        sa.Column("date", sa.DateTime),
        sa.Column("sku", sa.String(100)),
        sa.Column("quantity", sa.Float),
        sa.Column("unit_price", sa.Float),
        sa.Column("unit_cost", sa.Float),
        idx=[("ix_sales_user_sku_date", ["user_id", "sku", "date"])],
    )
    _owned(
        "inventory",
        sa.Column("sku", sa.String(100)),
        sa.Column("current_stock", sa.Float),
        sa.Column("lead_time_days", sa.Integer),
    )
    _owned(
        "expenses",
        sa.Column("date", sa.DateTime),
        sa.Column("category", sa.String(100)),
        sa.Column("amount", sa.Float),
    )
    _owned(
        "stock_history",
        sa.Column("date", sa.DateTime),
        sa.Column("sku", sa.String(100)),
        sa.Column("stock", sa.Float),
        idx=[("ix_stock_user_sku_date", ["user_id", "sku", "date"])],
    )
    _owned(
        "products",
        sa.Column("sku", sa.String(100)),
        sa.Column("name", sa.String(200)),
        sa.Column("gst_rate", sa.Float),
        sa.Column("moq", sa.Float),
        sa.Column("pack_size", sa.Float),
        sa.Column("lead_time_sd", sa.Float),
        sa.Column("supplier", sa.String(200)),
        sa.Column("supplier_phone", sa.String(30)),
    )
    _owned("prefs", sa.Column("key", sa.String(100)), sa.Column("value", sa.String(2000)))
    _owned(
        "audit_log",
        sa.Column("at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("action", sa.String(100)),
        sa.Column("detail", sa.String(500)),
    )


def downgrade() -> None:
    for name in ("audit_log", "prefs", "products", "stock_history", "expenses", "inventory", "sales", "users"):
        op.drop_table(name)
