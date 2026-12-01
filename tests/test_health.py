from fastapi.testclient import TestClient

from app.main import app

# Not used as a context manager, so startup events (like the scheduler) do not run.
client = TestClient(app)


def test_root_returns_ok():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_docs_page_loads():
    assert client.get("/docs").status_code == 200


def test_openapi_has_app_title():
    info = client.get("/openapi.json").json()["info"]
    assert info["title"] == "Incident Tracker"