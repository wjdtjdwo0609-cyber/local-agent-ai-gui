"""Prompt, model, and template configuration use cases."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ....agents import prompts
from ....config import AGENT_DISPLAY, AGENT_ORDER, DEFAULT_MODELS
from ....errors import NotFoundError, ValidationError


class ConfigurationService:
    """Application service for reusable prompt/model/template operations."""

    def __init__(self, storage: Any, current_backend: Callable[[], str]) -> None:
        self.storage = storage
        self._current_backend = current_backend

    # --- templates ---

    def list_templates(self) -> list[dict]:
        return self.storage.list_templates()

    def create_template(
        self,
        *,
        title: str,
        body: str,
        tags: str = "",
        pinned: bool = False,
    ) -> dict:
        title = title.strip()
        body = body.strip()
        if not title or not body:
            raise ValidationError("title과 body 필수")
        return self.storage.create_template(
            title=title,
            body=body,
            tags=tags,
            pinned=pinned,
        )

    def update_template(self, template_id: int, payload: dict) -> None:
        self.storage.update_template(
            template_id,
            title=payload.get("title"),
            body=payload.get("body"),
            tags=payload.get("tags"),
            pinned=payload.get("pinned"),
        )

    def delete_template(self, template_id: int) -> None:
        self.storage.delete_template(template_id)

    def use_template(self, template_id: int) -> None:
        self.storage.bump_template_usage(template_id)

    # --- prompts ---

    def list_prompts(self) -> list[dict]:
        overrides = self.storage.all_prompts()
        merged = {**prompts.DEFAULTS, **overrides}
        return [
            {
                "agent": agent,
                "display": AGENT_DISPLAY[agent],
                "prompt": merged[agent],
                "is_custom": agent in overrides,
            }
            for agent in AGENT_ORDER
        ]

    def get_prompt(self, agent: str) -> dict:
        if agent not in AGENT_ORDER:
            raise NotFoundError("unknown agent")
        overrides = self.storage.all_prompts()
        merged = {**prompts.DEFAULTS, **overrides}
        return {
            "agent": agent,
            "prompt": merged[agent],
            "default": prompts.DEFAULTS[agent],
            "is_custom": agent in overrides,
        }

    def set_prompt(self, agent: str, prompt: str) -> dict:
        if agent not in AGENT_ORDER:
            raise NotFoundError("unknown agent")
        if not prompt.strip():
            self.storage.reset_prompt(agent)
            return {"ok": True, "reset": True}
        self.storage.set_prompt(agent, prompt)
        return {"ok": True, "reset": False}

    def all_prompt_overrides(self) -> dict[str, str]:
        return self.storage.all_prompts()

    # --- models ---

    def list_models(self, backend: str | None = None) -> dict:
        selected_backend = backend or self._current_backend()
        if selected_backend not in DEFAULT_MODELS:
            raise ValidationError("unknown backend")
        overrides = self.storage.get_models(selected_backend)
        merged = {**DEFAULT_MODELS[selected_backend], **overrides}
        return {
            "backend": selected_backend,
            "models": [
                {
                    "agent": agent,
                    "display": AGENT_DISPLAY[agent],
                    "model": merged[agent],
                    "is_custom": agent in overrides,
                    "default": DEFAULT_MODELS[selected_backend][agent],
                }
                for agent in AGENT_ORDER
            ],
        }

    def set_model(self, backend: str, agent: str, model: str) -> None:
        self.storage.set_model(backend, agent, model)

    def model_overrides(self, backend: str) -> dict[str, str]:
        return self.storage.get_models(backend)
