"""구조화 JSON 로그 + contextvar 기반 요청/WS ID + 파일 rotation."""
from __future__ import annotations

import contextvars
import json
import logging
import logging.handlers
import os
import sys
import time
from pathlib import Path

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
ws_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("ws_id", default="-")
session_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("session_id", default="-")
agent_var: contextvars.ContextVar[str] = contextvars.ContextVar("agent", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": request_id_var.get(),
            "ws_id": ws_id_var.get(),
            "session_id": session_id_var.get(),
            "agent": agent_var.get(),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


_CONFIGURED = False


def setup_logging(
    level: int = logging.INFO,
    *,
    json_format: bool = True,
    log_dir: Path | None = None,
) -> None:
    """
    중복 설정 방지 — 최초 호출만 반영.

    환경변수:
      - LOG_TO_FILE=1        → app.log · app.error.log 파일 생성
      - LOG_DIR=<path>       → 로그 디렉토리 (기본: backend.config.DATA_DIR / "logs")
      - LOG_LEVEL=INFO/DEBUG → 루트 레벨
    """
    global _CONFIGURED
    if _CONFIGURED:
        return

    env_level = os.environ.get("LOG_LEVEL")
    if env_level:
        level = getattr(logging, env_level.upper(), level)

    fmt: logging.Formatter = (
        JsonFormatter() if json_format else logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    )
    handlers: list[logging.Handler] = []

    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(fmt)
    handlers.append(stream)

    if os.environ.get("LOG_TO_FILE") == "1":
        if log_dir is None:
            try:
                from .config import DATA_DIR
                log_dir = Path(os.environ.get("LOG_DIR", "")) or (DATA_DIR / "logs")
            except Exception:
                log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)

        # 모든 레벨 (INFO+) → app.log, 10MB x 5
        file_all = logging.handlers.RotatingFileHandler(
            log_dir / "app.log",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_all.setFormatter(fmt)
        file_all.setLevel(level)
        handlers.append(file_all)

        # 에러 전용 (WARNING+) → app.error.log
        file_err = logging.handlers.RotatingFileHandler(
            log_dir / "app.error.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_err.setFormatter(fmt)
        file_err.setLevel(logging.WARNING)
        handlers.append(file_err)

    root = logging.getLogger()
    root.handlers = handlers
    root.setLevel(level)
    # uvicorn 로거도 같은 핸들러로 통일
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers = handlers
        lg.propagate = False
    _CONFIGURED = True
