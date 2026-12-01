from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    content: str = Field(min_length=1, max_length=100_000)
    model: str = Field(min_length=3, max_length=320)
    num_ctx: int | None = Field(default=None, gt=0)
    think: bool | None = None


class ChatRegenerateRequest(BaseModel):
    model: str | None = Field(default=None, min_length=3, max_length=320)
    num_ctx: int | None = Field(default=None, gt=0)
    think: bool | None = None

