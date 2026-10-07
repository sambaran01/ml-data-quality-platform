from uuid import uuid4

import pytest
from app.auth import hash_password
from app.models import UserRecord
from sqlalchemy.orm import Session


@pytest.fixture
def role_token(api_client, integration_engine):
    user_ids = []

    def create(role: str) -> str:
        user = UserRecord(
            username=f"{role.lower()}-{uuid4()}",
            password_hash=hash_password("correct-horse-battery-staple"),
            role=role,
        )
        with Session(integration_engine) as session, session.begin():
            session.add(user)
            session.flush()
            username = user.username
            user_id = user.id
        user_ids.append(user_id)
        response = api_client.post(
            "/auth/login",
            json={"username": username, "password": "correct-horse-battery-staple"},
        )
        assert response.status_code == 200
        return response.json()["access_token"]

    yield create
    with Session(integration_engine) as session, session.begin():
        for user_id in user_ids:
            session.delete(session.get(UserRecord, user_id))


def test_admin_can_create_contract_and_token_login(api_client, role_token):
    token = role_token("Admin")
    response = api_client.post(
        "/contracts",
        content="name: admin-contract\nversion: 1\ncolumns:\n  age:\n    type: integer\n",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/yaml"},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "admin-contract"


def test_engineer_can_register_dataset_but_cannot_create_contract(api_client, role_token):
    token = role_token("Engineer")
    headers = {"Authorization": f"Bearer {token}"}
    assert (
        api_client.post("/datasets", json={"name": "engineer-created"}, headers=headers).status_code
        == 201
    )
    denied = api_client.post(
        "/contracts",
        content="name: engineer-contract\nversion: 1\ncolumns:\n  age:\n    type: integer\n",
        headers={**headers, "Content-Type": "application/yaml"},
    )
    assert denied.status_code == 403


def test_viewer_can_read_but_cannot_mutate_and_anonymous_is_denied(api_client, role_token):
    token = role_token("Viewer")
    headers = {"Authorization": f"Bearer {token}"}
    assert api_client.get("/datasets", headers=headers).status_code == 200
    assert (
        api_client.post("/datasets", json={"name": "viewer-created"}, headers=headers).status_code
        == 403
    )
    anonymous = api_client.post(
        "/datasets", json={"name": "anonymous-created"}, headers={"Authorization": ""}
    )
    assert anonymous.status_code == 401


def test_health_and_metrics_remain_public(api_client):
    assert api_client.get("/health", headers={"Authorization": ""}).status_code == 200
    assert api_client.get("/metrics", headers={"Authorization": ""}).status_code == 200
