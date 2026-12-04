

def test_create_incident(make_server, make_incident):
    server = make_server()
    incident = make_incident(server["id"], title="Disk full", severity="high")
    assert incident["server_id"] == server["id"]
    assert incident["title"] == "Disk full"
    assert incident["severity"] == "high"
    assert incident["status"] == "open"


def test_incident_severity_defaults_to_medium(client, auth, make_server):
    server = make_server()
    response = client.post(
        "/incidents/", json={"title": "Slow", "server_id": server["id"]}, headers=auth
    )
    assert response.json()["severity"] == "medium"


def test_create_incident_for_missing_server_returns_404(client, auth):
    response = client.post(
        "/incidents/", json={"title": "Ghost", "server_id": 999}, headers=auth
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Server not found"


def test_list_incidents(client, auth, make_server, make_incident):
    server = make_server()
    make_incident(server["id"], title="A")
    make_incident(server["id"], title="B")
    titles = [i["title"] for i in client.get("/incidents/", headers=auth).json()]
    assert sorted(titles) == ["A", "B"]


def test_update_incident_status(client, auth, make_server, make_incident):
    incident = make_incident(make_server()["id"])
    response = client.patch(
        f"/incidents/{incident['id']}", params={"status": "in_progress"}, headers=auth
    )
    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"


def test_update_missing_incident_returns_404(client, auth):
    response = client.patch("/incidents/999", params={"status": "resolved"}, headers=auth)
    assert response.status_code == 404


def test_resolving_an_incident_sets_resolved_at(client, auth, make_server, make_incident):
    incident = make_incident(make_server()["id"])
    response = client.patch(
        f"/incidents/{incident['id']}", params={"status": "resolved"}, headers=auth
    )
    assert response.json()["resolved_at"] is not None


def test_reopening_an_incident_clears_resolved_at(client, auth, make_server, make_incident):
    incident = make_incident(make_server()["id"])
    client.patch(f"/incidents/{incident['id']}", params={"status": "resolved"}, headers=auth)
    response = client.patch(
        f"/incidents/{incident['id']}", params={"status": "open"}, headers=auth
    )
    assert response.json()["status"] == "open"
    assert response.json()["resolved_at"] is None


def test_delete_incident_removes_its_logs(client, auth, make_server, make_incident):
    incident = make_incident(make_server()["id"])
    client.post(f"/incidents/{incident['id']}/logs", json={"note": "note"}, headers=auth)
    assert client.delete(f"/incidents/{incident['id']}", headers=auth).status_code == 200
    assert client.get("/incidents/", headers=auth).json() == []


def test_add_and_read_incident_logs(client, auth, make_server, make_incident):
    incident = make_incident(make_server()["id"])
    created = client.post(
        f"/incidents/{incident['id']}/logs", json={"note": "Restarted the service"}, headers=auth
    )
    assert created.status_code == 200
    assert created.json()["note"] == "Restarted the service"

    logs = client.get(f"/incidents/{incident['id']}/logs", headers=auth).json()
    assert [log["note"] for log in logs] == ["Restarted the service"]


def test_add_log_to_missing_incident_returns_404(client, auth):
    response = client.post("/incidents/999/logs", json={"note": "x"}, headers=auth)
    assert response.status_code == 404