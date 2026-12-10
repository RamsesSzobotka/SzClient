from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_names(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for value in values:
        name = value.strip()
        if not name:
            raise ValueError("Los nombres de herramientas no pueden estar vacíos.")
        if name not in cleaned:
            cleaned.append(name)
    return cleaned


class AgentFields(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=4000)
    specialty: str | None = Field(default=None, max_length=160)
    system_prompt: str = Field(min_length=1, max_length=20000)
    allowed_tools: list[str] = Field(default_factory=list)
    allowed_mcp: list[str] = Field(default_factory=list)
    enabled: bool = True

    @field_validator("name", "description", "system_prompt")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El campo no puede estar vacío.")
        return value

    @field_validator("specialty")
    @classmethod
    def strip_specialty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("allowed_tools", "allowed_mcp")
    @classmethod
    def clean_tool_names(cls, values: list[str]) -> list[str]:
        return _clean_names(values)


class AgentCreate(AgentFields):
    agent_type: Literal["main", "specialized"] = "specialized"


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    specialty: str | None = Field(default=None, max_length=160)
    system_prompt: str | None = Field(default=None, min_length=1, max_length=20000)
    allowed_tools: list[str] | None = None
    allowed_mcp: list[str] | None = None
    enabled: bool | None = None
    agent_type: Literal["main", "specialized"] | None = None

    @field_validator("name", "description", "system_prompt")
    @classmethod
    def strip_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("El campo no puede estar vacío.")
        return value

    @field_validator("specialty")
    @classmethod
    def strip_specialty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("allowed_tools", "allowed_mcp")
    @classmethod
    def clean_tool_names(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        return _clean_names(values)


class AgentProposalRequest(BaseModel):
    description: str = Field(min_length=1, max_length=4000)
    model: str = Field(min_length=1, max_length=300)

    @field_validator("description", "model")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class AgentResponse(AgentFields):
    id: str
    agent_type: Literal["main", "specialized"]
    created_at: datetime
    updated_at: datetime


class AgentSummary(BaseModel):
    id: str
    name: str
    description: str
    specialty: str | None
    agent_type: Literal["main", "specialized"]
    allowed_tools: list[str]
    allowed_mcp: list[str]
    enabled: bool
    created_at: datetime
    updated_at: datetime


class AgentCreateRequest(BaseModel):
    acting_agent_id: str = Field(min_length=1, max_length=36)
    agent: AgentCreate


class AgentUpdateRequest(BaseModel):
    acting_agent_id: str = Field(min_length=1, max_length=36)
    agent: AgentUpdate


class AgentChangeResponse(BaseModel):
    status: Literal["pending_approval", "executed", "denied"]
    authorization_id: str
    action: Literal["create", "update", "delete"]
    agent_id: str | None = None
    agent: AgentResponse | None = None
    denial_reason: str | None = None


class AgentAuthorizationDecisionRequest(BaseModel):
    approved: bool
    reason: str | None = Field(default=None, max_length=2000)
    agent: dict[str, object] | None = None

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, reason: str | None) -> str | None:
        if reason is None:
            return None
        return reason.strip() or None


class ToolSummary(BaseModel):
    name: str
    description: str
    requires_approval: bool
    available_to_subagents: bool


class McpServerSummary(BaseModel):
    name: str
    type: Literal["local", "remote"]
    disabled: bool


class AgentPermissionResponse(BaseModel):
    agent_id: str
    name: str
    description: str
    agent_type: Literal["main", "specialized"]
    enabled: bool
    allowed_tools: list[str]
    allowed_mcp: list[str]


class AgentPermissionsUpdate(BaseModel):
    allowed_tools: list[str]
    allowed_mcp: list[str] | None = None

    @field_validator("allowed_tools")
    @classmethod
    def clean_tool_names(cls, values: list[str]) -> list[str]:
        return _clean_names(values)

    @field_validator("allowed_mcp")
    @classmethod
    def clean_mcp_names(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        return _clean_names(values)


class AgentPermissionsChange(BaseModel):
    agent_id: str
    name: str
    agent_type: Literal["main", "specialized"]
    allowed_tools: list[str]
    allowed_mcp: list[str]
    added: list[str]
    removed: list[str]
    added_mcp: list[str]
    removed_mcp: list[str]


class AgentPermissionsResponse(BaseModel):
    agents: list[AgentPermissionResponse]
    tools: list[ToolSummary]
    mcp_servers: list[McpServerSummary]


class AgentAuthorizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chat_id: str
    action: str
    target_agent_id: str | None
    payload: dict[str, object] | None
    status: str
    denial_reason: str | None
    created_at: datetime
    decided_at: datetime | None
    consumed_at: datetime | None
