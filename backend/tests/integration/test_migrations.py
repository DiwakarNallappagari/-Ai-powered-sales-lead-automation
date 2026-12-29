from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command

EXPECTED_TABLES = {
    "users",
    "companies",
    "leads",
    "lead_scores",
    "research_reports",
    "outreach_drafts",
    "workflow_executions",
    "webhook_events",
    "audit_logs",
}


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("path_separator", "os")
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    try:
        tables_after_up = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(tables_after_up)

        command.downgrade(alembic_cfg, "base")
        tables_after_down = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.isdisjoint(tables_after_down)
    finally:
        engine.dispose()
