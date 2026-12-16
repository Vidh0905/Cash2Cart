"""Run Alembic migrations from code (startup, tests) or from the CLI: `alembic upgrade head`."""

from pathlib import Path

from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parent.parent


def _config(connection) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["connection"] = connection
    return cfg


def upgrade(revision: str = "head", engine=None) -> None:
    """Upgrade the schema. Safe on empty databases and on databases that predate Alembic."""
    from . import db

    with (engine or db.engine).begin() as connection:
        command.upgrade(_config(connection), revision)


def current_head() -> str:
    from alembic.script import ScriptDirectory

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    return ScriptDirectory.from_config(cfg).get_current_head()
