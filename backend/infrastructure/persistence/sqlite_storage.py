"""SQLite 스토리지 — 세션/메시지/프롬프트/모델매핑/턴통계.

성능 주의: 스레드별 커넥션 재사용(`threading.local`), WAL 모드, FK 활성.
"""
import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from ...config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    backend TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    agent TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    files_json TEXT,
    timestamp TEXT NOT NULL,
    FOREIGN KEY(session_id) REFERENCES sessions(id)
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);
CREATE TABLE IF NOT EXISTS custom_prompts (
    agent TEXT PRIMARY KEY,
    prompt TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS model_mapping (
    backend TEXT NOT NULL,
    agent TEXT NOT NULL,
    model TEXT NOT NULL,
    PRIMARY KEY(backend, agent)
);
CREATE TABLE IF NOT EXISTS turn_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    agent TEXT NOT NULL,
    model TEXT NOT NULL,
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    elapsed_ms INTEGER DEFAULT 0,
    timestamp TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_turn_session ON turn_stats(session_id);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teams (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    config_json TEXT NOT NULL,
    is_builtin INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    tags TEXT DEFAULT '',
    pinned INTEGER DEFAULT 0,
    used_count INTEGER DEFAULT 0,
    last_used TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "")


class Storage:
    """
    스레드별 커넥션 재사용. 각 공개 메서드는 `_tx()` 컨텍스트로 commit/rollback 보장.
    """

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._tls = threading.local()
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = getattr(self._tls, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA synchronous=NORMAL")
            self._tls.conn = conn
        return conn

    @contextmanager
    def _tx(self):
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def _init(self) -> None:
        with self._tx() as c:
            c.executescript(SCHEMA)
            self._migrate(c)

    @staticmethod
    def _migrate(c: sqlite3.Connection) -> None:
        """idempotent ALTER — 신규 컬럼 추가."""
        cols = {r[1] for r in c.execute("PRAGMA table_info(sessions)").fetchall()}
        if "team_id" not in cols:
            c.execute(
                "ALTER TABLE sessions ADD COLUMN team_id TEXT NOT NULL DEFAULT 'dev'"
            )

    def close(self) -> None:
        conn = getattr(self._tls, "conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            self._tls.conn = None

    # --- sessions ---

    def create_session(self, name: str, backend: str, team_id: str = "dev") -> dict:
        sid = uuid.uuid4().hex[:12]
        now = _now()
        with self._tx() as c:
            c.execute(
                "INSERT INTO sessions (id, name, backend, team_id, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (sid, name, backend, team_id, now, now),
            )
        return {
            "id": sid,
            "name": name,
            "backend": backend,
            "team_id": team_id,
            "created_at": now,
            "updated_at": now,
        }

    def list_sessions(self) -> list[dict]:
        with self._tx() as c:
            rows = c.execute(
                "SELECT id, name, backend, team_id, created_at, updated_at "
                "FROM sessions ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_session(self, session_id: str) -> dict | None:
        with self._tx() as c:
            row = c.execute(
                "SELECT id, name, backend, team_id, created_at, updated_at "
                "FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
        return dict(row) if row else None

    def set_session_team(self, session_id: str, team_id: str) -> None:
        with self._tx() as c:
            c.execute(
                "UPDATE sessions SET team_id = ?, updated_at = ? WHERE id = ?",
                (team_id, _now(), session_id),
            )

    def touch_session(self, session_id: str) -> None:
        with self._tx() as c:
            c.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (_now(), session_id),
            )

    def rename_session(self, session_id: str, name: str) -> None:
        with self._tx() as c:
            c.execute(
                "UPDATE sessions SET name = ?, updated_at = ? WHERE id = ?",
                (name, _now(), session_id),
            )

    def set_session_backend(self, session_id: str, backend: str) -> None:
        with self._tx() as c:
            c.execute(
                "UPDATE sessions SET backend = ?, updated_at = ? WHERE id = ?",
                (backend, _now(), session_id),
            )

    def delete_session(self, session_id: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            c.execute("DELETE FROM turn_stats WHERE session_id = ?", (session_id,))
            c.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    # --- messages ---

    def add_message(
        self,
        session_id: str,
        agent: str,
        role: str,
        content: str,
        files: list[dict] | None = None,
    ) -> int:
        files_json = json.dumps(files) if files else None
        with self._tx() as c:
            cur = c.execute(
                "INSERT INTO messages (session_id, agent, role, content, files_json, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                (session_id, agent, role, content, files_json, _now()),
            )
            c.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (_now(), session_id),
            )
            return cur.lastrowid

    def load_agent_histories(
        self, session_id: str, agent_ids: list[str] | None = None
    ) -> dict[str, list[dict]]:
        """
        각 에이전트별 OpenAI-style [{role, content}] 히스토리 반환.
        agent_ids 미지정 시 기본 dev 팀 4개로 폴백 (레거시 호환).
        """
        if agent_ids is None:
            agent_ids = ["pm", "architect", "developer", "qa"]
        out: dict[str, list[dict]] = {aid: [] for aid in agent_ids}
        if not agent_ids:
            return out
        placeholders = ",".join("?" for _ in agent_ids)
        with self._tx() as c:
            rows = c.execute(
                f"SELECT agent, role, content FROM messages "
                f"WHERE session_id = ? "
                f"  AND agent IN ({placeholders}) "
                f"  AND role IN ('user','assistant') "
                f"ORDER BY id",
                (session_id, *agent_ids),
            ).fetchall()
        for r in rows:
            if r["agent"] in out:
                out[r["agent"]].append({"role": r["role"], "content": r["content"]})
        return out

    def list_messages(self, session_id: str) -> list[dict]:
        with self._tx() as c:
            rows = c.execute(
                "SELECT id, agent, role, content, files_json, timestamp FROM messages WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["files"] = json.loads(d.pop("files_json")) if d["files_json"] else []
            out.append(d)
        return out

    # --- custom prompts ---

    def set_prompt(self, agent: str, prompt: str) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT INTO custom_prompts (agent, prompt, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(agent) DO UPDATE SET prompt = excluded.prompt, updated_at = excluded.updated_at",
                (agent, prompt, _now()),
            )

    def get_prompt(self, agent: str) -> str | None:
        with self._tx() as c:
            row = c.execute(
                "SELECT prompt FROM custom_prompts WHERE agent = ?", (agent,)
            ).fetchone()
        return row["prompt"] if row else None

    def all_prompts(self) -> dict[str, str]:
        with self._tx() as c:
            rows = c.execute("SELECT agent, prompt FROM custom_prompts").fetchall()
        return {r["agent"]: r["prompt"] for r in rows}

    def reset_prompt(self, agent: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM custom_prompts WHERE agent = ?", (agent,))

    # --- model mapping ---

    def set_model(self, backend: str, agent: str, model: str) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT INTO model_mapping (backend, agent, model) VALUES (?, ?, ?) "
                "ON CONFLICT(backend, agent) DO UPDATE SET model = excluded.model",
                (backend, agent, model),
            )

    def get_models(self, backend: str) -> dict[str, str]:
        with self._tx() as c:
            rows = c.execute(
                "SELECT agent, model FROM model_mapping WHERE backend = ?",
                (backend,),
            ).fetchall()
        return {r["agent"]: r["model"] for r in rows}

    # --- turn stats ---

    def add_turn_stat(
        self,
        session_id: str,
        agent: str,
        model: str,
        tokens_in: int,
        tokens_out: int,
        elapsed_ms: int,
    ) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT INTO turn_stats (session_id, agent, model, tokens_in, tokens_out, elapsed_ms, timestamp) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (session_id, agent, model, tokens_in, tokens_out, elapsed_ms, _now()),
            )

    # --- settings (key-value) ---

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        with self._tx() as c:
            row = c.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
                "updated_at = excluded.updated_at",
                (key, value, _now()),
            )

    # --- teams ---

    def upsert_team(
        self,
        *,
        team_id: str,
        name: str,
        description: str,
        config_json: str,
        is_builtin: bool,
    ) -> None:
        now = _now()
        with self._tx() as c:
            c.execute(
                "INSERT INTO teams (id, name, description, config_json, is_builtin, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET "
                "  name = excluded.name, "
                "  description = excluded.description, "
                "  config_json = excluded.config_json, "
                "  is_builtin = excluded.is_builtin, "
                "  updated_at = excluded.updated_at",
                (team_id, name, description, config_json, 1 if is_builtin else 0, now, now),
            )

    def get_team_row(self, team_id: str) -> dict | None:
        with self._tx() as c:
            row = c.execute(
                "SELECT id, name, description, config_json, is_builtin, created_at, updated_at "
                "FROM teams WHERE id = ?",
                (team_id,),
            ).fetchone()
        return dict(row) if row else None

    def list_team_rows(self, include_builtin: bool = True) -> list[dict]:
        with self._tx() as c:
            if include_builtin:
                rows = c.execute(
                    "SELECT id, name, description, config_json, is_builtin, created_at, updated_at "
                    "FROM teams ORDER BY is_builtin DESC, updated_at DESC"
                ).fetchall()
            else:
                rows = c.execute(
                    "SELECT id, name, description, config_json, is_builtin, created_at, updated_at "
                    "FROM teams WHERE is_builtin = 0 ORDER BY updated_at DESC"
                ).fetchall()
        return [dict(r) for r in rows]

    def delete_team(self, team_id: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM teams WHERE id = ? AND is_builtin = 0", (team_id,))

    # --- templates ---

    def list_templates(self) -> list[dict]:
        with self._tx() as c:
            rows = c.execute(
                "SELECT id, title, body, tags, pinned, used_count, last_used, updated_at "
                "FROM templates ORDER BY pinned DESC, used_count DESC, updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def create_template(
        self, title: str, body: str, tags: str = "", pinned: bool = False
    ) -> dict:
        now = _now()
        with self._tx() as c:
            cur = c.execute(
                "INSERT INTO templates (title, body, tags, pinned, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (title, body, tags, 1 if pinned else 0, now, now),
            )
            tid = cur.lastrowid
        return {"id": tid, "title": title, "body": body, "tags": tags, "pinned": pinned}

    def update_template(
        self,
        template_id: int,
        *,
        title: str | None = None,
        body: str | None = None,
        tags: str | None = None,
        pinned: bool | None = None,
    ) -> None:
        sets: list[str] = []
        args: list[object] = []
        if title is not None:
            sets.append("title = ?")
            args.append(title)
        if body is not None:
            sets.append("body = ?")
            args.append(body)
        if tags is not None:
            sets.append("tags = ?")
            args.append(tags)
        if pinned is not None:
            sets.append("pinned = ?")
            args.append(1 if pinned else 0)
        if not sets:
            return
        sets.append("updated_at = ?")
        args.append(_now())
        args.append(template_id)
        with self._tx() as c:
            c.execute(
                f"UPDATE templates SET {', '.join(sets)} WHERE id = ?",
                tuple(args),
            )

    def delete_template(self, template_id: int) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM templates WHERE id = ?", (template_id,))

    def bump_template_usage(self, template_id: int) -> None:
        with self._tx() as c:
            c.execute(
                "UPDATE templates SET used_count = used_count + 1, last_used = ? WHERE id = ?",
                (_now(), template_id),
            )

    def session_stats(self, session_id: str) -> dict:
        with self._tx() as c:
            row = c.execute(
                "SELECT COUNT(*) as turns, "
                "COALESCE(SUM(tokens_in), 0) as tokens_in, "
                "COALESCE(SUM(tokens_out), 0) as tokens_out, "
                "COALESCE(SUM(elapsed_ms), 0) as elapsed_ms "
                "FROM turn_stats WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return dict(row) if row else {"turns": 0, "tokens_in": 0, "tokens_out": 0, "elapsed_ms": 0}
