"""Alembic environment. Uses the app's own engine so DATABASE_URL is the single source of truth."""

from alembic import context

from app import db

target_metadata = db.Base.metadata


def _run(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=connection.dialect.name == "sqlite",
        compare_type=False,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # app.migrate.upgrade() hands us a ready connection; the alembic CLI does not.
    existing = context.config.attributes.get("connection")
    if existing is not None:
        _run(existing)
        return
    with db.engine.begin() as connection:
        _run(connection)


if context.is_offline_mode():
    raise RuntimeError("Offline (--sql) mode is not supported. Run migrations against a database.")
run_migrations_online()
