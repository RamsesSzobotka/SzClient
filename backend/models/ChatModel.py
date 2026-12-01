from pydantic import BaseModel, Field


class ChatStreamRequest(BaseModel):
    content: str = Field(min_length=1, max_length=100_000)
    model: str = Field(min_length=3, max_length=320)
    num_ctx: int | None = Field(default=None, gt=0)
    think: bool | None = None

