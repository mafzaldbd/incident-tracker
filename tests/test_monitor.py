import monitor


def test_unhealthy_server_gets_an_incident(client, auth, make_server, monkeypatch):
    server = make_server(name="db-01")
    monkeypatch.setattr(monitor, "check_server_health", lambda s: ("critical", False))

    monitor.run_health_check()

    incidents = client.get("/incidents/", headers=auth).json()
    assert len(incidents) == 1
    assert incidents[0]["server_id"] == server["id"]
    assert incidents[0]["severity"] == "high"
    assert "db-01" in incidents[0]["title"]

    refreshed = client.get(f"/servers/{server['id']}", headers=auth).json()
    assert refreshed["status"] == "critical"
    assert refreshed["last_checked"] is not None


def test_warning_status_creates_a_medium_incident(client, auth, make_server, monkeypatch):
    make_server()
    monkeypatch.setattr(monitor, "check_server_health", lambda s: ("warning", False))

    monitor.run_health_check()

    incidents = client.get("/incidents/", headers=auth).json()
    assert incidents[0]["severity"] == "medium"


def test_repeated_checks_do_not_create_duplicate_incidents(client, auth, make_server, monkeypatch):
    make_server()
    monkeypatch.setattr(monitor, "check_server_health", lambda s: ("critical", False))

    monitor.run_health_check()
    monitor.run_health_check()

    assert len(client.get("/incidents/", headers=auth).json()) == 1


def test_healthy_server_creates_no_incident(client, auth, make_server, monkeypatch):
    server = make_server()
    monkeypatch.setattr(monitor, "check_server_health", lambda s: ("healthy", True))

    monitor.run_health_check()

    assert client.get("/incidents/", headers=auth).json() == []
    refreshed = client.get(f"/servers/{server['id']}", headers=auth).json()
    assert refreshed["status"] == "healthy"