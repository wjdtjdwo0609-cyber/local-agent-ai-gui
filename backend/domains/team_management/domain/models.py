"""팀 프리셋 스키마 — 4-슬롯 프레임에 교체 가능한 역할 묶음."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SLOT_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")
TEAM_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,47}$")


class AgentSlot(BaseModel):
    """팀 내 단일 에이전트 슬롯."""

    id: str = Field(
        description="소문자 영문/숫자/언더스코어 slug (멘션에 사용, 예: 'pm', 'triager')"
    )
    display: str = Field(min_length=1, max_length=40)
    role: str = Field(default="", max_length=80)
    emoji: str = Field(default="🤖", max_length=4)
    color: str = Field(default="#7aa2ff", description="헥스 컬러 (그래프/아바타)")
    prompt: str = Field(min_length=1, max_length=100_000)
    default_model: dict[str, str] = Field(
        default_factory=dict,
        description='{"ollama": "gemma4:26b", "mlx": "mlx-community/..."}',
    )

    @field_validator("id")
    @classmethod
    def _validate_id(cls, v: str) -> str:
        if not SLOT_ID_RE.match(v):
            raise ValueError(
                f"slot id는 소문자 영문+숫자+underscore만, 2-32자: {v!r}"
            )
        return v

    @field_validator("color")
    @classmethod
    def _validate_color(cls, v: str) -> str:
        if not re.match(r"^#[0-9a-fA-F]{6}$", v):
            raise ValueError(f"color는 #rrggbb 형식: {v!r}")
        return v


class Team(BaseModel):
    """교체 가능한 팀 프리셋."""

    id: str = Field(description="팀 slug (예: 'dev', 'debug')")
    name: str = Field(min_length=1, max_length=80, description="표시 이름")
    description: str = Field(default="", max_length=400)
    agents: list[AgentSlot] = Field(min_length=4, max_length=4)
    start_agent: str = Field(description="첫 진입 에이전트 id")
    code_save_agent: str | None = Field(
        default=None, description="코드 블록 추출/저장하는 agent (없으면 비활성)"
    )
    verdict_agent: str | None = Field(
        default=None, description="APPROVED/REJECT 판정 agent (없으면 조용한 종료)"
    )
    autofix_agent: str | None = Field(
        default=None, description="REJECT 후 재호출 (verdict_agent와 짝)"
    )
    feedback_edge: tuple[str, str] | None = Field(
        default=None,
        description="그래프 피드백 곡선 (from_id, to_id). 보통 (verdict, autofix).",
    )
    tags: list[str] = Field(default_factory=list)
    is_builtin: bool = Field(default=False)
    category: Literal["dev", "debug", "data", "content", "research", "ops", "custom"] = (
        "custom"
    )

    @field_validator("id")
    @classmethod
    def _validate_id(cls, v: str) -> str:
        if not TEAM_ID_RE.match(v):
            raise ValueError(f"team id는 소문자+숫자+-_만, 2-48자: {v!r}")
        return v

    @model_validator(mode="after")
    def _validate_refs(self) -> Team:
        ids = {a.id for a in self.agents}
        if len(ids) != len(self.agents):
            raise ValueError("에이전트 slot id는 고유해야 합니다")
        if self.start_agent not in ids:
            raise ValueError(f"start_agent={self.start_agent!r}가 팀 slot에 없음")
        for field in ("code_save_agent", "verdict_agent", "autofix_agent"):
            v = getattr(self, field)
            if v is not None and v not in ids:
                raise ValueError(f"{field}={v!r}가 팀 slot에 없음")
        if self.autofix_agent and not self.verdict_agent:
            raise ValueError("autofix_agent는 verdict_agent 없이 쓸 수 없음")
        if self.feedback_edge is not None:
            a, b = self.feedback_edge
            if a not in ids or b not in ids:
                raise ValueError(f"feedback_edge={self.feedback_edge!r} slot에 없음")
        return self

    def agent_ids(self) -> list[str]:
        return [a.id for a in self.agents]

    def slot(self, agent_id: str) -> AgentSlot | None:
        for a in self.agents:
            if a.id == agent_id:
                return a
        return None
