from pathlib import Path

from alembic import command
from alembic.config import Config
from app.models import Base
from sqlalchemy import create_engine, inspect

ROOT = Path(__file__).resolve().parents[3]
EXPECTED_TABLES = set(Base.metadata.tables)


def _alembic_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


def test_initial_migration_upgrades_and_downgrades_test_database(
    integration_database_url: str,
) -> None:
    """Prove the schema can be created from empty and fully removed again."""
    engine = create_engine(integration_database_url)
    try:
        existing = set(inspect(engine).get_table_names()) - {"alembic_version"}
        assert existing <= EXPECTED_TABLES

        command.downgrade(_alembic_config(), "base")
        assert not (set(inspect(engine).get_table_names()) & EXPECTED_TABLES)

        command.upgrade(_alembic_config(), "head")
        assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())

        command.downgrade(_alembic_config(), "base")
        assert not (set(inspect(engine).get_table_names()) & EXPECTED_TABLES)
    finally:
        command.upgrade(_alembic_config(), "head")
        engine.dispose()
