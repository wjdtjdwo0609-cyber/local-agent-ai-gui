"""공용 픽스처 — tmp DB, FakeLLMClient, TestClient."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

# --- Fake LLM Client (Ollama/MLX 대체) ---


class FakeLLMClient:
    """
    미리 프로그래밍된 (chunk, meta) 시퀀스를 yield하는 Protocol 구현체.

    사용법:
        fake = FakeLLMClient(scripts={
            "pm": ["분석 완료 ", "@architect"],
            "architect": ["설계함 ", "@developer"],
            "developer": ["```python hello.py\nprint('hi')\n``` @qa"],
            "qa": ["판정: APPROVED"],
        })
        # 각 chat_stream 호출 시 `model` 이름에 에이전트 이름을 포함시키거나
        # system 프롬프트로 어떤 에이전트인지 판별해서 스크립트 선택.
    """

    backend_name = "fake"

    def __init__(self, scripts: dict[str, list[str]] | None = None):
        self.scripts = scripts or {}
        self.captured: list[dict] = []  # 각 호출의 (model, system, messages, temp)

    def set_response(self, agent: str, chunks: list[str]) -> None:
        self.scripts[agent] = chunks

    async def chat_stream(
        self,
        model: str,
        system: str,
        messages: list[dict],
        temperature: float = 0.7,
    ) -> AsyncIterator[tuple[str, dict]]:
        self.captured.append(
            {
                "model": model,
                "system": system,
                "messages": [dict(m) for m in messages],
                "temperature": temperature,
            }
        )
        agent = self._detect_agent(system)
        chunks = self.scripts.get(agent, ["(no script)"])
        for ch in chunks:
            await asyncio.sleep(0)
            yield ch, {}
        # 종료 meta
        total = "".join(chunks)
        yield "", {"done": True, "tokens_in": len(system), "tokens_out": len(total)}

    @staticmethod
    def _detect_agent(system: str) -> str:
        """프롬프트 첫 줄(정체성 선언)만 보고 에이전트 판정."""
        head = system.split("\n", 1)[0]
        if "프로젝트 매니저" in head or "PM" in head:
            return "pm"
        if "아키텍트" in head:
            return "architect"
        if "개발자" in head or "Developer" in head:
            return "developer"
        if "품질 검증" in head or "QA" in head:
            return "qa"
        return "pm"

    async def health_check(self) -> tuple[bool, str]:
        return True, "fake OK"

    async def close(self) -> None:
        pass


# --- tmp workspace / DB ---


@pytest.fixture
def tmp_workspace(tmp_path: Path, monkeypatch) -> Path:
    """격리된 workspace + DB. backend.config 값 교체."""
    from backend import config

    ws = tmp_path / "workspace"
    data = tmp_path / "data"
    ws.mkdir()
    data.mkdir()

    monkeypatch.setattr(config, "WORKSPACE_DIR", ws)
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "DB_PATH", data / "test.db")
    return tmp_path


@pytest.fixture
def storage(tmp_workspace):
    from backend import config
    from backend.storage import Storage

    return Storage(db_path=config.DB_PATH)


@pytest.fixture
def fake_client():
    return FakeLLMClient(
        scripts={
            "pm": ["## 분석\n간단한 요청이다.\n\n## 다음 단계\n@architect 설계해줘"],
            "architect": ["## 설계\n간단한 구조.\n\n@developer 구현해줘"],
            "developer": [
                "## 구현\n```python hello.py\nprint('hello')\n```\n\n@qa 검증"
            ],
            "qa": ["## 검증\n문제 없음.\n\n판정: APPROVED"],
        }
    )


@pytest.fixture
def rest_client(tmp_workspace, monkeypatch):
    """FastAPI TestClient — fake 백엔드로 app을 준비."""
    from fastapi.testclient import TestClient

    from backend import api as api_mod
    from backend import config
    from backend.app_state import AppState
    from backend.storage import Storage

    # 격리된 AppState로 재초기화
    monkeypatch.setattr(api_mod, "WORKSPACE_DIR", config.WORKSPACE_DIR)
    api_mod.state = AppState(storage=Storage(db_path=config.DB_PATH))

    fake = FakeLLMClient()

    class _FakePool:
        def __init__(self):
            self._cache = {"fake": fake}

        async def get(self, backend):
            fake.backend_name = backend
            return fake

        async def health(self, backend):
            return True, "fake OK"

        async def evict(self, backend):
            pass

        async def close_all(self):
            pass

        def snapshot(self):
            return ["fake"]

    api_mod.state.client_pool = _FakePool()  # type: ignore[assignment]

    with TestClient(api_mod.app) as c:
        yield c, fake
