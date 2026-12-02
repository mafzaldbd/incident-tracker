def test_missing_api_key_is_rejected(client):
    # The header is required, so FastAPI answers 422 before the key is even checked.
    assert client.get("/servers/").status_code == 422


def test_wrong_api_key_returns_401(client):
    response = client.get("/servers/", headers={"X-API-Key": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key"


def test_correct_api_key_is_accepted(client, auth):
    assert client.get("/servers/", headers=auth).status_code == 200


def test_every_router_requires_a_key(client):
    for path in ["/servers/", "/incidents/", "/incidents/1/logs"]:
        assert client.get(path).status_code == 422