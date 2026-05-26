"""WS 수신 명령 + 송신 이벤트 Pydantic 스키마."""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter

# --- 클라이언트 → 서버 명령 (discriminated union) ---


class UserInput(BaseModel):
    type: Literal["user_input"]
    text: str = Field(min_length=1, max_length=20_000)
    session_id: str = Field(min_length=1, max_length=64)


class CancelRun(BaseModel):
    type: Literal["cancel_run"]


class SwitchBackend(BaseModel):
    type: Literal["switch_backend"]
    backend: Literal["ollama", "mlx"]


class UpdatePrompt(BaseModel):
    type: Literal["update_prompt"]
    agent: Literal["pm", "architect", "developer", "qa"]
    prompt: str = Field(max_length=200_000)


class UpdateModel(BaseModel):
    type: Literal["update_model"]
    backend: Literal["ollama", "mlx"]
    agent: Literal["pm", "architect", "developer", "qa"]
    model: str = Field(min_length=1, max_length=200)


class NewSession(BaseModel):
    type: Literal["new_session"]
    name: str = Field(min_length=1, max_length=200)


class Ping(BaseModel):
    type: Literal["ping"]


class UserFixHint(BaseModel):
    type: Literal["user_fix_hint"]
    hint: str = Field(min_length=1, max_length=4000)


class ManualVerdict(BaseModel):
    type: Literal["manual_verdict"]
    decision: Literal["APPROVED", "REJECT", "RETRY"]
    hint: str | None = Field(default=None, max_length=4000)


ClientCommand = Annotated[
    Union[
        UserInput,
        CancelRun,
        SwitchBackend,
        UpdatePrompt,
        UpdateModel,
        NewSession,
        Ping,
        UserFixHint,
        ManualVerdict,
    ],
    Field(discriminator="type"),
]

CLIENT_COMMAND_ADAPTER: TypeAdapter[ClientCommand] = TypeAdapter(ClientCommand)


# --- REST DTO ---


class SessionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    backend: Literal["ollama", "mlx"] | None = None
    team_id: str | None = Field(default=None, max_length=48)


class SessionPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    team_id: str | None = Field(default=None, max_length=48)


class PromptUpdate(BaseModel):
    prompt: str = Field(max_length=200_000)


class ModelUpdateDTO(BaseModel):
    backend: Literal["ollama", "mlx"]
    agent: Literal["pm", "architect", "developer", "qa"]
    model: str = Field(min_length=1, max_length=200)


class WorkspaceRunRequest(BaseModel):
    path: str | None = Field(default=None, max_length=1000)
    command: list[str] | None = Field(default=None, min_length=1, max_length=40)
    cwd: str | None = Field(default=None, max_length=1000)
    label: str | None = Field(default=None, max_length=200)
    timeout_sec: float | None = Field(default=None, ge=1, le=120)


# --- 서버 → 클라이언트 이벤트 (참조용, 직렬화는 dict로) ---


class TurnStart(BaseModel):
    type: Literal["turn_start"] = "turn_start"
    agent: str
    agent_display: str
    model: str
    turn: int
    max_turns: int


class MessageChunk(BaseModel):
    type: Literal["message_chunk"] = "message_chunk"
    agent: str
    content: str


class MessageComplete(BaseModel):
    type: Literal["message_complete"] = "message_complete"
    agent: str
    full_content: str
    tokens_in: int = 0
    tokens_out: int = 0
    elapsed_ms: int = 0


class FileSaved(BaseModel):
    type: Literal["file_saved"] = "file_saved"
    path: str
    relative_path: str
    language: str


class Verdict(BaseModel):
    type: Literal["verdict"] = "verdict"
    result: Literal["APPROVED", "REJECT"]


class AutoFix(BaseModel):
    type: Literal["auto_fix"] = "auto_fix"
    count: int
    max: int


class WorkComplete(BaseModel):
    type: Literal["work_complete"] = "work_complete"
    status: Literal["approved", "rejected", "max_turns", "max_fixes", "cancelled"]


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    code: str = "app_error"
    message: str


class Ack(BaseModel):
    type: Literal["ack"] = "ack"
    for_: str
    ok: bool = True
    detail: str | None = None
