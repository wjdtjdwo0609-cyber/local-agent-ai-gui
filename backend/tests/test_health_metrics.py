"""/api/health, /api/metrics, validation error 경로."""


def test_health(rest_client):
    c, _ = rest_client
    r = c.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "uptime_seconds" in data
    assert "ws_active" in data
    assert "current_backend" in data
    assert "db" in data and data["db"]["ok"] is True


def test_metrics_initial(rest_client):
    c, _ = rest_client
    r = c.get("/api/metrics")
    assert r.status_code == 200
    data = r.json()
    assert "uptime_seconds" in data
    assert "counters" in data
    assert "gauges" in data


def test_metrics_incremented_after_run(rest_client):
    c, fake = rest_client
    fake.scripts = {
        "pm": ["P @architect"],
        "architect": ["A @developer"],
        "developer": ["```python z.py\npass\n```\n@qa"],
        "qa": ["판정: APPROVED"],
    }
    sid = c.post("/api/sessions", json={"name": "m"}).json()["id"]
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_json({"type": "user_input", "text": "go", "session_id": sid})
        while True:
            ev = ws.receive_json()
            if ev["type"] == "run_finished":
                break
    data = c.get("/api/metrics").json()
    assert data["counters"].get("runs_total", 0) >= 1
    assert data["counters"].get("tokens_in_total", 0) > 0


def test_validation_error_on_ws(rest_client):
    c, _ = rest_client
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        # text 필드 없음
        ws.send_json({"type": "user_input", "session_id": "x"})
        reply = ws.receive_json()
        assert reply["type"] == "error"
        assert reply.get("code") == "validation"


def test_validation_error_on_rest_session_create(rest_client):
    c, _ = rest_client
    # name 빈 문자열
    r = c.post("/api/sessions", json={"name": ""})
    assert r.status_code == 422 or r.status_code == 400  # pydantic 또는 app


def test_session_not_found(rest_client):
    c, _ = rest_client
    r = c.get("/api/sessions/nope/messages")
    assert r.status_code == 404
    data = r.json()
    assert data.get("code") == "not_found"


def test_path_traversal_workspace_file(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "ws"}).json()["id"]
    r = c.get(f"/api/workspace/{sid}/file", params={"path": "../../etc/passwd"})
    assert r.status_code == 400
    r2 = c.get(f"/api/workspace/{sid}/file", params={"path": "x\x00.txt"})
    assert r2.status_code == 400
