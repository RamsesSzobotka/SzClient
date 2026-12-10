import hashlib
import json
import logging
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from core.config.settings import get_settings
from core.db.models import (
    Agent,
    AgentAuthorizationRequest,
    AgentConfig,
    Chat,
    Message,
    User,
    utc_now,
)
from models.AgentModel import (
    AgentAuthorizationDecisionRequest,
    AgentChangeResponse,
    AgentCreate,
    AgentPermissionResponse,
    AgentPermissionsChange,
    AgentPermissionsUpdate,
    AgentResponse,
    AgentSummary,
    AgentUpdate,
    McpServerSummary,
    ToolSummary,
)
from services import McpConfigService
from services.ChatService import get_user_chat
from services.ToolCatalog import TOOLS
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

REGISTERED_TOOLS = frozenset(
    name
    for name, spec in TOOLS.items()
    if not spec.agent_management and not spec.agent_delegation
)
AGENT_MANAGEMENT_TOOLS = frozenset(
    name for name, spec in TOOLS.items() if spec.agent_management
)
AGENT_DELEGATION_TOOLS = frozenset(
    name for name, spec in TOOLS.items() if spec.agent_delegation
)
ALLOWED_TOOLS = frozenset(TOOLS)
SUBAGENT_FORBIDDEN_TOOLS = AGENT_MANAGEMENT_TOOLS | AGENT_DELEGATION_TOOLS
TOOL_NAMES_BY_ACTION = {
    "create": "create_agent",
    "update": "update_agent",
    "delete": "delete_agent",
}


class AgentNotFoundError(Exception):
    pass


class AgentConflictError(Exception):
    pass


class AgentValidationError(Exception):
    pass


class AgentPermissionError(Exception):
    pass


def validate_allowed_tools(agent_type: str, tools: list[str]) -> None:
    if "*" in tools:
        if agent_type != "main":
            raise AgentValidationError(
                "Solo los agentes principales pueden usar todas las herramientas ('*')."
            )
        return
    unknown = sorted(tool for tool in tools if tool not in ALLOWED_TOOLS)
    if unknown:
        raise AgentValidationError(
            f"Herramientas no registradas: {', '.join(unknown)}."
        )
    if agent_type != "main" and any(tool in SUBAGENT_FORBIDDEN_TOOLS for tool in tools):
        raise AgentValidationError(
            "Un subagente no puede administrar agentes ni delegar tareas."
        )


def validate_allowed_mcp(agent_type: str, servers: list[str]) -> None:
    if "*" in servers:
        if agent_type != "main":
            raise AgentValidationError(
                "Solo los agentes principales pueden usar todos los servidores MCP ('*')."
            )
        return
    try:
        configured = {
            item["name"] for item in McpConfigService.list_mcp_servers()
        }
    except McpConfigService.McpConfigError:
        configured = None
    if configured is not None:
        unknown = sorted(name for name in servers if name not in configured)
        if unknown:
            raise AgentValidationError(
                f"Servidores MCP no configurados: {', '.join(unknown)}."
            )


def _prompts_root() -> Path:
    settings = get_settings()
    return settings.resolved_path(settings.agents_prompts_dir)


def _prompt_file(agent: Agent) -> Path | None:
    if not agent.prompt_path:
        return None
    return _prompts_root() / Path(agent.prompt_path)


def _prompt_relative_path(name: str, agent_id: str) -> str:
    normalized = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")[:40]
    return f"subAgents/{slug or 'agente'}-{agent_id[:8]}.md"


def _write_prompt(agent: Agent, content: str) -> None:
    path = _prompt_file(agent)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            dir=path.parent, prefix=".prompt-", suffix=".md"
        )
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(f"{content.strip()}\n")
        os.replace(temporary, path)
    except OSError as error:
        raise AgentValidationError(
            "No se pudo guardar el system prompt del agente."
        ) from error


def _delete_prompt(agent: Agent) -> None:
    _unlink_prompt(_prompt_file(agent))


def _unlink_prompt(path: Path | None) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("No se pudo borrar el archivo de prompt %s", path)


def _read_prompt(agent: Agent) -> str | None:
    path = _prompt_file(agent)
    if path is None or not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        logger.warning("No se pudo leer el prompt del agente %s", agent.id)
        return None


def _config(db: Session, agent_id: str) -> AgentConfig | None:
    return db.get(AgentConfig, agent_id)


def _allowed_tools(db: Session, agent: Agent) -> list[str]:
    config = _config(db, agent.id)
    return list(config.allowed_tools) if config is not None else []


def _allowed_mcp(db: Session, agent: Agent) -> list[str]:
    config = _config(db, agent.id)
    return list(config.allowed_mcp) if config is not None else []


def _is_read_only_agent(agent: Agent) -> bool:
    return agent.agent_type == "main" and (
        agent.name.casefold() == "plan"
        or agent.prompt_path == "mainAgents/plan.md"
    )


def effective_tools(db: Session, agent: Agent) -> list[str]:
    allowed = _allowed_tools(db, agent)
    if "*" in allowed:
        allowed = sorted(ALLOWED_TOOLS)
    if agent.agent_type == "specialized":
        allowed = [name for name in allowed if name not in SUBAGENT_FORBIDDEN_TOOLS]
    if _is_read_only_agent(agent):
        read_only_tools = {
            "list_files",
            "read_file",
            "search_files",
            "search_in_files",
            "list_agents",
            "get_agent",
            "delegate_task",
            "list_executions",
            "get_execution_result",
        }
        allowed = [name for name in allowed if name in read_only_tools]
    return allowed


def effective_mcp(db: Session, agent: Agent) -> list[str]:
    allowed = _allowed_mcp(db, agent)
    if "*" in allowed:
        try:
            allowed = sorted(
                item["name"] for item in McpConfigService.list_mcp_servers()
            )
        except McpConfigService.McpConfigError:
            allowed = []
    if _is_read_only_agent(agent):
        return []
    return allowed


def _require_agent(db: Session, agent_id: str | None) -> Agent:
    agent = db.get(Agent, agent_id) if agent_id else None
    if agent is None:
        raise AgentNotFoundError("No se encontró el agente.")
    return agent


def _ensure_name_free(
    db: Session, name: str, exclude_agent_id: str | None = None
) -> None:
    query = select(Agent.id).where(Agent.name == name)
    if exclude_agent_id is not None:
        query = query.where(Agent.id != exclude_agent_id)
    if db.scalar(query) is not None:
        raise AgentConflictError("Ya existe un agente con ese nombre.")


def list_agents(db: Session) -> list[Agent]:
    return list(db.scalars(select(Agent).order_by(Agent.name)))


def serialize_summary(db: Session, agent: Agent) -> AgentSummary:
    config = _config(db, agent.id)
    return AgentSummary(
        id=agent.id,
        name=agent.name,
        description=agent.description,
        specialty=agent.specialty,
        agent_type=agent.agent_type,
        allowed_tools=list(config.allowed_tools) if config is not None else [],
        allowed_mcp=list(config.allowed_mcp) if config is not None else [],
        enabled=agent.enabled,
        created_at=agent.created_at,
        updated_at=agent.updated_at,
    )


def serialize_agent(db: Session, agent: Agent) -> AgentResponse:
    summary = serialize_summary(db, agent)
    return AgentResponse(
        **summary.model_dump(),
        system_prompt=_read_prompt(agent) or "",
    )


def get_agent(db: Session, agent_id: str) -> Agent:
    return _require_agent(db, agent_id)


def list_tools() -> list[ToolSummary]:
    return [
        ToolSummary(
            name=spec.name,
            description=spec.description,
            requires_approval=spec.requires_approval,
            available_to_subagents=(
                not spec.agent_management and not spec.agent_delegation
            ),
        )
        for spec in sorted(TOOLS.values(), key=lambda spec: spec.name)
    ]


def list_permissions(db: Session) -> list[AgentPermissionResponse]:
    permissions: list[AgentPermissionResponse] = []
    for agent in list_agents(db):
        config = _config(db, agent.id)
        permissions.append(
            AgentPermissionResponse(
                agent_id=agent.id,
                name=agent.name,
                description=agent.description,
                agent_type=agent.agent_type,
                enabled=agent.enabled,
                allowed_tools=list(config.allowed_tools) if config else [],
                allowed_mcp=list(config.allowed_mcp) if config else [],
            )
        )
    return permissions


def list_mcp_servers_for_permissions() -> list[McpServerSummary]:
    try:
        records = McpConfigService.list_mcp_servers()
    except McpConfigService.McpConfigError:
        return []
    return [
        McpServerSummary(
            name=record["name"],
            type=record["server"]["type"],
            disabled=bool(record["server"].get("disabled", False)),
        )
        for record in records
    ]


def update_permissions(
    db: Session, agent_id: str, payload: AgentPermissionsUpdate
) -> AgentPermissionsChange:
    agent = _require_agent(db, agent_id)
    current = _allowed_tools(db, agent)
    current_mcp = _allowed_mcp(db, agent)
    changes: dict[str, object] = {"allowed_tools": payload.allowed_tools}
    if payload.allowed_mcp is not None:
        changes["allowed_mcp"] = payload.allowed_mcp
    agent = update_agent(db, agent.id, AgentUpdate(**changes))
    allowed = _allowed_tools(db, agent)
    allowed_mcp = _allowed_mcp(db, agent)
    return AgentPermissionsChange(
        agent_id=agent.id,
        name=agent.name,
        agent_type=agent.agent_type,
        allowed_tools=allowed,
        allowed_mcp=allowed_mcp,
        added=sorted(set(allowed) - set(current)),
        removed=sorted(set(current) - set(allowed)),
        added_mcp=sorted(set(allowed_mcp) - set(current_mcp)),
        removed_mcp=sorted(set(current_mcp) - set(allowed_mcp)),
    )


def create_agent(db: Session, payload: AgentCreate) -> Agent:
    validate_allowed_tools(payload.agent_type, payload.allowed_tools)
    validate_allowed_mcp(payload.agent_type, payload.allowed_mcp)
    _ensure_name_free(db, payload.name)
    agent_id = str(uuid4())
    agent = Agent(
        id=agent_id,
        name=payload.name,
        description=payload.description,
        specialty=payload.specialty,
        agent_type=payload.agent_type,
        prompt_path=_prompt_relative_path(payload.name, agent_id),
        enabled=payload.enabled,
    )
    config = AgentConfig(
        agent_id=agent_id,
        allowed_tools=payload.allowed_tools,
        allowed_mcp=payload.allowed_mcp,
    )
    _write_prompt(agent, payload.system_prompt)
    db.add_all([agent, config])
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        _delete_prompt(agent)
        raise AgentConflictError("Ya existe un agente con ese nombre.") from error
    db.refresh(agent)
    return agent


def _prepare_update(
    db: Session, agent: Agent, payload: AgentUpdate
) -> dict[str, object]:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise AgentValidationError("No se indicaron cambios en el agente.")
    name = fields.get("name", agent.name)
    if name != agent.name:
        _ensure_name_free(db, str(name), exclude_agent_id=agent.id)
    agent_type = str(fields.get("agent_type", agent.agent_type))
    allowed_tools = fields.get("allowed_tools")
    if allowed_tools is None:
        allowed_tools = _allowed_tools(db, agent)
    validate_allowed_tools(agent_type, list(allowed_tools))
    allowed_mcp = fields.get("allowed_mcp")
    if "allowed_mcp" in fields:
        validate_allowed_mcp(agent_type, list(allowed_mcp or []))
    return fields


def update_agent(db: Session, agent_id: str, payload: AgentUpdate) -> Agent:
    agent = _require_agent(db, agent_id)
    fields = _prepare_update(db, agent, payload)
    for field in ("name", "description", "specialty", "agent_type", "enabled"):
        if field in fields:
            setattr(agent, field, fields[field])
    config = _config(db, agent.id)
    if config is None:
        config = AgentConfig(agent_id=agent.id)
        db.add(config)
    if "allowed_tools" in fields:
        config.allowed_tools = fields["allowed_tools"]
    if "allowed_mcp" in fields:
        config.allowed_mcp = fields["allowed_mcp"] or []
    if "system_prompt" in fields:
        _write_prompt(agent, str(fields["system_prompt"]))
    agent.updated_at = utc_now()
    db.commit()
    db.refresh(agent)
    return agent


def delete_agent(db: Session, agent_id: str) -> None:
    agent = _require_agent(db, agent_id)
    prompt_file = _prompt_file(agent)
    db.delete(agent)
    db.commit()
    _unlink_prompt(prompt_file)


def _request_hash(
    action: str, target_agent_id: str | None, payload: dict[str, object] | None
) -> str:
    raw = json.dumps(
        {"action": action, "target": target_agent_id, "payload": payload},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _record_tool_message(
    db: Session,
    chat: Chat,
    request: AgentAuthorizationRequest,
    status: str,
    agent: Agent | None = None,
    deleted_agent_id: str | None = None,
) -> None:
    tool = TOOL_NAMES_BY_ACTION[request.action]
    if status == "pending_approval":
        content = f"Pendiente de aprobación: {tool}."
    elif status == "denied":
        content = request.denial_reason or "El usuario denegó la operación sobre el agente."
    elif request.action == "delete":
        content = "Subagente eliminado."
    else:
        content = f"Subagente {agent.name} {'creado' if request.action == 'create' else 'actualizado'}."
    if agent is not None:
        agent_id = agent.id
    else:
        agent_id = deleted_agent_id or request.target_agent_id
    db.add(
        Message(
            chat_id=chat.id,
            role="tool",
            content=content,
            status="completed",
            metadata_json={
                "tool": tool,
                "authorization_id": request.id,
                "tool_call_id": request.tool_call_id,
                "agent_run_id": request.agent_run_id,
                "action": request.action,
                "agent_id": agent_id,
                "result": status,
            },
        )
    )
    chat.updated_at = utc_now()
    db.commit()


def _execute_change(
    db: Session, chat: Chat, request: AgentAuthorizationRequest
) -> AgentChangeResponse:
    target_agent_id = request.target_agent_id
    agent: Agent | None = None
    if request.action == "create":
        agent = create_agent(db, AgentCreate.model_validate(request.payload))
        target_agent_id = agent.id
    elif request.action == "update":
        agent = update_agent(
            db, str(target_agent_id), AgentUpdate.model_validate(request.payload)
        )
    else:
        delete_agent(db, str(target_agent_id))
    request.consumed_at = utc_now()
    db.commit()
    db.refresh(request)
    _record_tool_message(
        db,
        chat,
        request,
        "executed",
        agent,
        deleted_agent_id=target_agent_id if request.action == "delete" else None,
    )
    return AgentChangeResponse(
        status="executed",
        authorization_id=request.id,
        action=request.action,
        agent_id=target_agent_id,
        agent=serialize_agent(db, agent) if agent is not None else None,
    )


def _validate_change(
    db: Session,
    action: str,
    target_agent_id: str | None,
    payload: AgentCreate | AgentUpdate | None,
) -> dict[str, object] | None:
    if action == "create":
        if not isinstance(payload, AgentCreate):
            raise AgentValidationError("Falta la configuración del agente.")
        if payload.agent_type != "specialized":
            raise AgentValidationError("Desde el chat solo se crean subagentes.")
        validate_allowed_tools("specialized", payload.allowed_tools)
        return payload.model_dump(mode="json")
    target = _require_agent(db, target_agent_id)
    if target.agent_type != "specialized":
        raise AgentValidationError("Solo se administran subagentes desde el chat.")
    if action == "update":
        if not isinstance(payload, AgentUpdate):
            raise AgentValidationError("Falta la configuración del agente.")
        return _prepare_update(db, target, payload)
    if action == "delete":
        return None
    raise AgentValidationError("Acción de agente desconocida.")


def request_agent_change(
    db: Session,
    user: User,
    chat_id: str,
    action: str,
    acting_agent_id: str,
    target_agent_id: str | None = None,
    payload: AgentCreate | AgentUpdate | None = None,
    agent_run_id: str | None = None,
) -> AgentChangeResponse:
    chat = get_user_chat(db, chat_id, user.id)
    acting = _require_agent(db, acting_agent_id)
    if acting.agent_type != "main" or not acting.enabled:
        raise AgentPermissionError(
            "Solo un agente principal habilitado puede administrar agentes."
        )

    payload_fields = _validate_change(db, action, target_agent_id, payload)
    digest = _request_hash(action, target_agent_id, payload_fields)
    latest = db.scalar(
        select(AgentAuthorizationRequest)
        .where(
            AgentAuthorizationRequest.chat_id == chat.id,
            AgentAuthorizationRequest.request_hash == digest,
        )
        .order_by(AgentAuthorizationRequest.created_at.desc())
        .limit(1)
    )
    if latest is not None:
        if latest.status == "denied":
            _record_tool_message(db, chat, latest, "denied")
            return AgentChangeResponse(
                status="denied",
                authorization_id=latest.id,
                action=latest.action,
                agent_id=target_agent_id,
                denial_reason=latest.denial_reason,
            )
        if latest.status == "pending":
            return AgentChangeResponse(
                status="pending_approval",
                authorization_id=latest.id,
                action=latest.action,
                agent_id=target_agent_id,
            )
        if latest.consumed_at is None:
            return _execute_change(db, chat, latest)

    request = AgentAuthorizationRequest(
        chat_id=chat.id,
        tool_call_id=f"{TOOL_NAMES_BY_ACTION[action]}-{uuid4()}",
        action=action,
        target_agent_id=target_agent_id,
        agent_run_id=agent_run_id,
        payload=payload_fields,
        request_hash=digest,
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    _record_tool_message(db, chat, request, "pending_approval")
    return AgentChangeResponse(
        status="pending_approval",
        authorization_id=request.id,
        action=request.action,
        agent_id=target_agent_id,
    )


def decide_agent_authorization(
    db: Session,
    user: User,
    authorization_id: str,
    payload: AgentAuthorizationDecisionRequest,
) -> AgentAuthorizationRequest:
    request = db.get(AgentAuthorizationRequest, authorization_id)
    if request is None:
        raise AgentNotFoundError("No se encontró la solicitud de aprobación.")
    chat = db.get(Chat, request.chat_id)
    if chat is None or chat.user_id != user.id:
        raise AgentNotFoundError("No se encontró la solicitud de aprobación.")
    if request.status != "pending":
        raise AgentConflictError("La solicitud de aprobación ya fue resuelta.")

    if payload.approved and payload.agent is not None and request.action in {
        "create",
        "update",
    }:
        try:
            if request.action == "create":
                edited: AgentCreate | AgentUpdate = AgentCreate.model_validate(
                    {**payload.agent, "agent_type": "specialized"}
                )
            else:
                edited = AgentUpdate.model_validate(payload.agent)
        except ValidationError as error:
            raise AgentValidationError(
                "La configuración editada del agente no es válida."
            ) from error
        request.payload = _validate_change(
            db, request.action, request.target_agent_id, edited
        )

    request.status = "approved" if payload.approved else "denied"
    request.denial_reason = (
        None
        if payload.approved
        else payload.reason or "El usuario denegó la operación sobre el agente."
    )
    request.decided_by_user_id = user.id
    request.decided_at = utc_now()
    db.commit()
    db.refresh(request)
    return request
