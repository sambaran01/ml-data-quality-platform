import os
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app.auth import create_access_token
from app.models import UserRecord
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL must be set; integration tests never use DATABASE_URL")
if urlparse(TEST_DATABASE_URL).path.lstrip("/") != "datagate_test":
    raise RuntimeError("Integration tests are restricted to the datagate_test database")
os.environ["DATABASE_URL"] = TEST_DATABASE_URL


@pytest.fixture(scope="session")
def integration_database_url() -> str:
    """Provide the guarded test-only connection URL to integration tests."""
    assert TEST_DATABASE_URL is not None
    return TEST_DATABASE_URL


@pytest.fixture(scope="session")
def integration_engine(integration_database_url: str):
    """Provide a migrated engine after confirming its URL is the test database."""
    config = Config(str(ROOT / "alembic.ini"))
    command.upgrade(config, "head")
    engine = create_engine(integration_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(integration_engine):
    """Roll each integration test back so test records never accumulate."""
    connection = integration_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def api_client(integration_engine, tmp_path, monkeypatch):
    """Keep committed HTTP requests visible within one rollback-only test transaction."""
    from app.api.dependencies import get_db_session
    from app.main import app

    monkeypatch.setenv("OBJECT_STORAGE_PATH", str(tmp_path / "objects"))
    monkeypatch.setenv("JWT_SECRET_KEY", "integration-tests-use-a-local-only-secret-key")
    connection = integration_engine.connect()
    transaction = connection.begin()
    auth_session = Session(bind=connection, expire_on_commit=False)
    admin = UserRecord(username=f"test-admin-{uuid4()}", password_hash="unused", role="Admin")
    auth_session.add(admin)
    auth_session.flush()
    token = create_access_token(admin)

    def override_session():
        with Session(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session

    app.dependency_overrides[get_db_session] = override_session
    try:
        with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db_session, None)
        auth_session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def committed_api_client(integration_engine, tmp_path, monkeypatch):
    """Use ordinary committed request sessions for tests that seed through SQL."""
    from app.main import app

    monkeypatch.setenv("OBJECT_STORAGE_PATH", str(tmp_path / "objects"))
    monkeypatch.setenv("JWT_SECRET_KEY", "integration-tests-use-a-local-only-secret-key")
    admin = UserRecord(
        username=f"test-committed-admin-{uuid4()}", password_hash="unused", role="Admin"
    )
    with Session(integration_engine) as session, session.begin():
        session.add(admin)
        session.flush()
        admin_id = admin.id
        token = create_access_token(admin)
    try:
        with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
            yield client
    finally:
        with Session(integration_engine) as session, session.begin():
            session.delete(session.get(UserRecord, admin_id))
