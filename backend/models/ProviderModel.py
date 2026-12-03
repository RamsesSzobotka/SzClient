import re
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator


_PROVIDER_TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,39}$")

ProviderStatus = Literal["ready", "incomplete", "disabled"]


def _normalize_name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("El nombre del proveedor no puede estar vacío.")
    return value


def _normalize_base_url(value: str) -> str:
    value = value.strip().rstrip("/")
    if not value.startswith(("http://", "https://")):
        raise ValueError("La URL base debe empezar por http:// o https://.")
    return value


def _normalize_provider_type(value: str) -> str:
    value = value.strip().lower()
    if value == "ollama":
        raise ValueError(
            "Ollama local es un proveedor compartido y no se puede crear desde la cuenta."
        )
    if not _PROVIDER_TYPE_PATTERN.match(value):
        raise ValueError(
            "El tipo de proveedor solo admite minúsculas, números y guiones bajos."
        )
    return value


def _normalize_api_key(value: SecretStr | None) -> SecretStr | None:
    if value is None:
        return None
    if not value.get_secret_value().strip():
        raise ValueError("La API key no puede estar vacía.")
    return value


class ProviderCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider_type: str = Field(default="openai_compatible", min_length=1, max_length=40)
    base_url: str = Field(min_length=1, max_length=2048)
    api_key: SecretStr

    @field_validator("name")
    @classmethod
    def strip_name(cls, name: str) -> str:
        return _normalize_name(name)

    @field_validator("provider_type")
    @classmethod
    def validate_provider_type(cls, provider_type: str) -> str:
        return _normalize_provider_type(provider_type)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, base_url: str) -> str:
        return _normalize_base_url(base_url)

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, api_key: SecretStr) -> SecretStr:
        normalized = _normalize_api_key(api_key)
        assert normalized is not None
        return normalized


class ProviderUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    base_url: str | None = Field(default=None, min_length=1, max_length=2048)
    api_key: SecretStr | None = None
    enabled: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, name: str | None) -> str | None:
        return None if name is None else _normalize_name(name)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, base_url: str | None) -> str | None:
        return None if base_url is None else _normalize_base_url(base_url)

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, api_key: SecretStr | None) -> SecretStr | None:
        return _normalize_api_key(api_key)


class ProviderResponse(BaseModel):
    id: str
    name: str
    provider_type: str
    base_url: str | None
    enabled: bool
    shared: bool
    has_api_key: bool
    status: ProviderStatus
    warning: str | None = None


class ProviderModelResponse(BaseModel):
    id: str
    provider_id: str
    provider_type: Literal["local", "cloud"]
    model: str
    provider_name: str | None
    context_length: int | None
    num_ctx: int | None
    capabilities: list[str]
