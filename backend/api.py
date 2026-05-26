"""FastAPI + WebSocket API — AppState 중심, Pydantic validated."""
from __future__ import annotations

import json
import logging
import mimetypes
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError as PydValidationError

from .app_state import AppState
from .config import (
    AGENT_DISPLAY,
    AGENT_ORDER,
    DEFAULT_MODELS,
    FRONTEND_DIR,
    WORKSPACE_DIR,
    ensure_dirs,
)
from .domains.agent_orchestration import Orchestrator
from .domains.team_management import Team
from .domains.workspace import WorkspaceService
from .errors import (
    AppError,
    NotFoundError,
    ValidationError,
)
from .logging_setup import (
    request_id_var,
    session_id_var,
    setup_logging,
    ws_id_var,
)
from .models import (
    CLIENT_COMMAND_ADAPTER,
    CancelRun,
    ManualVerdict,
    ModelUpdateDTO,
    NewSession,
    Ping,
    PromptUpdate,
    SessionCreate,
    SessionPatch,
    SwitchBackend,
    UpdateModel,
    UpdatePrompt,
    UserFixHint,
    UserInput,
    WorkspaceRunRequest,
)
from .run_manager import RunManager

setup_logging()
log = logging.getLogger("gui_app")

ensure_dirs()


def _e2e_state() -> AppState:
    """E2E 모드 — 팀 무관 동적 FakeLLM. 시스템 프롬프트를 분석해 적절한 멘션/판정 자동 생성."""
    import os as _os
    import re as _re
    from collections.abc import AsyncIterator as _AI

    from .config import DATA_DIR as _DD
    from .infrastructure.persistence import Storage

    db_name = _os.environ.get("LOCALAGENT_DB", ".e2e.db")
    _st = AppState(storage=Storage(db_path=_DD / db_name))

    class _AdaptiveFake:
        """system 프롬프트의 @멘션 패턴/응답형식 키워드로 팀별 적절 응답 합성."""

        backend_name = "fake"

        def __init__(self) -> None:
            self.captured: list[dict] = []

        async def chat_stream(
            self,
            model: str,
            system: str,
            messages: list[dict],
            temperature: float = 0.7,
        ) -> _AI[tuple[str, dict]]:
            self.captured.append(
                {"model": model, "system": system, "messages": messages}
            )

            # system 프롬프트에서 멘션 가능한 다른 에이전트 id 추출
            mentions = _re.findall(r"@([a-z][a-z0-9_]+)", system)
            # 자기 자신 추정: 응답 형식 섹션에 명시된 "끝에 @X를 호출한다" → X는 다른 슬롯
            # mentions 첫 번째를 다음 호출 대상으로 사용 (자기 자신은 보통 안 들어감)

            has_verdict_format = "판정: APPROVED" in system or "판정: REJECT" in system
            has_code_format = "```" in system and (
                "파일 경로" in system or "file_path" in system or "src/" in system
            )

            # 응답 합성
            if has_verdict_format:
                # verdict 슬롯
                text = "## 검증\n체크 완료.\n\n판정: APPROVED"
            elif mentions:
                # 다음 에이전트 호출 (필요 시 코드 블록 포함)
                next_id = mentions[0]
                if has_code_format:
                    text = (
                        f"## 구현\n```python main.py\nprint('e2e')\n```\n\n@{next_id}"
                    )
                else:
                    text = f"## 작업 진행\n다음 단계로 넘어갑니다.\n\n@{next_id}"
            else:
                # 멘션 없음 + verdict도 아님 → 그냥 종료성 응답
                text = "완료."

            yield text, {}
            yield "", {"done": True, "tokens_in": len(system) // 4, "tokens_out": len(text) // 4}

        async def health_check(self) -> tuple[bool, str]:
            return True, "adaptive fake OK"

        async def close(self) -> None:
            pass

    class _FakePool:
        def __init__(self) -> None:
            self._cache: dict = {}

        async def get(self, backend: str):
            key = f"fake-{backend}"
            if key not in self._cache:
                fake = _AdaptiveFake()
                fake.backend_name = backend
                self._cache[key] = fake
            return self._cache[key]

        async def health(self, backend: str) -> tuple[bool, str]:
            return True, f"{backend} OK (e2e fake)"

        async def evict(self, backend: str) -> None:
            self._cache.pop(f"fake-{backend}", None)

        async def close_all(self) -> None:
            self._cache.clear()

        def snapshot(self) -> list[str]:
            return list(self._cache.keys())

    _st.client_pool = _FakePool()  # type: ignore[assignment]
    return _st


# 전역 상태 — 모듈 전역 대신 AppState 하나
if os.environ.get("LOCALAGENT_E2E") == "1":
    state = _e2e_state()
else:
    state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await state.close()


app = FastAPI(title="로컬 Agent AI GUI", lifespan=lifespan)

app.mount(
    "/src",
    StaticFiles(directory=str(FRONTEND_DIR / "src")),
    name="src",
)


# --- 미들웨어: 요청 ID ---


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:10]
    token = request_id_var.set(rid)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response
    finally:
        request_id_var.reset(token)


# --- 에러 핸들러 통합 ---


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    state.metrics.incr("errors_total", label=exc.code)
    return JSONResponse(
        status_code=exc.http_status,
        content=exc.to_dict(),
    )


@app.exception_handler(PydValidationError)
async def pydantic_error_handler(request: Request, exc: PydValidationError):
    state.metrics.incr("errors_total", label="validation")
    return JSONResponse(
        status_code=400,
        content={
            "type": "error",
            "code": "validation",
            "message": "invalid payload",
            "detail": exc.errors(),
        },
    )


# --- 기본 라우트 ---


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


def _workspace_preview_response(session_id: str, path: str) -> Response:
    target = _safe_workspace_path(session_id, path or "index.html")
    if target.is_dir():
        target = _safe_workspace_path(session_id, f"{path.rstrip('/')}/index.html")
    if not target.is_file():
        raise NotFoundError("미리보기 파일 없음")
    mime, _ = mimetypes.guess_type(target.name)
    if not mime:
        mime = "text/plain"
    return Response(
        content=target.read_bytes(),
        media_type=mime,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@app.get("/preview/{session_id}")
async def workspace_preview_index(session_id: str):
    return _workspace_preview_response(session_id, "index.html")


@app.get("/preview/{session_id}/{path:path}")
async def workspace_preview(session_id: str, path: str):
    return _workspace_preview_response(session_id, path)


# --- 세션 ---


@app.get("/api/sessions")
async def list_sessions():
    return state.sessions.list_sessions()


@app.post("/api/sessions")
async def create_session(payload: SessionCreate):
    return state.sessions.create_session(
        name=payload.name,
        backend=payload.backend,
        team_id=payload.team_id,
    )


@app.get("/api/sessions/{session_id}/messages")
async def session_messages(session_id: str):
    return state.sessions.list_messages(session_id)


@app.get("/api/sessions/{session_id}/stats")
async def session_stats(session_id: str):
    return state.sessions.stats(session_id)


@app.patch("/api/sessions/{session_id}")
async def patch_session(session_id: str, payload: SessionPatch):
    return state.sessions.patch_session(
        session_id,
        name=payload.name,
        team_id=payload.team_id,
    )


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    state.sessions.delete_session(session_id)
    return {"ok": True}


# --- 워크스페이스 ---


def _workspace_service() -> WorkspaceService:
    return WorkspaceService(WORKSPACE_DIR)


def _safe_workspace_path(session_id: str, rel_path: str) -> Path:
    return _workspace_service().safe_path(session_id, rel_path)


@app.get("/api/workspace/{session_id}")
async def workspace_tree(session_id: str):
    return _workspace_service().tree(session_id)


@app.get("/api/workspace/{session_id}/run-options")
async def workspace_run_options(session_id: str):
    return _workspace_service().run_options(session_id)


@app.get("/api/workspace/{session_id}/file")
async def workspace_file(session_id: str, path: str = Query(...)):
    return _workspace_service().read_file(session_id, path)


@app.get("/api/workspace/{session_id}/download")
async def workspace_download(session_id: str, path: str | None = Query(default=None)):
    """단일 파일(path 지정) 또는 세션 전체 zip 다운로드."""
    from fastapi.responses import FileResponse as _FileResponse
    from fastapi.responses import StreamingResponse

    root = WORKSPACE_DIR / session_id
    if not root.exists():
        raise NotFoundError("workspace 없음")
    if path:
        target = _safe_workspace_path(session_id, path)
        if not target.is_file():
            raise NotFoundError("파일 없음")
        return _FileResponse(
            target,
            media_type="application/octet-stream",
            filename=target.name,
        )

    # 전체 zip 스트리밍 (메모리 효율적)
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in root.rglob("*"):
            if p.is_symlink() or not p.is_file():
                continue
            try:
                p.resolve().relative_to(root.resolve())
            except ValueError:
                continue
            zf.write(p, arcname=str(p.relative_to(root)))
    buf.seek(0)

    def _iter():
        while True:
            chunk = buf.read(64 * 1024)
            if not chunk:
                break
            yield chunk

    return StreamingResponse(
        _iter(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{session_id}.zip"',
        },
    )


@app.get("/api/workspace/{session_id}/raw")
async def workspace_raw(session_id: str, path: str = Query(...)):
    """워크스페이스 파일을 MIME 자동 감지해 그대로 서빙 (HTML/CSS/JS 미리보기용).

    CSP 최소화를 위해 별도 헤더 제거. 로컬 전용이므로 상대 리소스는 같은 엔드포인트 경유.
    """
    import mimetypes

    from fastapi.responses import Response as _Response

    target = _safe_workspace_path(session_id, path)
    if not target.is_file():
        raise NotFoundError("파일 없음")
    mime, _ = mimetypes.guess_type(target.name)
    if not mime:
        mime = "text/plain"
    data = target.read_bytes()
    return _Response(content=data, media_type=mime)


@app.post("/api/workspace/{session_id}/run")
async def workspace_run(session_id: str, payload: WorkspaceRunRequest):
    """Run a workspace file or a detected project command and return stdout/stderr."""
    return await _workspace_service().run(
        session_id,
        path=payload.path,
        command=payload.command,
        cwd=payload.cwd,
        label=payload.label,
        timeout_sec=payload.timeout_sec,
    )


@app.post("/api/workspace/{session_id}/reveal")
async def workspace_reveal(session_id: str, payload: dict):
    """Finder에서 파일 위치 열기 (macOS). path 선택, 없으면 세션 workspace 루트."""
    import subprocess

    rel = payload.get("path", "")
    if rel:
        target = _safe_workspace_path(session_id, rel)
    else:
        target = (WORKSPACE_DIR / session_id).resolve()
        if not target.exists():
            raise NotFoundError("workspace 없음")

    if payload.get("dryRun"):
        return {"ok": True, "path": str(target)}

    try:
        if target.is_file():
            subprocess.Popen(["open", "-R", str(target)])
        else:
            subprocess.Popen(["open", str(target)])
        return {"ok": True, "path": str(target)}
    except FileNotFoundError as e:
        raise AppError("'open' 명령 실행 불가 (macOS 외부 환경)") from e


# --- 프롬프트 / 모델 ---


@app.get("/api/templates")
async def list_templates():
    return state.configuration.list_templates()


@app.post("/api/templates")
async def create_template(payload: dict):
    return state.configuration.create_template(
        title=payload.get("title") or "",
        body=payload.get("body") or "",
        tags=payload.get("tags", ""),
        pinned=bool(payload.get("pinned", False)),
    )


@app.patch("/api/templates/{template_id}")
async def update_template(template_id: int, payload: dict):
    state.configuration.update_template(template_id, payload)
    return {"ok": True}


@app.delete("/api/templates/{template_id}")
async def delete_template(template_id: int):
    state.configuration.delete_template(template_id)
    return {"ok": True}


@app.post("/api/templates/{template_id}/use")
async def use_template(template_id: int):
    state.configuration.use_template(template_id)
    return {"ok": True}


@app.get("/api/prompts")
async def get_all_prompts():
    return state.configuration.list_prompts()


@app.get("/api/prompts/{agent}")
async def get_prompt(agent: str):
    return state.configuration.get_prompt(agent)


@app.post("/api/prompts/{agent}")
async def set_prompt(agent: str, payload: PromptUpdate):
    return state.configuration.set_prompt(agent, payload.prompt)


@app.get("/api/models")
async def get_models(backend: str | None = None):
    return state.configuration.list_models(backend)


@app.post("/api/models")
async def set_model(payload: ModelUpdateDTO):
    state.configuration.set_model(payload.backend, payload.agent, payload.model)
    return {"ok": True}


# --- 백엔드 상태 / 헬스 / 메트릭 ---


@app.get("/api/backends/status")
async def backend_status():
    result = {}
    for b in ("ollama", "mlx"):
        ok, msg = await state.client_pool.health(b)
        result[b] = {"ok": ok, "message": msg}
    return {"current": state.current_backend, "backends": result}


@app.get("/api/health")
async def health():
    db_ok = True
    try:
        state.storage.list_sessions()
    except Exception as e:
        db_ok = False
        db_err: str | None = str(e)
    else:
        db_err = None

    ollama_ok, ollama_msg = await state.client_pool.health("ollama")

    mlx_loaded: list[str] = []
    try:
        from .clients.mlx_client import MLXClient

        # 이미 캐시돼있는 인스턴스가 있으면 로드 모델 수집
        for _name, c in list(state.client_pool._cache.items()):
            if isinstance(c, MLXClient):
                mlx_loaded = c.loaded_models()
    except Exception:
        pass

    return {
        "status": "ok" if db_ok else "degraded",
        "uptime_seconds": state.metrics.snapshot()["uptime_seconds"],
        "current_backend": state.current_backend,
        "db": {"ok": db_ok, "error": db_err},
        "ollama": {"ok": ollama_ok, "message": ollama_msg},
        "mlx_loaded_models": mlx_loaded,
        "ws_active": state.ws_count,
        "clients_cached": state.client_pool.snapshot(),
    }


@app.get("/api/metrics")
async def metrics():
    return state.metrics.snapshot()


@app.get("/api/teams")
async def list_teams() -> list[dict]:
    return [t.model_dump() for t in state.teams.list_all()]


@app.get("/api/teams/{team_id}")
async def get_team(team_id: str) -> dict:
    # 존재 안 하면 폴백하지 않고 404 반환
    if team_id in state.teams.builtin_ids() or state.storage.get_team_row(team_id):
        return state.teams.get(team_id).model_dump()
    raise NotFoundError(f"team {team_id!r} not found")


@app.post("/api/teams")
async def create_team(payload: dict) -> dict:
    src = payload.get("from")  # 복제 소스 team_id (옵션)
    if src:
        base = state.teams.get(src)
        data = base.model_dump()
        data["id"] = payload.get("id", f"{base.id}-copy")
        data["name"] = payload.get("name", f"{base.name} (복사)")
        data["is_builtin"] = False
        data["category"] = "custom"
    else:
        data = payload

    data["is_builtin"] = False
    if isinstance(data.get("feedback_edge"), list):
        data["feedback_edge"] = tuple(data["feedback_edge"])
    try:
        team = Team(**data)
    except Exception as e:
        raise ValidationError(f"team 스키마 오류: {e}") from e
    saved = state.teams.save_custom(team)
    return saved.model_dump()


@app.patch("/api/teams/{team_id}")
async def update_team(team_id: str, payload: dict) -> dict:
    if team_id in state.teams.builtin_ids():
        raise ValidationError("번들 팀은 편집 불가 — '복제하여 편집' 사용")
    existing = state.teams.get(team_id)
    data = existing.model_dump()
    data.update({k: v for k, v in payload.items() if k != "id"})
    data["id"] = team_id
    data["is_builtin"] = False
    if isinstance(data.get("feedback_edge"), list):
        data["feedback_edge"] = tuple(data["feedback_edge"])
    try:
        team = Team(**data)
    except Exception as e:
        raise ValidationError(f"team 스키마 오류: {e}") from e
    saved = state.teams.save_custom(team)
    return saved.model_dump()


@app.delete("/api/teams/{team_id}")
async def delete_team(team_id: str) -> dict:
    if team_id in state.teams.builtin_ids():
        raise ValidationError("번들 팀은 삭제 불가")
    state.teams.delete_custom(team_id)
    return {"ok": True}


@app.get("/api/setup/detect")
async def setup_detect() -> dict:
    """Ollama 설치·기동 여부, MLX 가용성, 디스크 여유."""
    import shutil as _sh
    import subprocess

    ollama_installed = bool(_sh.which("ollama"))
    ollama_running, ollama_msg = await state.client_pool.health("ollama")

    mlx_available = False
    mlx_msg = ""
    try:
        import mlx_lm  # noqa: F401

        mlx_available = True
        import platform

        mlx_msg = f"mlx-lm OK ({platform.machine()})"
    except ImportError as e:
        mlx_msg = f"mlx-lm 미설치: {e}"

    installed_models: list[str] = []
    if ollama_running:
        try:
            client = await state.client_pool.get("ollama")
            if hasattr(client, "list_models"):
                installed_models = await client.list_models()
        except Exception:
            pass

    try:
        usage = _sh.disk_usage(str(WORKSPACE_DIR))
        free_mb = int(usage.free / 1024 / 1024)
    except Exception:
        free_mb = -1

    return {
        "ollama": {
            "installed": ollama_installed,
            "running": ollama_running,
            "message": ollama_msg,
            "installed_models": installed_models,
        },
        "mlx": {
            "available": mlx_available,
            "message": mlx_msg,
        },
        "disk_free_mb": free_mb,
        "platform": subprocess.run(
            ["uname", "-sm"], capture_output=True, text=True, check=False
        ).stdout.strip(),
    }


@app.post("/api/setup/start-ollama")
async def setup_start_ollama() -> dict:
    """`ollama serve`를 백그라운드로 기동 (이미 돌고 있으면 no-op)."""
    import shutil as _sh
    import subprocess

    if not _sh.which("ollama"):
        raise AppError(
            "ollama가 설치되어 있지 않습니다",
            code="ollama_not_installed",
            hints=[
                {
                    "title": "Homebrew로 설치",
                    "command": "brew install ollama",
                    "category": "shell",
                }
            ],
        )
    running, _ = await state.client_pool.health("ollama")
    if running:
        return {"ok": True, "already_running": True}
    try:
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception as e:
        raise AppError(f"기동 실패: {e}") from e
    # 기동 대기
    import asyncio as _a

    for _ in range(20):
        await _a.sleep(0.5)
        ok, _ = await state.client_pool.health("ollama")
        if ok:
            return {"ok": True, "started": True}
    raise AppError("Ollama 서버가 응답하지 않습니다 (10초 타임아웃)")


@app.post("/api/setup/pull-model")
async def setup_pull_model(payload: dict):
    """Ollama pull을 스트리밍으로 진행률 반환."""
    from fastapi.responses import StreamingResponse

    model = (payload.get("model") or "").strip()
    if not model:
        raise ValidationError("model 필수")

    async def gen():
        import json as _j

        import httpx

        async with httpx.AsyncClient(timeout=None) as c:
            async with c.stream(
                "POST",
                "http://localhost:11434/api/pull",
                json={"name": model, "stream": True},
            ) as resp:
                if resp.status_code != 200:
                    yield _j.dumps({"error": f"HTTP {resp.status_code}"}) + "\n"
                    return
                async for line in resp.aiter_lines():
                    if line.strip():
                        yield line + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson")


@app.get("/api/ollama/models")
async def ollama_models() -> dict:
    """Ollama에 설치된 모델 목록."""
    running, _ = await state.client_pool.health("ollama")
    if not running:
        return {"running": False, "models": []}
    try:
        client = await state.client_pool.get("ollama")
        models = await client.list_models() if hasattr(client, "list_models") else []
    except Exception as e:
        raise AppError(f"Ollama 모델 조회 실패: {e}") from e
    return {"running": True, "models": models}


@app.delete("/api/ollama/models/{model_name:path}")
async def ollama_delete_model(model_name: str) -> dict:
    """Ollama에서 모델 삭제."""
    import httpx

    running, _ = await state.client_pool.health("ollama")
    if not running:
        raise AppError("Ollama 서버가 실행 중이지 않습니다", code="ollama_down")
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            resp = await c.request(
                "DELETE",
                "http://localhost:11434/api/delete",
                json={"name": model_name},
            )
            resp.raise_for_status()
        return {"ok": True}
    except Exception as e:
        raise AppError(f"모델 삭제 실패: {e}") from e


@app.get("/api/config")
async def config_summary():
    return {
        "current_backend": state.current_backend,
        "agents": [{"name": a, "display": AGENT_DISPLAY[a]} for a in AGENT_ORDER],
        "backends": list(DEFAULT_MODELS.keys()),
    }


# --- WebSocket ---


class WSManager:
    def __init__(self):
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)

    async def send_json(self, ws: WebSocket, data: dict):
        try:
            await ws.send_text(json.dumps(data, ensure_ascii=False))
        except Exception:
            pass


manager = WSManager()


def _collect_stats(orch: Orchestrator, event: dict) -> None:
    if event.get("type") != "message_complete":
        return
    agent = event.get("agent")
    if not isinstance(agent, str):
        return
    model = orch.agents[agent].config.model if agent in orch.agents else ""
    state.storage.add_turn_stat(
        session_id=orch.session_id,
        agent=agent,
        model=model,
        tokens_in=event.get("tokens_in", 0),
        tokens_out=event.get("tokens_out", 0),
        elapsed_ms=event.get("elapsed_ms", 0),
    )
    state.metrics.incr("tokens_in_total", event.get("tokens_in", 0))
    state.metrics.incr("tokens_out_total", event.get("tokens_out", 0))


def _persist_agent_turn(orch: Orchestrator, event: dict) -> None:
    """message_complete 시점의 (user, assistant) 페어를 세션 복원용으로 저장."""
    if event.get("type") != "message_complete":
        return
    agent_name = event.get("agent")
    if not isinstance(agent_name, str):
        return
    agent = orch.agents.get(agent_name)
    if not agent or len(agent.history) < 2:
        return
    u, a = agent.history[-2], agent.history[-1]
    if u.get("role") == "user" and a.get("role") == "assistant":
        state.storage.add_message(orch.session_id, agent_name, "user", u["content"])
        state.storage.add_message(orch.session_id, agent_name, "assistant", a["content"])


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await manager.connect(ws)
    state.ws_count += 1
    state.metrics.set_gauge("ws_connections_active", state.ws_count)

    ws_id = uuid.uuid4().hex[:8]
    ws_token = ws_id_var.set(ws_id)

    async def on_run_finished():
        await manager.send_json(ws, {"type": "run_finished"})

    run_mgr = RunManager(on_finished=on_run_finished)

    async def emit_with_side_effects(event: dict, *, orch: Orchestrator | None = None):
        await manager.send_json(ws, event)
        if orch is not None:
            try:
                _collect_stats(orch, event)
            except Exception as e:
                log.warning("stat collection failed: %s", e)
            try:
                _persist_agent_turn(orch, event)
            except Exception as e:
                log.warning("history persistence failed: %s", e)

    try:
        await manager.send_json(
            ws,
            {
                "type": "hello",
                "current_backend": state.current_backend,
                "agents": AGENT_ORDER,
                "ws_id": ws_id,
                "teams": [
                    {
                        "id": t.id,
                        "name": t.name,
                        "description": t.description,
                        "category": t.category,
                        "is_builtin": t.is_builtin,
                        "agents": [
                            {"id": a.id, "display": a.display, "emoji": a.emoji, "color": a.color}
                            for a in t.agents
                        ],
                    }
                    for t in state.teams.list_all()
                ],
            },
        )

        while True:
            raw = await ws.receive_text()

            try:
                msg = CLIENT_COMMAND_ADAPTER.validate_json(raw)
            except PydValidationError as e:
                await manager.send_json(
                    ws,
                    {
                        "type": "error",
                        "code": "validation",
                        "message": "invalid payload",
                        "detail": e.errors()[:3],
                    },
                )
                state.metrics.incr("errors_total", label="validation")
                continue
            except Exception:
                await manager.send_json(
                    ws, {"type": "error", "code": "bad_json", "message": "bad JSON"}
                )
                continue

            if isinstance(msg, UserInput):
                sess_tok = session_id_var.set(msg.session_id)
                try:
                    try:
                        state.sessions.require_session(msg.session_id)
                    except NotFoundError:
                        await manager.send_json(
                            ws,
                            {"type": "error", "code": "not_found", "message": "세션 없음"},
                        )
                        continue
                    if run_mgr.is_running:
                        await manager.send_json(
                            ws,
                            {"type": "error", "code": "conflict", "message": "이미 실행 중"},
                        )
                        continue
                    state.sessions.record_user_message(msg.session_id, msg.text)

                    orch_holder: dict = {}

                    async def emit_fn(event: dict, _holder: dict = orch_holder) -> None:
                        await emit_with_side_effects(event, orch=_holder.get("orch"))

                    # 세션의 팀 프리셋 조회 (기본 dev)
                    team = state.sessions.team_for_session(msg.session_id)

                    client = await state.client_pool.get(state.current_backend)
                    orch = Orchestrator(
                        client=client,
                        emit=emit_fn,
                        workspace=WORKSPACE_DIR,
                        session_id=msg.session_id,
                        backend=state.current_backend,
                        prompt_overrides=state.configuration.all_prompt_overrides(),
                        model_overrides=state.configuration.model_overrides(state.current_backend),
                        team=team,
                    )
                    # 다중 턴 컨텍스트 복원 (팀의 에이전트 id 기준)
                    histories = state.sessions.load_agent_histories(
                        msg.session_id, team.agent_ids()
                    )
                    for agent_name, hist in histories.items():
                        if hist:
                            orch.update_history(agent_name, hist)
                    orch_holder["orch"] = orch

                    state.metrics.incr("runs_total")
                    await manager.send_json(ws, {"type": "run_started"})
                    try:
                        run_mgr.start(orch, msg.text, msg.session_id)
                    except RuntimeError:
                        await manager.send_json(
                            ws,
                            {"type": "error", "code": "conflict", "message": "이미 실행 중"},
                        )
                finally:
                    session_id_var.reset(sess_tok)

            elif isinstance(msg, CancelRun):
                if run_mgr.cancel():
                    state.metrics.incr("runs_cancelled")
                    await manager.send_json(
                        ws, {"type": "ack", "for_": "cancel_run", "ok": True}
                    )
                else:
                    await manager.send_json(
                        ws,
                        {
                            "type": "ack",
                            "for_": "cancel_run",
                            "ok": False,
                            "detail": "no active run",
                        },
                    )

            elif isinstance(msg, SwitchBackend):
                ok, message = await state.client_pool.health(msg.backend)
                if ok:
                    state.set_backend(msg.backend)
                await manager.send_json(
                    ws,
                    {
                        "type": "backend_switched",
                        "backend": msg.backend,
                        "ok": ok,
                        "message": message,
                    },
                )

            elif isinstance(msg, UpdatePrompt):
                state.configuration.set_prompt(msg.agent, msg.prompt)
                await manager.send_json(
                    ws, {"type": "prompt_updated", "agent": msg.agent}
                )

            elif isinstance(msg, UpdateModel):
                state.configuration.set_model(msg.backend, msg.agent, msg.model)
                await manager.send_json(
                    ws,
                    {
                        "type": "model_updated",
                        "backend": msg.backend,
                        "agent": msg.agent,
                        "model": msg.model,
                    },
                )

            elif isinstance(msg, NewSession):
                sess = state.sessions.create_session(name=msg.name)
                await manager.send_json(
                    ws, {"type": "session_created", "session": sess}
                )

            elif isinstance(msg, ManualVerdict):
                mv_orch: Orchestrator | None = run_mgr.orchestrator
                if mv_orch is not None:
                    mv_orch.inject_manual_verdict(msg.decision, msg.hint)
                    await manager.send_json(
                        ws,
                        {"type": "ack", "for_": "manual_verdict", "ok": True},
                    )
                else:
                    await manager.send_json(
                        ws,
                        {
                            "type": "ack",
                            "for_": "manual_verdict",
                            "ok": False,
                            "detail": "no active run",
                        },
                    )

            elif isinstance(msg, UserFixHint):
                active_orch: Orchestrator | None = run_mgr.orchestrator
                if active_orch is not None:
                    active_orch.inject_user_hint(msg.hint)
                    await manager.send_json(
                        ws,
                        {"type": "ack", "for_": "user_fix_hint", "ok": True},
                    )
                else:
                    await manager.send_json(
                        ws,
                        {
                            "type": "ack",
                            "for_": "user_fix_hint",
                            "ok": False,
                            "detail": "no active run",
                        },
                    )

            elif isinstance(msg, Ping):
                await manager.send_json(ws, {"type": "pong"})

    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("ws loop failure")
    finally:
        await run_mgr.stop_all()
        manager.disconnect(ws)
        state.ws_count = max(0, state.ws_count - 1)
        state.metrics.set_gauge("ws_connections_active", state.ws_count)
        ws_id_var.reset(ws_token)
