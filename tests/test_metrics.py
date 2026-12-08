def test_metrics_endpoint_counts_requests(client):
    client.get("/")
    body = client.get("/metrics").text
    assert "http_requests_total" in body
    assert 'path="/"' in body