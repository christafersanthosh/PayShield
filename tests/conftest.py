
import os

# Test-only bootstrap secret.
# Must be set before importing the FastAPI application.
os.environ["ADMIN_BOOTSTRAP_TOKEN"] = "test-bootstrap-token"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, get_db


@pytest.fixture
def client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False}
    )

    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def authenticated_client(client):
    email = "tester@example.com"
    password = "StrongTestPassword123"

    # Register the first user as ADMIN using the test bootstrap token.
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "PayShield Test Admin",
            "password": password
        },
        headers={
            "X-Admin-Bootstrap-Token": "test-bootstrap-token"
        }
    )

    assert registration.status_code == 200, registration.text
    assert registration.json()["role"] == "ADMIN"

    # Log in as the test administrator.
    login = client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": password
        }
    )

    assert login.status_code == 200, login.text

    token = login.json()["access_token"]

    # Attach the token to subsequent requests.
    client.headers.update({
        "Authorization": f"Bearer {token}"
    })

    return client
