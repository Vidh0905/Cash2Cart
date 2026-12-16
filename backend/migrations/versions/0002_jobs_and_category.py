"""part 1: background jobs table + products.category

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if "category" not in {c["name"] for c in insp.get_columns("products")}:
        with op.batch_alter_table("products") as batch:
            batch.add_column(sa.Column("category", sa.String(100)))

    if not insp.has_table("jobs"):
        op.create_table(
            "jobs",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("kind", sa.String(50), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
            sa.Column("progress", sa.Float, server_default="0"),
            sa.Column("message", sa.String(300)),
            sa.Column("payload", sa.Text),
            sa.Column("result", sa.Text),
            sa.Column("error", sa.String(500)),
            sa.Column("blob", sa.LargeBinary),
            sa.Column("created", sa.DateTime, server_default=sa.func.now()),
            sa.Column("started", sa.DateTime),
            sa.Column("finished", sa.DateTime),
        )
        op.create_index("ix_jobs_user_id", "jobs", ["user_id"])
        op.create_index("ix_jobs_status", "jobs", ["status"])


def downgrade() -> None:
    op.drop_table("jobs")
    with op.batch_alter_table("products") as batch:
        batch.drop_column("category")
