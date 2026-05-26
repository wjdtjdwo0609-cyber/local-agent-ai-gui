"""WebSocket 핵심 핸들러 — hello, ping, cancel_run."""


def test_hello_on_connect(rest_client):
    c, _ = rest_client
    with c.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello"
        assert set(hello["agents"]) == {"pm", "architect", "developer", "qa"}


def test_ping_pong(rest_client):
    c, _ = rest_client
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_json({"type": "ping"})
        reply = ws.receive_json()
        assert reply["type"] == "pong"


def test_cancel_without_active_run(rest_client):
    c, _ = rest_client
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_json({"type": "cancel_run"})
        reply = ws.receive_json()
        assert reply["type"] == "ack"
        assert reply["for_"] == "cancel_run"
        assert reply["ok"] is False


def test_unknown_message_type(rest_client):
    c, _ = rest_client
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_json({"type": "bogus"})
        reply = ws.receive_json()
        assert reply["type"] == "error"


def test_user_input_runs_orchestrator(rest_client):
    """fake client가 완전한 4에이전트 시퀀스를 yield하도록 구성."""
    c, fake = rest_client
    fake.scripts = {
        "pm": ["분석 @architect"],
        "architect": ["설계 @developer"],
        "developer": ["```python a.py\nprint(1)\n```\n@qa"],
        "qa": ["판정: APPROVED"],
    }
    sid = c.post("/api/sessions", json={"name": "ws"}).json()["id"]
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_json({"type": "user_input", "text": "앱", "session_id": sid})

        events = []
        # run_started → turn_start*4 → message_complete*4 + 기타 → work_complete → run_finished
        while True:
            ev = ws.receive_json()
            events.append(ev)
            if ev["type"] == "run_finished":
                break
        types = [e["type"] for e in events]
        assert "run_started" in types
        assert types.count("turn_start") == 4
        assert types.count("message_complete") == 4
        assert any(e["type"] == "verdict" and e["result"] == "APPROVED" for e in events)
        assert any(e["type"] == "file_saved" for e in events)
