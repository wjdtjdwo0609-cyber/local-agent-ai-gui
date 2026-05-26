"""다중 턴 컨텍스트 복원 — Phase 1.1의 핵심 회귀 방어.

REST/WS 전 구간 E2E: 첫 요청 완료 → 새 WS → 두 번째 요청.
두 번째 요청에서 에이전트에 주입되는 messages에
**첫 번째 턴의 user/assistant 쌍이 포함되어 있어야 한다**.
"""


def _run_turn(client, sid, ws_script, text):
    # ws_script는 conftest fake client의 scripts
    events = []
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_json({"type": "user_input", "text": text, "session_id": sid})
        while True:
            ev = ws.receive_json()
            events.append(ev)
            if ev["type"] == "run_finished":
                break
    return events


def test_second_turn_receives_first_turn_history(rest_client):
    c, fake = rest_client
    fake.scripts = {
        "pm": ["첫번째 PM 분석 @architect"],
        "architect": ["첫번째 Arch 설계 @developer"],
        "developer": ["```python a.py\nprint('a')\n```\n@qa"],
        "qa": ["판정: APPROVED"],
    }
    sid = c.post("/api/sessions", json={"name": "multi"}).json()["id"]

    # --- 1차 턴 ---
    _run_turn(c, sid, fake.scripts, "1번 요청")

    # --- 2차 턴 ---
    fake.captured.clear()
    fake.scripts["pm"] = ["두번째 PM 분석 @architect"]
    fake.scripts["architect"] = ["두번째 Arch 설계 @developer"]
    _run_turn(c, sid, fake.scripts, "2번 요청")

    # 2차 PM 호출 시 messages에 1차 턴의 user/assistant가 **포함**되어야 함
    pm_calls = [
        call
        for call in fake.captured
        if fake._detect_agent(call["system"]) == "pm"
    ]
    assert len(pm_calls) >= 1, "PM이 호출되었어야 함"
    second_pm_messages = pm_calls[0]["messages"]

    # 1차 user 입력이 들어있음
    user_contents = [m["content"] for m in second_pm_messages if m["role"] == "user"]
    assistant_contents = [
        m["content"] for m in second_pm_messages if m["role"] == "assistant"
    ]
    assert "1번 요청" in user_contents, f"1차 user 기록 유실: {user_contents}"
    assert any(
        "첫번째 PM 분석" in a for a in assistant_contents
    ), f"1차 assistant 기록 유실: {assistant_contents}"
    # 2차 user 입력도 들어있음 (맨 뒤)
    assert "2번 요청" in user_contents


def test_architect_history_also_restored(rest_client):
    """architect의 history도 복원되어 연속성이 유지되어야 함."""
    c, fake = rest_client
    fake.scripts = {
        "pm": ["PM1 @architect"],
        "architect": ["ARCH1 설계 @developer"],
        "developer": ["```python x.py\npass\n```\n@qa"],
        "qa": ["판정: APPROVED"],
    }
    sid = c.post("/api/sessions", json={"name": "m2"}).json()["id"]

    _run_turn(c, sid, fake.scripts, "첫번째")

    fake.captured.clear()
    fake.scripts["architect"] = ["ARCH2 재설계 @developer"]
    _run_turn(c, sid, fake.scripts, "두번째")

    arch_calls = [
        call
        for call in fake.captured
        if fake._detect_agent(call["system"]) == "architect"
    ]
    assert arch_calls, "Architect 호출 필요"
    msgs = arch_calls[0]["messages"]
    asst = [m["content"] for m in msgs if m["role"] == "assistant"]
    # 1차 ARCH1 설계 응답이 history에 있어야 함
    assert any("ARCH1 설계" in a for a in asst)


def test_messages_list_after_multi_turn(rest_client):
    """REST API /api/sessions/{id}/messages 응답에 누적된 turn 내용이 노출됨."""
    c, fake = rest_client
    fake.scripts = {
        "pm": ["P1 @architect"],
        "architect": ["A1 @developer"],
        "developer": ["```python y.py\npass\n```\n@qa"],
        "qa": ["판정: APPROVED"],
    }
    sid = c.post("/api/sessions", json={"name": "m3"}).json()["id"]

    _run_turn(c, sid, fake.scripts, "turn1")
    _run_turn(c, sid, fake.scripts, "turn2")

    msgs = c.get(f"/api/sessions/{sid}/messages").json()
    # user 원 요청 2건 + 에이전트 4종 × (user,assistant) × 2턴 = 18 row
    by_agent: dict[str, list] = {}
    for m in msgs:
        by_agent.setdefault(m["agent"], []).append(m)
    assert len(by_agent.get("user", [])) == 2  # 원 요청 2회
    assert len(by_agent.get("pm", [])) == 4  # user+assistant 페어 × 2
    assert len(by_agent.get("architect", [])) == 4
    assert len(by_agent.get("developer", [])) == 4
    assert len(by_agent.get("qa", [])) == 4
