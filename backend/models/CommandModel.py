from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CommandRunRequest(BaseModel):
    command: str = Field(min_length=1, max_length=4000)
    cwd: str = Field(default="", max_length=4096)
    background: bool = False

    @field_validator("command")
    @classmethod
    def strip_command(cls, command: str) -> str:
        command = command.strip()
        if not command:
            raise ValueError("El comando no puede estar vacío.")
        return command

    @field_validator("cwd")
    @classmethod
    def normalize_cwd(cls, cwd: str) -> str:
        # Solo se recorta la barra final: una ruta absoluta debe llegar al guard de
        # WorkspaceService y rechazarse con 400, no reinterpretarse como relativa.
        return cwd.strip().replace("\\", "/").rstrip("/") or "."


class CommandRunResponse(BaseModel):
    status: Literal["pending_approval", "executed", "denied", "background"]
    authorization_id: str
    command: str
    cwd: str
    output: str | None = None
    exit_code: int | None = None
    duration_ms: int | None = None
    denial_reason: str | None = None
    process_id: str | None = None
    pid: int | None = None


class AuthorizationDecisionRequest(BaseModel):
    approved: bool
    reason: str | None = Field(default=None, max_length=2000)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, reason: str | None) -> str | None:
        if reason is None:
            return None
        return reason.strip() or None


class AuthorizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chat_id: str
    tool_call_id: str
    command: str
    cwd: str
    status: str
    denial_reason: str | None
    created_at: datetime
    decided_at: datetime | None
    consumed_at: datetime | None
