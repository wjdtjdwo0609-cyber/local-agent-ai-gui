"""에이전트 오케스트레이터 — 팀 프리셋 주입, @멘션 라우팅, 이벤트 발행."""
import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from ....clients import LLMClient
from ....config import MAX_AUTO_FIX, MAX_TURNS
from ...team_management import Team, TeamRegistry
from ..domain.parsing import (
    CODE_BLOCK_PATTERN,
    MENTION_PATTERN,
    build_mention_pattern,
    parse_mentions,
    parse_verdict,
)
from .agent import Agent, AgentConfig

EmitFn = Callable[[dict], Awaitable[None]]


class Orchestrator:
    """
    이벤트 발행형 오케스트레이터. `emit`은 WebSocket 전송 함수를 받는다.
    세션 히스토리는 외부(API 계층)에서 주입/저장한다.
    """

    def __init__(
        self,
        client: LLMClient,
        emit: EmitFn,
        workspace: Path,
        session_id: str,
        backend: str,
        prompt_overrides: dict[str, str] | None = None,
        model_overrides: dict[str, str] | None = None,
        team: Team | None = None,
    ):
        self.client = client
        self.emit = emit
        self.workspace = workspace / session_id
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.session_id = session_id
        self.backend = backend
        # 팀 미지정 시 dev 기본 (하위 호환)
        self.team: Team = team or TeamRegistry().get("dev")
        self._prompts = prompt_overrides or {}
        self._models = model_overrides or {}
        self.mention_pattern = build_mention_pattern(self.team.agent_ids())
        self.agents: dict[str, Agent] = self._build_agents()
        self.turn = 0
        self.auto_fix_count = 0
        self._stop = False
        self._pending_user_hint: str | None = None
        self._pending_manual_verdict: str | None = None  # "APPROVED"|"REJECT"|"RETRY"

    def _model_for(self, slot_id: str) -> str:
        """우선순위: 세션 커스텀 > 팀 슬롯 default > 안전 폴백."""
        if slot_id in self._models and self._models[slot_id]:
            return self._models[slot_id]
        slot = self.team.slot(slot_id)
        if slot and slot.default_model.get(self.backend):
            return slot.default_model[self.backend]
        return "gemma4:26b" if self.backend == "ollama" else "mlx-community/gemma-4-26b-a4b-it-4bit"

    def _prompt_for(self, slot_id: str) -> str:
        """우선순위: 세션 커스텀 > 팀 슬롯 prompt."""
        if slot_id in self._prompts and self._prompts[slot_id]:
            return self._prompts[slot_id]
        slot = self.team.slot(slot_id)
        return slot.prompt if slot else ""

    def _build_agents(self) -> dict[str, Agent]:
        out: dict[str, Agent] = {}
        for slot in self.team.agents:
            cfg = AgentConfig(
                name=slot.display,
                role=slot.role,
                model=self._model_for(slot.id),
                system_prompt=self._prompt_for(slot.id),
            )
            out[slot.id] = Agent(cfg, self.client)
        return out

    def update_history(self, agent_name: str, history: list[dict]) -> None:
        if agent_name in self.agents:
            self.agents[agent_name].history = list(history)

    def stop(self) -> None:
        self._stop = True

    def inject_user_hint(self, hint: str) -> None:
        """QA REJECT 후 사용자가 추가하는 수정 방향. 다음 Developer 턴에 반영."""
        if hint.strip():
            self._pending_user_hint = hint.strip()

    def inject_manual_verdict(self, decision: str, hint: str | None = None) -> None:
        """
        verdict_required 발행 후 사용자의 수동 판정 결과 주입.
        decision ∈ {"APPROVED", "REJECT", "RETRY"}
        """
        d = decision.upper()
        if d not in ("APPROVED", "REJECT", "RETRY"):
            return
        self._pending_manual_verdict = d
        if hint and hint.strip():
            self._pending_user_hint = hint.strip()

    # --- 파서 ---

    @staticmethod
    def _parse_mentions(text: str, pattern: re.Pattern = MENTION_PATTERN) -> list[str]:
        return parse_mentions(text, pattern)

    def _parse_team_mentions(self, text: str) -> list[str]:
        """현재 팀의 mention_pattern으로 파싱."""
        return self._parse_mentions(text, self.mention_pattern)

    @staticmethod
    def _parse_verdict(text: str) -> str | None:
        return parse_verdict(text)

    def _extract_and_save_code(self, text: str) -> list[dict]:
        saved = []
        for match in CODE_BLOCK_PATTERN.finditer(text):
            language = match.group(1)
            filename = match.group(2).strip()
            content = match.group(3)
            if ".." in filename or filename.startswith("/"):
                continue
            file_path = self.workspace / filename
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")
            saved.append(
                {
                    "path": str(file_path),
                    "relative_path": filename,
                    "language": language,
                }
            )
        return saved

    # --- 메인 루프 ---

    async def handle_user_input(self, user_text: str) -> None:
        self.turn = 0
        self.auto_fix_count = 0
        self._stop = False
        next_agents = [self.team.start_agent]
        current_input = user_text

        while next_agents and self.turn < MAX_TURNS:
            if self._stop:
                await self.emit(
                    {"type": "work_complete", "status": "max_turns"}
                )
                return

            agent_name = next_agents.pop(0)
            if agent_name not in self.agents:
                continue
            agent = self.agents[agent_name]
            self.turn += 1

            await self.emit(
                {
                    "type": "turn_start",
                    "agent": agent_name,
                    "agent_display": agent.name,
                    "model": agent.config.model,
                    "turn": self.turn,
                    "max_turns": MAX_TURNS,
                }
            )

            started = time.monotonic()
            tokens_in = tokens_out = 0
            response_parts: list[str] = []
            first_chunk_seen = False
            try:
                async for chunk, meta in agent.think_stream(current_input):
                    if self._stop:
                        break
                    if chunk:
                        if not first_chunk_seen:
                            first_chunk_seen = True
                            await self.emit(
                                {
                                    "type": "agent_ready",
                                    "agent": agent_name,
                                    "warmup_ms": int(
                                        (time.monotonic() - started) * 1000
                                    ),
                                }
                            )
                        response_parts.append(chunk)
                        await self.emit(
                            {
                                "type": "message_chunk",
                                "agent": agent_name,
                                "content": chunk,
                            }
                        )
                    if meta.get("done"):
                        tokens_in = meta.get("tokens_in", 0)
                        tokens_out = meta.get("tokens_out", 0)
            except Exception as e:
                from ....error_hints import detect_ollama_error, mlx_missing_hints

                hints: list[dict] = []
                if "mlx_lm" in str(e).lower() or "mlx-lm" in str(e).lower():
                    hints = mlx_missing_hints()
                elif self.backend == "ollama":
                    hints = detect_ollama_error(
                        str(e), model=self.agents[agent_name].config.model
                    )
                await self.emit(
                    {
                        "type": "error",
                        "message": f"{agent_name} 실행 오류: {e}",
                        "hints": hints,
                    }
                )
                return

            response = "".join(response_parts)
            elapsed_ms = int((time.monotonic() - started) * 1000)

            await self.emit(
                {
                    "type": "message_complete",
                    "agent": agent_name,
                    "full_content": response,
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                    "elapsed_ms": elapsed_ms,
                }
            )

            if agent_name == self.team.code_save_agent:
                for entry in self._extract_and_save_code(response):
                    await self.emit({"type": "file_saved", **entry})

            if self.team.verdict_agent and agent_name == self.team.verdict_agent:
                verdict = self._parse_verdict(response)
                verdict_slot = self.team.slot(self.team.verdict_agent)
                verdict_display = verdict_slot.display if verdict_slot else "Verifier"
                if verdict == "APPROVED":
                    await self.emit({"type": "verdict", "result": "APPROVED"})
                    await self.emit(
                        {"type": "work_complete", "status": "approved"}
                    )
                    return
                if verdict == "REJECT":
                    await self.emit({"type": "verdict", "result": "REJECT"})
                    if self.auto_fix_count >= MAX_AUTO_FIX:
                        await self.emit(
                            {"type": "work_complete", "status": "max_fixes"}
                        )
                        return
                    if not self.team.autofix_agent:
                        # verdict은 있으나 autofix 미정의 — 조용히 종료
                        await self.emit(
                            {"type": "work_complete", "status": "rejected"}
                        )
                        return
                    # 사용자가 힌트 추가할 시간 (자동 수정 전에 2초 기다림)
                    await self.emit(
                        {"type": "awaiting_user_hint", "timeout_ms": 2000}
                    )
                    for _ in range(20):
                        if self._stop or self._pending_user_hint:
                            break
                        await asyncio.sleep(0.1)
                    self.auto_fix_count += 1
                    await self.emit(
                        {
                            "type": "auto_fix",
                            "count": self.auto_fix_count,
                            "max": MAX_AUTO_FIX,
                        }
                    )
                    next_agents.append(self.team.autofix_agent)
                    hint_block = ""
                    if self._pending_user_hint:
                        hint_block = (
                            "\n\n### 사용자 추가 지시\n" + self._pending_user_hint + "\n"
                        )
                        self._pending_user_hint = None
                    current_input = (
                        f"{verdict_display}가 다음 이슈를 지적했다. 수정해라:\n\n"
                        + response
                        + hint_block
                    )
                    continue
                # verdict 없음 (LLM이 "판정:" 형식 누락)
                # → 즉시 종료 대신 사용자에게 수동 결정 요청 + 진단 정보 제공
                if verdict is None:
                    self._pending_manual_verdict = None
                    response_tail = response[-800:] if len(response) > 800 else response
                    await self.emit(
                        {
                            "type": "verdict_required",
                            "agent": self.team.verdict_agent,
                            "agent_display": verdict_display,
                            "response_tail": response_tail,
                            "response_length": len(response),
                            "team_id": self.team.id,
                            "auto_fix_count": self.auto_fix_count,
                            "max_auto_fix": MAX_AUTO_FIX,
                            "timeout_ms": 30000,
                            "message": (
                                f"{verdict_display}가 'APPROVED' 또는 'REJECT' "
                                "키워드를 명확히 출력하지 못했습니다. 직접 판정하시겠어요?"
                            ),
                            "hints": [
                                {
                                    "title": "✅ 그대로 승인",
                                    "description": "내가 보기엔 충분히 OK. 작업 완료로 표시.",
                                    "category": "action",
                                    "action": "manual-approve",
                                },
                                {
                                    "title": "🔄 다시 시도",
                                    "description": "수정 지시와 함께 재작성 요청.",
                                    "category": "action",
                                    "action": "manual-retry",
                                },
                                {
                                    "title": "❌ 거부 (종료)",
                                    "description": "이 결과는 못 쓰겠음. 작업 종료.",
                                    "category": "action",
                                    "action": "manual-reject",
                                },
                                {
                                    "title": f"⚙ {verdict_display} 프롬프트 조정",
                                    "description": "다음번엔 형식을 더 잘 지키도록 시스템 프롬프트 편집.",
                                    "category": "action",
                                    "action": "open-settings-prompts",
                                },
                            ],
                        }
                    )
                    # 사용자 결정 대기 (최대 30초)
                    for _ in range(300):
                        if self._stop or self._pending_manual_verdict:
                            break
                        await asyncio.sleep(0.1)

                    decision = self._pending_manual_verdict
                    self._pending_manual_verdict = None

                    if decision == "APPROVED":
                        await self.emit({"type": "verdict", "result": "APPROVED"})
                        await self.emit(
                            {"type": "work_complete", "status": "approved"}
                        )
                        return
                    if decision == "RETRY" and self.team.autofix_agent:
                        if self.auto_fix_count >= MAX_AUTO_FIX:
                            await self.emit(
                                {"type": "work_complete", "status": "max_fixes"}
                            )
                            return
                        self.auto_fix_count += 1
                        await self.emit(
                            {
                                "type": "auto_fix",
                                "count": self.auto_fix_count,
                                "max": MAX_AUTO_FIX,
                            }
                        )
                        next_agents.append(self.team.autofix_agent)
                        hint_block = ""
                        if self._pending_user_hint:
                            hint_block = (
                                "\n\n### 사용자 추가 지시\n"
                                + self._pending_user_hint + "\n"
                            )
                            self._pending_user_hint = None
                        current_input = (
                            f"{verdict_display}의 검토 의견:\n\n"
                            + response
                            + hint_block
                        )
                        continue
                    # REJECT 또는 timeout
                    await self.emit(
                        {
                            "type": "verdict",
                            "result": "REJECT",
                            "manual": decision != "REJECT",  # 타임아웃 시 manual=True
                        }
                    )
                    await self.emit(
                        {"type": "work_complete", "status": "rejected"}
                    )
                    return

            mentions = self._parse_team_mentions(response)
            next_agents.extend(m for m in mentions if m != agent_name)
            current_input = response

        if self.turn >= MAX_TURNS:
            await self.emit({"type": "work_complete", "status": "max_turns"})
        else:
            # 루프가 next_agents 고갈로 조용히 끝난 경우 — 확실하게 종료 이벤트 발행
            await self.emit({"type": "work_complete", "status": "rejected"})

    async def close(self) -> None:
        await self.client.close()
