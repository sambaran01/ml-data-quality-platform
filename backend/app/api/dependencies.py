"""Request-scoped infrastructure dependencies."""

from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.adapters.local_storage import local_storage_from_environment
from app.adapters.storage import ObjectStorage
from app.core.database import get_session_factory


def get_db_session() -> Iterator[Session]:
    """Yield one session per request and let the route own its transaction."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def get_object_storage() -> ObjectStorage:
    """Provide the configured storage adapter to routes and services."""
    return local_storage_from_environment()
