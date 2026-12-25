def test_health_get_and_head_without_auth_or_db_leak(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert client.head("/health").status_code == 200       # UptimeRobot may use HEAD
    body = r.text.lower()
    for word in ("database", "key", "token", "password", "postgres"):
        assert word not in body
