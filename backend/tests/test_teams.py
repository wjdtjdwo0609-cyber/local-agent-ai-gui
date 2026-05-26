"""팀 스키마 + TeamRegistry — 번들 6개 검증 및 커스텀 CRUD."""
from __future__ import annotations

import pytest

from backend.teams import AgentSlot, Team, TeamRegistry

BUILTIN_IDS = {"dev", "debug", "data", "content", "research", "ops"}


def _slot(i: str) -> AgentSlot:
    return AgentSlot(id=i, display=i.upper(), prompt="p")


# --- 스키마 ---


def test_agent_slot_id_validation():
    with pytest.raises(ValueError):
        AgentSlot(id="PM", display="X", prompt="p")  # 대문자 금지
    with pytest.raises(ValueError):
        AgentSlot(id="a", display="X", prompt="p")  # 너무 짧음
    with pytest.raises(ValueError):
        AgentSlot(id="pm-dev", display="X", prompt="p")  # 하이픈 금지(슬롯은 underscore만)


def test_agent_slot_color_validation():
    with pytest.raises(ValueError):
        AgentSlot(id="pm", display="PM", prompt="p", color="blue")


def test_team_refs_validated():
    # start_agent가 slot에 없음
    with pytest.raises(ValueError):
        Team(
            id="t1",
            name="t",
            agents=[_slot("aa"), _slot("bb"), _slot("cc"), _slot("dd")],
            start_agent="xx",
        )
    # 슬롯 중복
    with pytest.raises(ValueError):
        Team(
            id="t1",
            name="t",
            agents=[_slot("aa"), _slot("aa"), _slot("bb"), _slot("cc")],
            start_agent="aa",
        )
    # autofix는 verdict 없이 불가
    with pytest.raises(ValueError):
        Team(
            id="t1",
            name="t",
            agents=[_slot("aa"), _slot("bb"), _slot("cc"), _slot("dd")],
            start_agent="aa",
            autofix_agent="bb",
        )


def test_team_agent_ids_helper():
    t = Team(
        id="demo",
        name="demo",
        agents=[_slot("aa"), _slot("bb"), _slot("cc"), _slot("dd")],
        start_agent="aa",
    )
    assert t.agent_ids() == ["aa", "bb", "cc", "dd"]
    bb = t.slot("bb")
    assert bb is not None and bb.display == "BB"
    assert t.slot("zzz") is None


# --- 번들 로드 ---


def test_builtin_teams_loaded():
    reg = TeamRegistry(storage=None)
    got = set(reg.builtin_ids())
    assert got == BUILTIN_IDS, f"번들 누락: expected {BUILTIN_IDS}, got {got}"


@pytest.mark.parametrize("team_id", sorted(BUILTIN_IDS))
def test_builtin_team_shape(team_id):
    reg = TeamRegistry(storage=None)
    t = reg.get(team_id)
    assert t.id == team_id
    assert t.is_builtin is True
    assert len(t.agents) == 4
    assert t.start_agent in t.agent_ids()
    # 모든 에이전트 slot이 프롬프트를 가짐
    for a in t.agents:
        assert a.prompt.strip(), f"{team_id}.{a.id} 프롬프트 비어있음"
        # default_model은 양쪽 백엔드 모두 지정
        assert "ollama" in a.default_model
        assert "mlx" in a.default_model
    # verdict_agent가 있으면 autofix_agent도 있어야 자연스러움 (선택)
    if t.verdict_agent:
        # content는 autofix 가능 (copywriter)
        assert t.autofix_agent is not None


def test_get_unknown_falls_back_to_dev():
    reg = TeamRegistry(storage=None)
    assert reg.get("nonexistent_team_xyz").id == "dev"
    assert reg.get(None).id == "dev"


def test_list_all_has_builtin_order():
    reg = TeamRegistry(storage=None)
    ids = [t.id for t in reg.list_all()]
    # dev가 맨 앞
    assert ids[0] == "dev"
    # 6개 번들 모두 포함
    assert set(ids) >= BUILTIN_IDS


# --- 번들 콘텐츠 정합성 ---


def test_dev_team_matches_legacy_prompts():
    """dev.json 프롬프트가 agents/prompts.py의 원본과 일치하는지 회귀 방어."""
    from backend.agents import prompts as legacy

    reg = TeamRegistry(storage=None)
    dev = reg.get("dev")
    mapping = {
        "pm": legacy.PM_PROMPT,
        "architect": legacy.ARCHITECT_PROMPT,
        "developer": legacy.DEVELOPER_PROMPT,
        "qa": legacy.QA_PROMPT,
    }
    for slot in dev.agents:
        # 정확히 같지 않더라도 핵심 키워드는 보존되어야 함
        assert slot.id in mapping
        src = mapping[slot.id]
        # 첫 줄(정체성) 보존
        first_line = src.split("\n", 1)[0]
        assert first_line in slot.prompt, (
            f"dev.{slot.id} 프롬프트에서 원본 첫 줄 유실: {first_line!r}"
        )


def test_special_agents_are_unique_per_team():
    reg = TeamRegistry(storage=None)
    for t in reg.list_all():
        ids = set(t.agent_ids())
        for hook in ("start_agent", "code_save_agent", "verdict_agent", "autofix_agent"):
            v = getattr(t, hook)
            if v is not None:
                assert v in ids, f"{t.id}.{hook}={v} 슬롯 밖"
