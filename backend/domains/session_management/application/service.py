"""Session use cases built on storage and team registry ports."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ....errors import NotFoundError


class SessionService:
    """Application service for session lifecycle and conversation history."""

    def __init__(self, storage: Any, teams: Any, current_backend: Callable[[], str]) -> None:
        self.storage = storage
        self.teams = teams
        self._current_backend = current_backend

    def list_sessions(self) -> list[dict]:
        return self.storage.list_sessions()

    def create_session(
        self,
        *,
        name: str,
        backend: str | None = None,
        team_id: str | None = None,
    ) -> dict:
        selected_backend = backend or self._current_backend()
        team = self.teams.get(team_id or "dev")
        return self.storage.create_session(name, selected_backend, team_id=team.id)

    def require_session(self, session_id: str) -> dict:
        session = self.storage.get_session(session_id)
        if not session:
            raise NotFoundError("session not found")
        return session

    def list_messages(self, session_id: str) -> list[dict]:
        self.require_session(session_id)
        return self.storage.list_messages(session_id)

    def stats(self, session_id: str) -> dict:
        return self.storage.session_stats(session_id)

    def patch_session(
        self,
        session_id: str,
        *,
        name: str | None = None,
        team_id: str | None = None,
    ) -> dict:
        self.require_session(session_id)
        if name:
            self.storage.rename_session(session_id, name)
        if team_id:
            team = self.teams.get(team_id)
            self.storage.set_session_team(session_id, team.id)
        return self.require_session(session_id)

    def delete_session(self, session_id: str) -> None:
        self.storage.delete_session(session_id)

    def team_for_session(self, session_id: str) -> Any:
        session = self.require_session(session_id)
        return self.teams.get(session.get("team_id"))

    def record_user_message(self, session_id: str, text: str) -> None:
        self.storage.add_message(session_id, "user", "user", text)

    def load_agent_histories(self, session_id: str, agent_ids: list[str]) -> dict[str, list[dict]]:
        return self.storage.load_agent_histories(session_id, agent_ids=agent_ids)

