from typing import Literal

from pydantic import BaseModel


class ProviderModelResponse(BaseModel):
    id: str
    provider_id: str
    provider_type: Literal["local", "cloud"]
    model: str
    provider_name: str | None
    context_length: int | None
    capabilities: list[str]
