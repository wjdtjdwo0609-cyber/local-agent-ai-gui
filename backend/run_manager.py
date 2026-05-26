"""WS 연결별 에이전트 실행 라이프사이클 관리."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from .domains.agent_orchestration import Orchestrator

log = logging.getLogger(__name__)


class RunManager:
    """
    WS 연결 하나가 소유하는 실행 트래커. 동시에 1개 run만 허용.

    - `start(orch, text)` — 태스크 생성, 이전 run이 있으면 ConflictError
    - `cancel()` — orch.stop() + task.cancel()
    - `is_running` — 상태 확인
    - `stop_all()` — WS disconnect 시 정리
    """

    def __init__(self, on_finished: Callable[[], Awaitable[None]] | None = None) -> None:
        self._task: asyncio.Task | None = None
        self._orch: Orchestrator | None = None
        self._session_id: str | None = None
        self._on_finished = on_finished

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def orchestrator(self) -> Orchestrator | None:
        return self._orch

    @property
    def session_id(self) -> str | None:
        return self._session_id

    def start(self, orch: Orchestrator, text: str, session_id: str) -> asyncio.Task:
        if self.is_running:
            raise RuntimeError("run already active")
        self._orch = orch
        self._session_id = session_id

        async def wrapper() -> None:
            try:
                await orch.handle_user_input(text)
            finally:
                self._task = None
                self._orch = None
                self._session_id = None
                if self._on_finished is not None:
                    try:
                        await self._on_finished()
                    except Exception:
                        log.exception("on_finished callback failed")

        self._task = asyncio.create_task(wrapper())
        return self._task

    def cancel(self) -> bool:
        if not self.is_running:
            return False
        if self._orch is not None:
            self._orch.stop()
        if self._task is not None:
            self._task.cancel()
        return True

    async def stop_all(self) -> None:
        self.cancel()
        if self._task is not None:
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
