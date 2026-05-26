"""6팀 × 어려운 분기(REJECT/auto-fix/hint/cancel/멀티턴) 실전 점검.

각 시나리오는 실제 LLM 출력 변형을 닮은 fake 응답을 박고 풀 흐름이 정상 종료되는지 검증.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from backend import config
from backend.orchestrator import Orchestrator
from backend.teams import TeamRegistry


def _events():
    bag: list[dict] = []

    async def emit(ev: dict) -> None:
        bag.append(ev)

    return bag, emit


class _ScriptedFake:
    """슬롯 id별 응답 스크립트(여러 호출 시 순차 소비). REJECT/auto-fix 시뮬레이션."""

    backend_name = "fake"

    def __init__(self, scripts: dict[str, list[str]]):
        self.scripts = {k: list(v) for k, v in scripts.items()}
        self.captured: list[dict] = []

    async def chat_stream(
        self,
        model: str,
        system: str,
        messages: list[dict],
        temperature: float = 0.7,
    ) -> AsyncIterator[tuple[str, dict]]:
        # 시스템 프롬프트의 첫 줄에서 슬롯 id 추정 (각 팀 첫 줄에 역할명 포함)
        head = system.split("\n", 1)[0].lower()
        # 각 팀의 첫 줄 키워드 → 슬롯 id 매핑
        markers = [
            ("프로젝트 매니저", "pm"),
            ("아키텍트", "architect"),
            ("풀스택 개발자", "developer"),
            ("품질 검증", "qa"),
            ("triager", "triager"),
            ("버그 분류", "triager"),
            ("근본 원인", "analyzer"),
            ("패치 작성자", "fixer"),
            ("수정본 검토", "reviewer"),
            ("데이터 pm", "datapm"),
            ("데이터 분석가", "analyst"),
            ("데이터 엔지니어", "engineer"),
            ("결과 검증자", "validator"),
            ("콘텐츠 기획", "editor"),
            ("카피라이터", "copywriter"),
            ("콘텐츠 디자이너", "designer"),
            ("교정자", "proofer"),
            ("리서치 기획자", "planner"),
            ("리서처", "researcher"),
            ("리포트 작가", "writer"),
            ("비평가", "critic"),
            ("sre", "sre"),
            ("장애 진단", "diagnoser"),
            ("조치 담당", "remediator"),
            ("회복 검증자", "verifier"),
        ]
        slot_id = "unknown"
        for kw, sid in markers:
            if kw in head:
                slot_id = sid
                break
        self.captured.append({"slot": slot_id, "model": model, "messages": list(messages)})

        chunks = self.scripts.get(slot_id)
        if chunks:
            text = chunks.pop(0) if len(chunks) > 1 else chunks[0]
        else:
            text = "(no script)"
        yield text, {}
        yield "", {"done": True, "tokens_in": 100, "tokens_out": 50}

    async def health_check(self):
        return True, "ok"

    async def close(self):
        pass


# --- 시나리오 1: 6개 팀 모두 정상 풀 사이클 + 파일 저장 검증 ---

TeamScenario = dict[str, object]
TEAM_SCENARIOS: dict[str, TeamScenario] = {
    "dev": {
        "input": "파이썬으로 hello.py 만들어줘",
        "scripts": {
            "pm": ["기획 완료. @architect"],
            "architect": ["설계 완료. @developer"],
            "developer": ["```python hello.py\nprint('hi')\n```\n@qa"],
            "qa": ["검증 통과.\n\n판정: APPROVED"],
        },
        "expected_file": "hello.py",
    },
    "debug": {
        "input": "로그인 버튼 안 눌림",
        "scripts": {
            "triager": ["증상: 클릭 무반응. @analyzer"],
            "analyzer": ["원인: 이벤트 미바인딩. @fixer"],
            "fixer": ["```javascript src/login.js\ndocument.querySelector('#login').addEventListener('click', handle);\n```\n@reviewer"],
            "reviewer": ["**판정**: APPROVED"],  # 마크다운 볼드 변형
        },
        "expected_file": "src/login.js",
    },
    "data": {
        "input": "주간 활성 사용자 분석",
        "scripts": {
            "datapm": ["WAU 정의. @analyst"],
            "analyst": ["JOIN 전략. @engineer"],
            "engineer": ["```sql q/wau.sql\nSELECT COUNT(*) FROM events WHERE date >= now() - 7;\n```\n@validator"],
            "validator": ["판정: APPROVED"],
        },
        "expected_file": "q/wau.sql",
    },
    "content": {
        "input": "AI 도구 블로그 써줘",
        "scripts": {
            "editor": ["기획: 톤 친근. @copywriter"],
            "copywriter": ["```markdown drafts/post.md\n# AI 도구 가이드\n\n본문...\n```\n@designer"],
            "designer": ["```markdown drafts/post.md\n# AI 도구 가이드 (개선)\n\n## 들어가며\n...\n```\n@proofer"],
            "proofer": ["판정: APPROVED"],
        },
        "expected_file": "drafts/post.md",
    },
    "research": {
        "input": "원격근무 효과성 조사",
        "scripts": {
            "planner": ["하위 질문 3개. @researcher"],
            "researcher": ["근거 수집. @writer"],
            "writer": ["```markdown reports/wfh.md\n# 원격근무 보고서\n\n## 결론\n...\n```\n@critic"],
            "critic": ["**판정:** APPROVED"],  # 콜론 볼드 변형
        },
        "expected_file": "reports/wfh.md",
    },
    "ops": {
        "input": "결제 API 5xx 급증",
        "scripts": {
            "sre": ["P1. @diagnoser"],
            "diagnoser": ["DB 커넥션 풀 고갈 의심. @remediator"],
            "remediator": ["```bash scripts/restart.sh\n#!/bin/bash\nkubectl rollout restart deployment/payment\n```\n@verifier"],
            "verifier": ["Verdict: APPROVED"],  # 영어 변형
        },
        "expected_file": "scripts/restart.sh",
    },
}


@pytest.mark.parametrize("team_id", list(TEAM_SCENARIOS.keys()))
async def test_real_world_scenario_per_team(tmp_workspace, team_id):
    """각 팀에 시나리오 맞는 실전 입력 → 4에이전트 완주 + 파일 저장 + 판정 인식."""
    spec = TEAM_SCENARIOS[team_id]
    scripts: dict[str, list[str]] = spec["scripts"]  # type: ignore[assignment]
    user_input: str = spec["input"]  # type: ignore[assignment]
    expected_file: str = spec["expected_file"]  # type: ignore[assignment]
    fake = _ScriptedFake(scripts)
    team = TeamRegistry().get(team_id)

    bag, emit = _events()
    orch = Orchestrator(
        client=fake,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id=f"scn-{team_id}",
        backend="ollama",
        team=team,
    )
    await orch.handle_user_input(user_input)

    types = [e["type"] for e in bag]
    turns = [e["agent"] for e in bag if e["type"] == "turn_start"]
    wc = [e for e in bag if e["type"] == "work_complete"]
    files = [e for e in bag if e["type"] == "file_saved"]
    verdicts = [e for e in bag if e["type"] == "verdict"]

    assert turns == team.agent_ids(), f"[{team_id}] 흐름 어긋남: {turns}"
    assert wc and wc[0]["status"] == "approved", (
        f"[{team_id}] 종료 상태 오류: {wc[0]['status'] if wc else '없음'} (events={types[-5:]})"
    )
    assert verdicts and verdicts[0]["result"] == "APPROVED", (
        f"[{team_id}] verdict 미감지"
    )
    # 파일 저장 검증
    if team.code_save_agent:
        assert files, f"[{team_id}] code_save_agent 있는데 파일 저장 안됨"
        saved = (config.WORKSPACE_DIR / f"scn-{team_id}" / expected_file).exists()
        assert saved, f"[{team_id}] {expected_file} 디스크 미저장"


# --- 시나리오 2: REJECT → 자동 수정 → APPROVED ---


async def test_dev_reject_then_autofix_approves(tmp_workspace):
    """QA REJECT → developer 재호출 → 두 번째 QA APPROVED."""
    fake = _ScriptedFake({
        "pm": ["분석. @architect"],
        "architect": ["설계. @developer"],
        "developer": [
            "```python a.py\nx=1\n```\n@qa",  # 1회차
            "```python a.py\nx=2  # 수정됨\n```\n@qa",  # 2회차
        ],
        # qa: 1회차 REJECT, 2회차 APPROVED
        "qa": ["판정: REJECT\n사유: 부족", "판정: APPROVED"],
    })
    bag, emit = _events()
    orch = Orchestrator(
        client=fake,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="reject-fix",
        backend="ollama",
        team=TeamRegistry().get("dev"),
    )
    await orch.handle_user_input("코드")

    verdicts = [e["result"] for e in bag if e["type"] == "verdict"]
    autofix = [e for e in bag if e["type"] == "auto_fix"]
    wc = [e for e in bag if e["type"] == "work_complete"]
    assert verdicts == ["REJECT", "APPROVED"], f"verdict 시퀀스: {verdicts}"
    assert len(autofix) == 1 and autofix[0]["count"] == 1
    assert wc and wc[0]["status"] == "approved"


# --- 시나리오 3: 사용자 hint 주입 시 다음 developer 호출에 반영 ---


async def test_user_hint_injected_into_next_dev_input(tmp_workspace):
    fake = _ScriptedFake({
        "pm": ["@architect"],
        "architect": ["@developer"],
        "developer": [
            "```python a.py\nx=1\n```\n@qa",
            "```python a.py\nx=2\n```\n@qa",
        ],
        "qa": ["판정: REJECT", "판정: APPROVED"],
    })
    bag, emit = _events()
    orch = Orchestrator(
        client=fake,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="hint",
        backend="ollama",
        team=TeamRegistry().get("dev"),
    )
    # REJECT 직후 awaiting_user_hint가 발행되면 hint 주입
    import asyncio as _a

    async def inject_after_reject():
        for _ in range(50):
            if any(e["type"] == "awaiting_user_hint" for e in bag):
                orch.inject_user_hint("타입 힌트도 추가해줘")
                return
            await _a.sleep(0.05)

    await _a.gather(orch.handle_user_input("기능 만들어"), inject_after_reject())

    # 2번째 developer 호출의 user 메시지에 사용자 힌트가 들어있는지
    dev_calls = [c for c in fake.captured if c["slot"] == "developer"]
    assert len(dev_calls) >= 2
    second_user_msg = dev_calls[1]["messages"][-1]["content"]
    assert "타입 힌트도 추가해줘" in second_user_msg, (
        f"hint 주입 실패: {second_user_msg[:200]}"
    )


# --- 시나리오 4: stop() 호출 시 즉시 종료 (취소) ---


async def test_cancel_mid_run(tmp_workspace):
    fake = _ScriptedFake({
        "pm": ["@architect"],
        "architect": ["@developer"],
        "developer": ["```python a.py\nx=1\n```\n@qa"],
        "qa": ["판정: APPROVED"],
    })

    bag, emit = _events()
    orch = Orchestrator(
        client=fake,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="cancel",
        backend="ollama",
        team=TeamRegistry().get("dev"),
    )

    # PM 청크 yield 직후 stop() 트리거하는 래퍼
    original = fake.chat_stream

    async def stream_then_stop(*a, **kw):
        first = True
        async for ch, m in original(*a, **kw):
            yield ch, m
            if first and ch:
                orch.stop()
                first = False

    fake.chat_stream = stream_then_stop  # type: ignore[assignment]
    await orch.handle_user_input("뭔가")

    types = [e["type"] for e in bag]
    wc = [e for e in bag if e["type"] == "work_complete"]
    # 풀 4턴 안 돌고 종료
    turns = [e for e in bag if e["type"] == "turn_start"]
    assert len(turns) < 4, f"취소했는데 끝까지 돌아감: turns={[t['agent'] for t in turns]}"
    assert wc, f"work_complete 없음: {types}"


# --- 시나리오 5: 같은 세션에 두 번 입력 — 2차에 1차 컨텍스트 들어감 ---


async def test_multi_turn_context_carried_to_next_input(tmp_workspace):
    """orchestrator는 호출자가 update_history()로 주입한 히스토리를 사용해야 함."""
    fake = _ScriptedFake({
        "pm": ["1차 분석. @architect", "2차: 1차 보강. @architect"],
        "architect": ["@developer", "@developer"],
        "developer": [
            "```python a.py\nx=1\n```\n@qa",
            "```python a.py\nx=2\n```\n@qa",
        ],
        "qa": ["판정: APPROVED", "판정: APPROVED"],
    })

    team = TeamRegistry().get("dev")

    bag1, emit1 = _events()
    orch1 = Orchestrator(
        client=fake,
        emit=emit1,
        workspace=config.WORKSPACE_DIR,
        session_id="multi-real",
        backend="ollama",
        team=team,
    )
    await orch1.handle_user_input("1차 요청")

    # orch1의 PM 히스토리 — 2차 orch에 주입
    pm_hist = orch1.agents["pm"].history

    bag2, emit2 = _events()
    orch2 = Orchestrator(
        client=fake,
        emit=emit2,
        workspace=config.WORKSPACE_DIR,
        session_id="multi-real",
        backend="ollama",
        team=team,
    )
    orch2.update_history("pm", pm_hist)
    await orch2.handle_user_input("2차 요청")

    pm_calls = [c for c in fake.captured if c["slot"] == "pm"]
    second_pm = pm_calls[-1]
    # 2차 호출 시 messages에 1차 user/assistant 들어있어야 함
    user_msgs = [m["content"] for m in second_pm["messages"] if m["role"] == "user"]
    assistant_msgs = [
        m["content"] for m in second_pm["messages"] if m["role"] == "assistant"
    ]
    assert "1차 요청" in user_msgs, f"1차 user 유실: {user_msgs}"
    assert any("1차 분석" in a for a in assistant_msgs), (
        f"1차 assistant 유실: {assistant_msgs}"
    )
    assert "2차 요청" in user_msgs


# --- 시나리오 6: REJECT 무한 루프 방지 (auto_fix 한계) ---


async def test_auto_fix_limit_caps_at_three(tmp_workspace):
    """QA가 계속 REJECT만 해도 3회 시도 후 max_fixes로 종료."""
    fake = _ScriptedFake({
        "pm": ["@architect"],
        "architect": ["@developer"],
        "developer": [
            "```python a.py\nx=1\n```\n@qa",
            "```python a.py\nx=2\n```\n@qa",
            "```python a.py\nx=3\n```\n@qa",
            "```python a.py\nx=4\n```\n@qa",
        ],
        "qa": [
            "판정: REJECT\n사유: 1",
            "판정: REJECT\n사유: 2",
            "판정: REJECT\n사유: 3",
            "판정: REJECT\n사유: 4",
        ],
    })
    bag, emit = _events()
    orch = Orchestrator(
        client=fake,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="loop-cap",
        backend="ollama",
        team=TeamRegistry().get("dev"),
    )
    await orch.handle_user_input("x")

    autofix = [e for e in bag if e["type"] == "auto_fix"]
    wc = [e for e in bag if e["type"] == "work_complete"]
    assert len(autofix) == 3, f"auto_fix 개수: {len(autofix)}"
    assert wc and wc[0]["status"] == "max_fixes", (
        f"max_fixes 미반환: {wc[0]['status'] if wc else None}"
    )


# --- 시나리오 7: ../ 경로 탈출 시도 → 파일 저장 거부 ---


async def test_path_traversal_in_dev_dropped(tmp_workspace):
    fake = _ScriptedFake({
        "pm": ["@architect"],
        "architect": ["@developer"],
        "developer": ["```python ../../escape.py\nimport os\n```\n@qa"],
        "qa": ["판정: APPROVED"],
    })
    bag, emit = _events()
    orch = Orchestrator(
        client=fake,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="trav",
        backend="ollama",
        team=TeamRegistry().get("dev"),
    )
    await orch.handle_user_input("x")

    file_events = [e for e in bag if e["type"] == "file_saved"]
    assert not file_events, "경로 탈출 차단 실패"
    # 그래도 풀 사이클은 정상 종료
    wc = [e for e in bag if e["type"] == "work_complete"]
    assert wc and wc[0]["status"] == "approved"
