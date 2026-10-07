"""Database engine construction and session lifecycle."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def database_url(*, test: bool = False) -> str:
    """Return an explicitly configured URL; never guess a database target."""
    key = "TEST_DATABASE_URL" if test else "DATABASE_URL"
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"{key} must be set in the environment or .env")
    return value


def make_engine(url: str | None = None) -> Engine:
    """Build an engine lazily so pure application imports need no live database."""
    return create_engine(url or database_url(), pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create request-scoped sessions bound to the supplied engine."""
    return sessionmaker(bind=engine, expire_on_commit=False)
