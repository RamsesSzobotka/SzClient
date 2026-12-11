import re
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, field_validator


_NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"


class McpTimeout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    startup: int | None = Field(default=None, ge=1)
    catalog: int | None = Field(default=None, ge=1)
    execution: int | None = Field(default=None, ge=1)


class McpLocalServer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["local"]
    command: list[str] = Field(min_length=1)
    cwd: str | None = None
    environment: dict[str, str] = Field(default_factory=dict)
    disabled: bool = False
    timeout: McpTimeout | None = None

    @field_validator("command")
    @classmethod
    def validate_command(cls, command: list[str]) -> list[str]:
        if any(not part.strip() for part in command):
            raise ValueError("El comando no puede contener valores vacíos.")
        return command


class McpRemoteServer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["remote"]
    url: str = Field(min_length=1, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    disabled: bool = False
    timeout: McpTimeout | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, url: str) -> str:
        parsed = urlsplit(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("La URL remota debe ser una URL absoluta HTTP o HTTPS.")
        return url.strip()

    @field_validator("headers")
    @classmethod
    def validate_headers_no_newlines(cls, headers: dict[str, str]) -> dict[str, str]:
        for key, value in headers.items():
            if "\n" in value or "\r" in value:
                raise ValueError(f"El valor de «{key}» no puede contener saltos de línea.")
        return headers


McpServerConfig = Annotated[
    McpLocalServer | McpRemoteServer,
    Field(discriminator="type"),
]
_MCP_SERVER_ADAPTER = TypeAdapter(McpServerConfig)
_NAME_RE = re.compile(_NAME_PATTERN)


class McpServerUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64, pattern=_NAME_PATTERN)
    server: dict[str, Any]


class McpServerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    server: dict[str, Any]


class McpServerTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64, pattern=_NAME_PATTERN)
    server: dict[str, Any]


class McpServerTestResponse(BaseModel):
    ok: bool
    error: str | None = None
    tools: list[str] = Field(default_factory=list)


class McpServerTool(BaseModel):
    name: str
    description: str


class McpServerResponse(BaseModel):
    name: str
    server: dict[str, Any]
    status: Literal["connected", "connecting", "disabled", "error"] = "disabled"
    error: str | None = None
    tools: list[McpServerTool] = Field(default_factory=list)


def validate_server_name(name: str) -> str:
    if not _NAME_RE.fullmatch(name):
        raise ValueError(
            "El nombre solo puede incluir letras, números, guiones y guiones bajos."
        )
    return name


def parse_mcp_server(data: dict[str, Any]) -> McpLocalServer | McpRemoteServer:
    try:
        return _MCP_SERVER_ADAPTER.validate_python(data)
    except ValidationError as error:
        details = []
        for item in error.errors(include_input=False, include_context=False):
            location = ".".join(str(part) for part in item["loc"])
            details.append(f"{location}: {item['msg']}")
        raise ValueError("Definición MCP inválida. " + "; ".join(details)) from error
