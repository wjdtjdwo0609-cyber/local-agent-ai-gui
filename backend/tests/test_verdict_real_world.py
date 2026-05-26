"""실제 LLM이 자주 만들어내는 다양한 verdict 출력 변형을 시뮬레이션."""
from __future__ import annotations

import pytest

from backend.orchestrator import Orchestrator


@pytest.fixture
def collect_events():
    events: list[dict] = []

    async def emit(ev: dict) -> None:
        events.append(ev)

    return events, emit


# 실제 LLM이 만들어낼 만한 verdict 응답 변형들
VERDICT_VARIANTS = {
    "표준": "## 검증\n체크 완료.\n\n판정: APPROVED",
    "마크다운_볼드_키": "## 검증\n체크 완료.\n\n**판정**: APPROVED",
    "마크다운_볼드_콜론": "**판정:** APPROVED",
    "양쪽_볼드": "**판정**: **APPROVED**",
    "영어_Verdict": "## Review\nLooks good.\n\nVerdict: APPROVED",
    "한국어_판단": "## 검증\n양호.\n\n판단: APPROVED",
    "한국어_결정": "최종 결정: APPROVED",
    "전각_콜론": "판정： APPROVED",
    "최종_판정_접두사": "## 결과\n## 최종 판정\n판정: APPROVED",
    "헤딩_안에": "## 판정: APPROVED",
    "코드블록_표시_없이_인라인": "결과: 모두 통과.\n승인합니다.",  # 폴백 키워드
    "거부_표준": "이슈 발견.\n판정: REJECT\n사유: 누락",
    "거부_볼드": "**판정**: REJECT\n사유: 부족",
    "거부_한국어_의역": "검토 결과 부족함.\n반려",  # 폴백
    "거부_영어": "Verdict: REJECT",
}


@pytest.mark.parametrize("label", list(VERDICT_VARIANTS.keys()))
def test_verdict_variant_recognized(label: str):
    """모든 변형이 None이 아닌 결과로 파싱되어야 함 (= QA 에러 카드 안 뜸)."""
    text = VERDICT_VARIANTS[label]
    result = Orchestrator._parse_verdict(text)
    assert result in {"APPROVED", "REJECT"}, (
        f"변형 [{label}] 파싱 실패: {text!r} → {result}"
    )


def test_approved_count_and_reject_count():
    approved = sum(
        1
        for v in VERDICT_VARIANTS.values()
        if Orchestrator._parse_verdict(v) == "APPROVED"
    )
    rejected = sum(
        1
        for v in VERDICT_VARIANTS.values()
        if Orchestrator._parse_verdict(v) == "REJECT"
    )
    # 11개 APPROVED 변형 + 4개 REJECT 변형 (예상치)
    assert approved == 11, f"APPROVED 변형 카운트 불일치: {approved}"
    assert rejected == 4, f"REJECT 변형 카운트 불일치: {rejected}"


# --- 통합: Orchestrator 풀 사이클 (FakeLLM 변형 응답으로) ---


@pytest.mark.asyncio
async def test_dev_team_with_bold_markdown_verdict(tmp_workspace, fake_client, collect_events):
    """LLM이 마크다운 볼드 판정 출력해도 풀 사이클 완주 + APPROVED 종료."""
    fake_client.scripts = {
        "pm": ["## 분석 @architect"],
        "architect": ["## 설계 @developer"],
        "developer": ["## 구현\n```python a.py\nx=1\n```\n@qa"],
        "qa": ["## 검증\n체크 완료.\n\n**판정**: APPROVED"],  # ← 볼드 키
    }
    from backend import config
    from backend.orchestrator import Orchestrator

    events, emit = collect_events
    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="bold-verdict",
        backend="ollama",
    )
    await orch.handle_user_input("뭐든 만들어")

    types = [e["type"] for e in events]
    # work_complete 가 'approved' 상태로 들어와야 함 (에러 카드 X)
    wc = [e for e in events if e["type"] == "work_complete"]
    assert wc and wc[0]["status"] == "approved", (
        f"볼드 판정 미인식 → status={wc[0]['status'] if wc else 'NONE'}, types={types}"
    )
    # 에러 이벤트 없어야 함
    assert not any(e["type"] == "error" for e in events)


@pytest.mark.asyncio
async def test_dev_team_with_fallback_keyword_only(tmp_workspace, fake_client, collect_events):
    """판정 키워드 없이 '승인합니다'만 있어도 폴백으로 APPROVED."""
    fake_client.scripts = {
        "pm": ["@architect"],
        "architect": ["@developer"],
        "developer": ["```python a.py\nx=1\n```\n@qa"],
        "qa": ["## 검증 결과\n모두 통과 ✅\n\n승인합니다."],  # 폴백 신호어
    }
    from backend import config
    from backend.orchestrator import Orchestrator

    events, emit = collect_events
    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="fallback-approve",
        backend="ollama",
    )
    await orch.handle_user_input("간단 요청")

    wc = [e for e in events if e["type"] == "work_complete"]
    assert wc and wc[0]["status"] == "approved"


@pytest.mark.asyncio
async def test_dev_team_with_only_garbage_emits_verdict_required(
    tmp_workspace, fake_client, collect_events
):
    """판정 키워드도 신호어도 없는 무의미한 출력 → verdict_required 발행 + 사용자 대기."""
    fake_client.scripts = {
        "pm": ["@architect"],
        "architect": ["@developer"],
        "developer": ["```python a.py\nx=1\n```\n@qa"],
        "qa": ["## 검증\n뭔가 했음 끝."],  # 어떤 신호도 없음
    }
    from backend import config
    from backend.orchestrator import Orchestrator

    events, emit = collect_events
    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="garbage",
        backend="ollama",
    )
    # 사용자가 0.3초 후 manual_verdict REJECT 주입 (timeout 30초 안 기다리도록)
    import asyncio as _a

    async def inject_after():
        for _ in range(50):
            if any(e["type"] == "verdict_required" for e in events):
                orch.inject_manual_verdict("REJECT")
                return
            await _a.sleep(0.05)

    await _a.gather(orch.handle_user_input("x"), inject_after())

    # verdict_required 이벤트 발행되었어야 함
    vr = [e for e in events if e["type"] == "verdict_required"]
    assert vr, "verdict_required 이벤트 미발행"
    assert vr[0].get("response_tail"), "응답 발췌 누락"
    assert vr[0].get("agent_display"), "agent_display 누락"
    assert len(vr[0].get("hints", [])) >= 4, "hints 4개 이상 (수동 승인/재시도/거부/프롬프트)"
    # 사용자 결정 후 work_complete: rejected
    wc = [e for e in events if e["type"] == "work_complete"]
    assert wc and wc[0]["status"] == "rejected"


@pytest.mark.asyncio
async def test_manual_approve_finishes_run(tmp_workspace, fake_client, collect_events):
    """verdict_required 후 manual APPROVED → work_complete: approved."""
    fake_client.scripts = {
        "pm": ["@architect"],
        "architect": ["@developer"],
        "developer": ["```python a.py\nx=1\n```\n@qa"],
        "qa": ["## 검증\n뭔가."],  # 판정 X
    }
    from backend import config
    from backend.orchestrator import Orchestrator

    events, emit = collect_events
    orch = Orchestrator(
        client=fake_client,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="manual-ok",
        backend="ollama",
    )
    import asyncio as _a

    async def approve_after():
        for _ in range(60):
            if any(e["type"] == "verdict_required" for e in events):
                orch.inject_manual_verdict("APPROVED")
                return
            await _a.sleep(0.05)

    await _a.gather(orch.handle_user_input("x"), approve_after())
    wc = [e for e in events if e["type"] == "work_complete"]
    assert wc and wc[0]["status"] == "approved"
    verdicts = [e for e in events if e["type"] == "verdict"]
    assert verdicts and verdicts[-1]["result"] == "APPROVED"


@pytest.mark.asyncio
async def test_manual_retry_triggers_autofix(tmp_workspace, collect_events):
    """verdict_required 후 RETRY + hint → developer 재호출, 다음 턴 APPROVED."""
    from collections.abc import AsyncIterator

    from backend import config
    from backend.orchestrator import Orchestrator

    # 호출별로 응답을 순차 소비하는 fake (FakeLLMClient는 매번 같은 list yield라 부적합)
    class _SeqFake:
        backend_name = "fake"

        def __init__(self) -> None:
            self.scripts = {
                "pm": ["@architect"],
                "architect": ["@developer"],
                "developer": [
                    "```python a.py\nx=1\n```\n@qa",
                    "```python a.py\nx=2  # 재작성\n```\n@qa",
                ],
                "qa": ["## 검증\n애매.", "판정: APPROVED"],  # 1회 미감지, 2회 APPROVED
            }
            self.captured: list[dict] = []

        @staticmethod
        def _slot(system: str) -> str:
            head = system.split("\n", 1)[0].lower()
            if "프로젝트 매니저" in head:
                return "pm"
            if "아키텍트" in head:
                return "architect"
            if "개발자" in head:
                return "developer"
            if "품질 검증" in head:
                return "qa"
            return "pm"

        async def chat_stream(
            self, model, system, messages, temperature=0.7
        ) -> AsyncIterator[tuple[str, dict]]:
            slot = self._slot(system)
            self.captured.append(
                {"slot": slot, "messages": list(messages), "system": system}
            )
            chunks = self.scripts.get(slot, ["(none)"])
            text = chunks.pop(0) if len(chunks) > 1 else chunks[0]
            yield text, {}
            yield "", {"done": True, "tokens_in": 50, "tokens_out": 30}

        async def health_check(self):
            return True, "ok"

        async def close(self):
            pass

    fake = _SeqFake()
    events, emit = collect_events
    orch = Orchestrator(
        client=fake,
        emit=emit,
        workspace=config.WORKSPACE_DIR,
        session_id="manual-retry",
        backend="ollama",
    )

    import asyncio as _a

    async def retry_after():
        for _ in range(80):
            if any(e["type"] == "verdict_required" for e in events):
                orch.inject_manual_verdict("RETRY", hint="에러 핸들링 강화")
                return
            await _a.sleep(0.05)

    await _a.gather(orch.handle_user_input("x"), retry_after())
    autofix = [e for e in events if e["type"] == "auto_fix"]
    wc = [e for e in events if e["type"] == "work_complete"]
    assert autofix, f"RETRY 후 auto_fix 이벤트 발행 필요. types={[e['type'] for e in events]}"
    assert wc and wc[0]["status"] == "approved"
    # hint가 다음 developer 호출에 들어갔는지
    dev_calls = [c for c in fake.captured if c["slot"] == "developer"]
    assert len(dev_calls) >= 2
    last_user = dev_calls[1]["messages"][-1]["content"]
    assert "에러 핸들링 강화" in last_user
