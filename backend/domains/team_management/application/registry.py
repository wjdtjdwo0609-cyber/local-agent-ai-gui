"""TeamRegistry — 번들 프리셋 + 사용자 커스텀 팀 통합 조회."""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from ..domain.models import Team

log = logging.getLogger(__name__)


def _find_presets_dir() -> Path:
    """
    presets/ 경로 찾기 — 일반 실행과 PyInstaller 번들 양쪽 지원.

    PyInstaller로 번들되면 `sys._MEIPASS` 에 데이터가 풀린다.
    """
    candidates = [
        Path(__file__).resolve().parents[3] / "teams" / "presets",  # 소스 실행
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "backend" / "teams" / "presets")
        candidates.append(Path(meipass) / "teams" / "presets")
    for c in candidates:
        if c.is_dir():
            return c
    # 최종 폴백
    return candidates[0]


PRESETS_DIR = _find_presets_dir()
DEFAULT_TEAM_ID = "dev"


class TeamRegistry:
    """
    조회 우선순위:
      1) 사용자 커스텀 (DB의 teams 테이블, is_builtin=0)
      2) 번들 프리셋 (presets/*.json)
      3) fallback → DEFAULT_TEAM_ID ("dev")
    """

    def __init__(self, storage=None) -> None:  # storage: Storage | None, 순환 import 회피
        self._storage = storage
        self._builtins: dict[str, Team] = self._load_builtins()

    # --- 번들 ---

    def _load_builtins(self) -> dict[str, Team]:
        out: dict[str, Team] = {}
        for p in sorted(PRESETS_DIR.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                # JSON은 feedback_edge가 배열이므로 tuple로 강제 변환
                if isinstance(data.get("feedback_edge"), list):
                    data["feedback_edge"] = tuple(data["feedback_edge"])
                data["is_builtin"] = True
                team = Team(**data)
                out[team.id] = team
            except Exception as e:
                log.exception("번들 팀 로드 실패 %s: %s", p.name, e)
        return out

    def builtin_ids(self) -> list[str]:
        return list(self._builtins.keys())

    # --- 통합 조회 ---

    def get(self, team_id: str | None) -> Team:
        """팀 조회 — 실패 시 DEFAULT로 폴백 (경고만 남김)."""
        if team_id:
            # 사용자 커스텀 먼저
            custom = self._get_custom(team_id)
            if custom is not None:
                return custom
            # 번들
            if team_id in self._builtins:
                return self._builtins[team_id]
            log.warning("팀 %r 를 찾을 수 없어 %r 로 폴백", team_id, DEFAULT_TEAM_ID)
        return self._builtins[DEFAULT_TEAM_ID]

    def list_all(self) -> list[Team]:
        """번들 + 커스텀 합본. 번들을 category 순서로 먼저, 커스텀은 뒤에."""
        out: list[Team] = []
        order = ["dev", "debug", "data", "content", "research", "ops"]
        for tid in order:
            if tid in self._builtins:
                out.append(self._builtins[tid])
        for tid in self._builtins:
            if tid not in order:
                out.append(self._builtins[tid])
        out.extend(self._list_custom())
        return out

    # --- 사용자 커스텀 (Storage 의존) ---

    def _get_custom(self, team_id: str) -> Team | None:
        if self._storage is None:
            return None
        try:
            row = self._storage.get_team_row(team_id)
        except Exception:
            return None
        if not row or row.get("is_builtin"):
            return None
        try:
            data = json.loads(row["config_json"])
            if isinstance(data.get("feedback_edge"), list):
                data["feedback_edge"] = tuple(data["feedback_edge"])
            data["is_builtin"] = False
            return Team(**data)
        except Exception as e:
            log.warning("커스텀 팀 %r 디코드 실패: %s", team_id, e)
            return None

    def _list_custom(self) -> list[Team]:
        if self._storage is None:
            return []
        try:
            rows = self._storage.list_team_rows(include_builtin=False)
        except Exception:
            return []
        teams: list[Team] = []
        for row in rows:
            try:
                data = json.loads(row["config_json"])
                if isinstance(data.get("feedback_edge"), list):
                    data["feedback_edge"] = tuple(data["feedback_edge"])
                data["is_builtin"] = False
                teams.append(Team(**data))
            except Exception as e:
                log.warning("커스텀 팀 %r 디코드 실패: %s", row.get("id"), e)
        return teams

    def save_custom(self, team: Team) -> Team:
        if self._storage is None:
            raise RuntimeError("storage 미주입 상태에서 save_custom 호출")
        if team.id in self._builtins:
            raise ValueError(f"번들 팀 id {team.id!r}로 커스텀 저장 불가 — 다른 id 사용")
        # is_builtin 강제 False
        data = team.model_dump()
        data["is_builtin"] = False
        clean = Team(**data)
        self._storage.upsert_team(
            team_id=clean.id,
            name=clean.name,
            description=clean.description,
            config_json=json.dumps(data, ensure_ascii=False),
            is_builtin=False,
        )
        return clean

    def delete_custom(self, team_id: str) -> None:
        if team_id in self._builtins:
            raise ValueError(f"번들 팀 {team_id!r}는 삭제 불가")
        if self._storage is None:
            return
        self._storage.delete_team(team_id)
