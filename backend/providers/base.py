from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Literal

ProviderType = Literal["local", "cloud"]


@dataclass(frozen=True)
class ProviderModel:
    id: str
    provider_id: str
    provider_type: ProviderType
    model: str
    provider_name: str | None = None
    context_length: int | None = None
    num_ctx: int | None = None
    capabilities: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ProviderToolCall:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ProviderMessage:
    role: str
    content: str
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: Sequence[ProviderToolCall] = ()
    # Imágenes del turno como data URL: "data:image/png;base64,<datos>".
    images: tuple[str, ...] = ()


@dataclass(frozen=True)
class GenerationChunk:
    kind: Literal["token", "thinking", "usage", "tool_call"]
    content: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    tool_call_index: int | None = None
    tool_call_id: str | None = None
    tool_name: str | None = None


class ProviderError(RuntimeError):
    pass


class ModelProvider(ABC):
    provider_id: str
    provider_type: ProviderType
    # Opciones propias de Ollama que no todos los proveedores aceptan.
    supports_num_ctx: bool = False
    supports_think: bool = False

    @abstractmethod
    async def list_models(self) -> list[ProviderModel]:
        raise NotImplementedError

    async def get_model_context(self, model: str) -> tuple[int | None, int | None]:
        return None, None

    @abstractmethod
    def generate_stream(
        self,
        model: str,
        messages: Sequence[ProviderMessage],
        *,
        num_ctx: int | None = None,
        think: bool | None = None,
        tools: Sequence[dict[str, object]] | None = None,
    ) -> AsyncIterator[GenerationChunk]:
        raise NotImplementedError

    @abstractmethod
    async def embed(self, model: str, inputs: Sequence[str]) -> list[list[float]]:
        raise NotImplementedError
