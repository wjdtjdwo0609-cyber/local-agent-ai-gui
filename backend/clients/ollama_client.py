"""Ollama HTTP 비동기 클라이언트 — 스트리밍 + 토큰 카운트 + 동시성 락."""
import asyncio
import json
from collections.abc import AsyncIterator

import httpx

OLLAMA_URL = "http://localhost:11434"


class OllamaClient:
    backend_name = "ollama"

    def __init__(self, base_url: str = OLLAMA_URL):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=10.0))
        # 동일 인스턴스에 동시 스트림 요청이 들어오면 레이스 위험 → 직렬화
        self._stream_lock = asyncio.Lock()

    async def chat_stream(
        self,
        model: str,
        system: str,
        messages: list[dict],
        temperature: float = 0.7,
    ) -> AsyncIterator[tuple[str, dict]]:
        payload = {
            "model": model,
            "messages": [{"role": "system", "content": system}, *messages],
            "stream": True,
            "options": {"temperature": temperature},
            "keep_alive": "30m",
        }
        async with self._stream_lock:
            async with self.client.stream(
                "POST", f"{self.base_url}/api/chat", json=payload
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    content = data.get("message", {}).get("content", "")
                    if data.get("done"):
                        meta = {
                            "done": True,
                            "tokens_in": data.get("prompt_eval_count", 0),
                            "tokens_out": data.get("eval_count", 0),
                        }
                        if content:
                            yield content, meta
                        else:
                            yield "", meta
                        return
                    if content:
                        yield content, {}

    async def list_models(self) -> list[str]:
        resp = await self.client.get(f"{self.base_url}/api/tags")
        resp.raise_for_status()
        return [m["name"] for m in resp.json().get("models", [])]

    async def health_check(self) -> tuple[bool, str]:
        try:
            resp = await self.client.get(f"{self.base_url}/api/tags", timeout=2.0)
            resp.raise_for_status()
            count = len(resp.json().get("models", []))
            return True, f"Ollama OK ({count}개 모델)"
        except Exception as e:
            return False, f"Ollama 연결 실패: {e}"

    async def close(self) -> None:
        await self.client.aclose()
