from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator


class ChatCreateRequest(BaseModel):
    title: str = Field(default="Nuevo chat", min_length=1, max_length=300)
    workspace_id: str | None = Field(default=None, min_length=1, max_length=36)

    @field_validator("title")
    @classmethod
    def strip_title(cls, title: str) -> str:
        title = title.strip()
        if not title:
            raise ValueError("El título no puede estar vacío.")
        return title


class ChatUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    workspace_id: str | None = Field(default=None, min_length=1, max_length=36)

    @field_validator("title")
    @classmethod
    def strip_title(cls, title: str | None) -> str | None:
        if title is None:
            return None
        title = title.strip()
        if not title:
            raise ValueError("El título no puede estar vacío.")
        return title


class ChatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: int
    workspace_id: str | None
    title: str
    context_tokens: int | None
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chat_id: str
    role: str
    content: str
    status: str
    thinking: str | None
    model: str | None
    metadata_json: dict[str, object]
    created_at: datetime


class ChatStreamRequest(BaseModel):
    # Vacío solo si el mensaje lleva adjuntos.
    content: str = Field(default="", max_length=100_000)
    # El tope se valida en el servicio para responder en español.
    attachment_ids: list[str] = Field(default_factory=list)
    model: str = Field(min_length=3, max_length=320)
    num_ctx: int | None = Field(default=None, gt=0)
    think: bool | None = None
    agent_id: str | None = Field(default=None, min_length=1, max_length=36)


class ChatRegenerateRequest(BaseModel):
    model: str | None = Field(default=None, min_length=3, max_length=320)
    num_ctx: int | None = Field(default=None, gt=0)
    think: bool | None = None
    agent_id: str | None = Field(default=None, min_length=1, max_length=36)


class AgentRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str | None
    agent_name: str
    chat_id: str
    parent_run_id: str | None
    status: str
    task: str
    result: str | None
    error: str | None
    thinking: str | None
    started_at: datetime
    finished_at: datetime | None

    @computed_field
    @property
    def duration_ms(self) -> int | None:
        if self.finished_at is None:
            return None
        return max(0, int((self.finished_at - self.started_at).total_seconds() * 1000))

