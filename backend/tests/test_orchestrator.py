"""오케스트레이터 — 라우팅, 자동수정, 취소."""
import pytest

from backend.orchestrator import Orchestrator


def _collect_events():
    events = []

    async def emit(ev):
        events.append(ev)

    return events, emit


@pytest.mark.asyncio
async def test_happy_path(tmp_workspace, fake_client):
    """PM → Architect → Developer → QA APPROVED → work_complete."""
    events, emit = _collect_events()
    from backend import config

    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="s1",
        backend="ollama",
    )
    await orch.handle_user_input("앱 만들어")

    types = [e["type"] for e in events]
    # 4개 에이전트 turn_start
    assert types.count("turn_start") == 4
    # message_complete도 4회
    assert types.count("message_complete") == 4
    # verdict APPROVED
    verdicts = [e for e in events if e["type"] == "verdict"]
    assert len(verdicts) == 1 and verdicts[0]["result"] == "APPROVED"
    # 마지막은 work_complete approved
    wc = [e for e in events if e["type"] == "work_complete"]
    assert wc and wc[0]["status"] == "approved"


@pytest.mark.asyncio
async def test_code_extraction_saves_file(tmp_workspace, fake_client):
    events, emit = _collect_events()
    from backend import config

    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="s2",
        backend="ollama",
    )
    await orch.handle_user_input("뭔가")

    file_events = [e for e in events if e["type"] == "file_saved"]
    assert len(file_events) == 1
    assert file_events[0]["relative_path"] == "hello.py"
    saved = config.WORKSPACE_DIR / "s2" / "hello.py"
    assert saved.exists()
    assert "print('hello')" in saved.read_text()


@pytest.mark.asyncio
async def test_reject_triggers_autofix(tmp_workspace, fake_client):
    """QA가 REJECT → developer 재호출 → 두 번째 QA가 APPROVED."""
    fake_client.set_response(
        "qa",
        [],
    )
    # QA 응답을 호출별로 스위치: 1회차 REJECT, 2회차 APPROVED
    qa_responses = iter(["판정: REJECT\n사유: 버그", "판정: APPROVED"])

    async def qa_stream(model, system, messages, temperature=0.7):
        if fake_client._detect_agent(system) == "qa":
            text = next(qa_responses)
            yield text, {}
            yield "", {"done": True, "tokens_in": 10, "tokens_out": 10}
        else:
            async for x in FakeOrig.chat_stream(
                fake_client, model, system, messages, temperature
            ):
                yield x

    FakeOrig = type(fake_client)  # FakeLLMClient
    fake_client.chat_stream = qa_stream  # type: ignore[assignment]

    events, emit = _collect_events()
    from backend import config

    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="s3",
        backend="ollama",
    )
    await orch.handle_user_input("앱")

    auto_fix = [e for e in events if e["type"] == "auto_fix"]
    assert len(auto_fix) == 1
    verdicts = [e["result"] for e in events if e["type"] == "verdict"]
    assert verdicts == ["REJECT", "APPROVED"]


@pytest.mark.asyncio
async def test_cancel_stops_loop(tmp_workspace, fake_client):
    """실행 도중 stop() 호출 시 다음 턴 진입을 막고 종료."""
    events, emit = _collect_events()
    from backend import config

    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="s4",
        backend="ollama",
    )

    # 첫 청크 yield 직후 stop() 호출되게 훅
    FakeType = type(fake_client)
    original = FakeType.chat_stream

    async def stream_then_stop(self, model, system, messages, temperature=0.7):
        first = True
        async for ch, meta in original(self, model, system, messages, temperature):
            yield ch, meta
            if first and ch:
                orch.stop()
                first = False

    fake_client.chat_stream = stream_then_stop.__get__(fake_client, FakeType)

    await orch.handle_user_input("stop this")
    types = [e["type"] for e in events]
    # 첫 턴은 완료될 수 있지만, stop으로 인해 끝까지 가진 않음
    assert "work_complete" in types
    wc = [e for e in events if e["type"] == "work_complete"]
    assert wc[0]["status"] == "max_turns"  # next_agents가 비면 max_turns 경로
    # 4번 전부 돌지는 않았어야 함 (PM까지만)
    assert types.count("turn_start") < 4


@pytest.mark.asyncio
async def test_path_traversal_rejected_in_code_extraction(tmp_workspace, fake_client):
    """Developer가 .. 경로를 쓰면 저장되지 않아야 함."""
    fake_client.set_response(
        "developer",
        [
            "```python ../escape.py\nimport os\n```\n@qa",
        ],
    )
    events, emit = _collect_events()
    from backend import config

    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="s5",
        backend="ollama",
    )
    await orch.handle_user_input("x")
    assert not (config.WORKSPACE_DIR / "escape.py").exists()
    assert not (config.WORKSPACE_DIR.parent / "escape.py").exists()


@pytest.mark.asyncio
async def test_history_accumulates_across_turns(tmp_workspace, fake_client):
    """동일 orch에 2회 user_input 시 에이전트 history가 누적."""
    events, emit = _collect_events()
    from backend import config

    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="s6",
        backend="ollama",
    )
    await orch.handle_user_input("1번")
    first_len = len(orch.agents["pm"].history)
    await orch.handle_user_input("2번")
    second_len = len(orch.agents["pm"].history)
    assert second_len > first_len
