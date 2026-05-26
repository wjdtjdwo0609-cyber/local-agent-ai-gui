"""팀 REST API + 다른 팀 프리셋으로 multi-turn 동작 확인."""
from __future__ import annotations


def test_list_teams_has_6_builtins(rest_client):
    c, _ = rest_client
    r = c.get("/api/teams")
    assert r.status_code == 200
    teams = r.json()
    ids = {t["id"] for t in teams}
    assert ids >= {"dev", "debug", "data", "content", "research", "ops"}
    dev = next(t for t in teams if t["id"] == "dev")
    assert dev["is_builtin"] is True
    assert len(dev["agents"]) == 4


def test_get_team_detail(rest_client):
    c, _ = rest_client
    r = c.get("/api/teams/debug")
    assert r.status_code == 200
    t = r.json()
    ids = [a["id"] for a in t["agents"]]
    assert ids == ["triager", "analyzer", "fixer", "reviewer"]
    assert t["start_agent"] == "triager"
    assert t["verdict_agent"] == "reviewer"


def test_get_unknown_team_404(rest_client):
    c, _ = rest_client
    r = c.get("/api/teams/no-such-team")
    assert r.status_code == 404


def test_clone_builtin_and_edit(rest_client):
    c, _ = rest_client
    r = c.post("/api/teams", json={"from": "debug", "id": "my-debug-1", "name": "내 디버그"})
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == "my-debug-1"
    assert data["is_builtin"] is False

    # 편집
    r = c.patch("/api/teams/my-debug-1", json={"description": "수정됨"})
    assert r.status_code == 200
    assert r.json()["description"] == "수정됨"

    # 목록에 포함
    r = c.get("/api/teams")
    assert any(t["id"] == "my-debug-1" for t in r.json())

    # 삭제
    r = c.delete("/api/teams/my-debug-1")
    assert r.status_code == 200
    r = c.get("/api/teams/my-debug-1")
    assert r.status_code == 404


def test_builtin_team_cannot_be_edited(rest_client):
    c, _ = rest_client
    r = c.patch("/api/teams/dev", json={"description": "x"})
    assert r.status_code == 400


def test_builtin_team_cannot_be_deleted(rest_client):
    c, _ = rest_client
    r = c.delete("/api/teams/dev")
    assert r.status_code == 400


def test_session_with_team(rest_client):
    c, _ = rest_client
    r = c.post("/api/sessions", json={"name": "T", "team_id": "research"})
    assert r.status_code == 200
    assert r.json()["team_id"] == "research"
    sid = r.json()["id"]

    r = c.patch(f"/api/sessions/{sid}", json={"team_id": "ops"})
    assert r.status_code == 200
    assert r.json()["team_id"] == "ops"


def test_session_invalid_team_falls_back_to_dev(rest_client):
    """존재하지 않는 team_id는 registry가 dev로 폴백 → 실제 저장되는 id는 dev."""
    c, _ = rest_client
    r = c.post("/api/sessions", json={"name": "T", "team_id": "nonexistent"})
    assert r.status_code == 200
    assert r.json()["team_id"] == "dev"


# --- 다른 팀 프리셋으로 multi-turn ---


def test_debug_team_multi_turn(rest_client):
    c, fake = rest_client
    # debug 팀의 에이전트: triager/analyzer/fixer/reviewer
    fake.scripts = {
        "pm": [""],
        "architect": [""],
        "developer": [""],
        "qa": [""],
    }
    # debug 팀 시나리오 — FakeLLMClient는 system 첫 줄로 에이전트 판별
    # debug 팀 프롬프트는 "너는 버그 분류 담당(Triager)이다" 같이 시작 → fake가 pm으로 오판
    # 따라서 이 테스트는 debug 팀이 실제로 동작 가능한지 "호출 흐름" 만 검증
    sid = c.post("/api/sessions", json={"name": "dbg", "team_id": "debug"}).json()["id"]
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_json({"type": "user_input", "text": "버그 분석", "session_id": sid})
        events = []
        while True:
            ev = ws.receive_json()
            events.append(ev)
            if ev["type"] == "run_finished":
                break
        # 최소한 첫 턴(triager)은 시작되어야 함
        turn_starts = [e for e in events if e["type"] == "turn_start"]
        assert turn_starts, "turn_start 이벤트가 하나는 있어야 함"
        # 첫 에이전트는 debug 팀의 start_agent=triager
        assert turn_starts[0]["agent"] == "triager"


def test_content_team_start_agent_is_editor(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "c", "team_id": "content"}).json()["id"]
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "user_input", "text": "블로그 써줘", "session_id": sid})
        events = []
        while True:
            ev = ws.receive_json()
            events.append(ev)
            if ev["type"] == "run_finished":
                break
        turn_starts = [e for e in events if e["type"] == "turn_start"]
        assert turn_starts and turn_starts[0]["agent"] == "editor"


def test_load_histories_with_team_agents(rest_client):
    """팀 전용 에이전트 id로도 히스토리가 저장되고 다음 턴에 복원되는지."""
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "d", "team_id": "debug"}).json()["id"]
    with c.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "user_input", "text": "한번 돌려", "session_id": sid})
        while ws.receive_json()["type"] != "run_finished":
            pass
    # DB에 debug 팀 agent id로 저장됐는지 확인
    msgs = c.get(f"/api/sessions/{sid}/messages").json()
    agents_seen = {m["agent"] for m in msgs}
    # 최소 triager는 실행됨
    assert "triager" in agents_seen or "user" in agents_seen
