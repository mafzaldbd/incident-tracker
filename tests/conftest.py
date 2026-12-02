import os

# These must be set BEFORE the app is imported, so tests never touch a real database.
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["API_KEY"] = "test-key"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture(autouse=True)
def fresh_database():
    """Every test starts with empty tables and leaves nothing behind."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    # Not used as a context manager, so the 15-minute scheduler never starts.
    return TestClient(app)


@pytest.fixture
def auth():
    return {"X-API-Key": "test-key"}


@pytest.fixture
def make_server(client, auth):
    def _make(name="web-01", ip="10.0.1.25"):
        response = client.post("/servers/", json={"name": name, "ip": ip}, headers=auth)
        assert response.status_code == 200
        return response.json()
    return _make


@pytest.fixture
def make_incident(client, auth):
    def _make(server_id, title="Disk full", severity="high"):
        response = client.post(
            "/incidents/",
            json={"title": title, "server_id": server_id, "severity": severity},
            headers=auth,
        )
        assert response.status_code == 200
        return response.json()
    return _make