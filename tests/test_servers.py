def test_create_server(make_server):
    server = make_server(name="web-01", ip="10.0.1.25")
    assert isinstance(server["id"], int)
    assert server["name"] == "web-01"
    assert server["ip"] == "10.0.1.25"
    assert server["status"] == "unknown"


def test_create_server_without_name_is_rejected(client, auth):
    response = client.post("/servers/", json={"ip": "10.0.0.1"}, headers=auth)
    assert response.status_code == 422


def test_list_servers(client, auth, make_server):
    make_server(name="web-01")
    make_server(name="db-01")
    names = [s["name"] for s in client.get("/servers/", headers=auth).json()]
    assert sorted(names) == ["db-01", "web-01"]


def test_get_server_by_id(client, auth, make_server):
    server = make_server(name="web-01")
    response = client.get(f"/servers/{server['id']}", headers=auth)
    assert response.status_code == 200
    assert response.json()["name"] == "web-01"


def test_get_missing_server_returns_404(client, auth):
    response = client.get("/servers/999", headers=auth)
    assert response.status_code == 404
    assert response.json()["detail"] == "Server not found"


def test_delete_server_removes_its_incidents_and_logs(client, auth, make_server, make_incident):
    server = make_server()
    incident = make_incident(server["id"])
    client.post(f"/incidents/{incident['id']}/logs", json={"note": "checking"}, headers=auth)

    assert client.delete(f"/servers/{server['id']}", headers=auth).status_code == 200

    assert client.get(f"/servers/{server['id']}", headers=auth).status_code == 404
    assert client.get("/incidents/", headers=auth).json() == []
    assert client.get(f"/incidents/{incident['id']}/logs", headers=auth).json() == []