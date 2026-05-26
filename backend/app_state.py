"""애플리케이션 전역 상태 — 싱글톤, 모듈 전역 대신 명시적 객체."""
from __future__ import annotations

from .client_pool import ClientPool
from .config import DEFAULT_BACKEND
from .domains.configuration import ConfigurationService
from .domains.session_management import SessionService
from .domains.team_management import TeamRegistry
from .infrastructure.persistence import Storage
from .metrics import Metrics


class AppState:
    """
    FastAPI 앱이 참조하는 모든 전역 상태를 한 곳에 모은다.

    - `storage`: SQLite
    - `client_pool`: LLM 클라이언트 캐시
    - `metrics`: 카운터/게이지
    - `current_backend`: 현재 선택된 백엔드 이름
    - `ws_count`: 활성 WS 연결 수 (게이지 미러)
    """

    def __init__(self, storage: Storage | None = None) -> None:
        self.storage = storage or Storage()
        self.client_pool = ClientPool()
        self.metrics = Metrics()
        self.teams = TeamRegistry(self.storage)
        self.sessions = SessionService(
            self.storage,
            self.teams,
            current_backend=lambda: self.current_backend,
        )
        self.configuration = ConfigurationService(
            self.storage,
            current_backend=lambda: self.current_backend,
        )
        # 영속된 선호 백엔드 복원 (없으면 DEFAULT_BACKEND)
        persisted = self.storage.get_setting("current_backend")
        self.current_backend: str = persisted if persisted in ("ollama", "mlx") else DEFAULT_BACKEND
        self.ws_count: int = 0

    def set_backend(self, backend: str) -> None:
        """current_backend 변경 + SQLite 영속."""
        self.current_backend = backend
        try:
            self.storage.set_setting("current_backend", backend)
        except Exception:
            pass

    async def close(self) -> None:
        await self.client_pool.close_all()
