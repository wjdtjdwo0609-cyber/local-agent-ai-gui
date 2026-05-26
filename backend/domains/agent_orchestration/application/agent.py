"""에이전트 베이스 클래스 — 백엔드 무관(LLMClient Protocol 사용)."""
from collections.abc import AsyncIterator
from dataclasses import dataclass


@dataclass
class Message:
    from_agent: str
    to_agent: str
    content: str


@dataclass
class AgentConfig:
    name: str
    role: str
    model: str
    system_prompt: str


class Agent:
    def __init__(self, config: AgentConfig, client):
        self.config = config
        self.client = client
        self.history: list[dict] = []

    @property
    def name(self) -> str:
        return self.config.name

    def remember(self, role: str, content: str):
        self.history.append({"role": role, "content": content})

    async def think_stream(self, user_input: str) -> AsyncIterator[tuple[str, dict]]:
        """
        (chunk, meta) 튜플을 yield.
        meta는 done 시점에 토큰 카운트 등을 담음. 보통은 빈 dict.
        """
        self.remember("user", user_input)
        parts: list[str] = []
        async for chunk, meta in self.client.chat_stream(
            model=self.config.model,
            system=self.config.system_prompt,
            messages=self.history,
            temperature=0.7,
        ):
            parts.append(chunk)
            yield chunk, meta
        self.remember("assistant", "".join(parts))

    def reset(self):
        self.history.clear()
