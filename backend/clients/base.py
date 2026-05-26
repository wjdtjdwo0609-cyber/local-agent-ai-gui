"""LLM 클라이언트 Protocol — Ollama/MLX 공통 인터페이스."""
from collections.abc import AsyncIterator
from typing import Protocol


class LLMClient(Protocol):
    backend_name: str

    def chat_stream(
        self,
        model: str,
        system: str,
        messages: list[dict],
        temperature: float = 0.7,
    ) -> AsyncIterator[tuple[str, dict]]:
        """
        (chunk, meta) 튜플 제너레이터.
        meta는 보통 {}이며, 스트림 종료 직전 청크에 다음 키가 담길 수 있음:
          - tokens_in: 프롬프트 토큰 수
          - tokens_out: 생성 토큰 수
          - done: True
        """
        ...

    async def health_check(self) -> tuple[bool, str]:
        """(ok, message) — 백엔드 준비 상태."""
        ...

    async def close(self) -> None:
        ...
