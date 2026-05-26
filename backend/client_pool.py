"""LLM 클라이언트 캐시 + 헬스 재확인 + 실패 시 자동 eviction."""
from __future__ import annotations

import asyncio

from .clients import LLMClient, get_client


class ClientPool:
    """
    백엔드별 `LLMClient` 인스턴스를 캐싱한다.
    헬스체크가 실패하면 캐시를 비워 다음 호출에서 재초기화(= 의존성 설치 후 복구 가능).
    """

    def __init__(self) -> None:
        self._cache: dict[str, LLMClient] = {}
        self._lock = asyncio.Lock()

    async def get(self, backend: str) -> LLMClient:
        async with self._lock:
            if backend not in self._cache:
                self._cache[backend] = get_client(backend)
            return self._cache[backend]

    async def evict(self, backend: str) -> None:
        async with self._lock:
            client = self._cache.pop(backend, None)
        if client is not None:
            try:
                await client.close()
            except Exception:
                pass

    async def health(self, backend: str) -> tuple[bool, str]:
        try:
            client = await self.get(backend)
            ok, msg = await client.health_check()
        except Exception as e:
            await self.evict(backend)
            return False, f"{backend} 초기화 실패: {e}"
        if not ok:
            await self.evict(backend)
        return ok, msg

    async def close_all(self) -> None:
        async with self._lock:
            clients = list(self._cache.values())
            self._cache.clear()
        for c in clients:
            try:
                await c.close()
            except Exception:
                pass

    def snapshot(self) -> list[str]:
        return list(self._cache.keys())
