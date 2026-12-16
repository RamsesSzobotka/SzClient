import json
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db.models import Agent, AgentRun, Chat, Message, utc_now
from providers.base import ProviderToolCall
from services import AgentService, WorkspaceService
from services.ToolCatalog import TOOLS


class AgentRunValidationError(Exception):
    pass


MAX_DELEGATION_ROUNDS = 3
MAX_TOOL_CALL_ROUNDS = 40


def get_agent_for_run(
    db: Session, agent_id: str
) -> tuple[Agent, str, list[str], list[str]]:
    agent = db.get(Agent, agent_id)
    if agent is None or not agent.enabled:
        raise AgentRunValidationError("El agente no existe o está deshabilitado.")
    if agent.agent_type not in {"main", "specialized"}:
        raise AgentRunValidationError("El tipo de agente no es válido.")

    profile = AgentService.serialize_agent(db, agent)
    if not profile.system_prompt:
        raise AgentRunValidationError("El agente no tiene un system prompt disponible.")
    return (
        agent,
        profile.system_prompt,
        AgentService.effective_tools(db, agent),
        AgentService.effective_mcp(db, agent),
    )


def provider_tool_definitions(
    allowed_tools: list[str],
    mcp_definitions: Sequence[dict[str, object]] = (),
) -> list[dict[str, object]]:
    definitions: list[dict[str, object]] = []
    for name in allowed_tools:
        spec = TOOLS.get(name)
        if spec is None:
            continue
        definitions.append(
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.parameters,
                },
            }
        )
    definitions.extend(mcp_definitions)
    return definitions


def create_agent_run(
    db: Session,
    chat: Chat,
    agent: Agent,
    task: str,
    parent_run_id: str | None = None,
) -> AgentRun:
    run = AgentRun(
        agent_id=agent.id,
        agent_name=agent.name,
        chat_id=chat.id,
        parent_run_id=parent_run_id,
        status="running",
        task=task,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def finish_agent_run(
    db: Session,
    run: AgentRun,
    status: str,
    result: str | None = None,
    error: str | None = None,
) -> None:
    run.status = status
    run.result = result
    run.error = error
    run.finished_at = utc_now()
    db.commit()
    db.refresh(run)


def record_tool_message(
    db: Session,
    chat: Chat,
    run: AgentRun,
    tool_call: ProviderToolCall,
    status: str,
    result: object,
    thinking_offset: int | None = None,
) -> None:
    serialized = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    metadata: dict[str, object] = {
        "tool": tool_call.name,
        "tool_call_id": tool_call.id,
        "agent_run_id": run.id,
        "result": status,
        "arguments": tool_call.arguments,
    }
    if thinking_offset is not None:
        metadata["thinking_offset"] = thinking_offset
    db.add(
        Message(
            chat_id=chat.id,
            role="tool",
            content=serialized,
            status="completed",
            metadata_json=metadata,
        )
    )
    chat.updated_at = utc_now()
    db.commit()


def execute_read_or_workspace_tool(
    db: Session,
    chat: Chat,
    run: AgentRun,
    tool_call: ProviderToolCall,
    arguments: dict[str, object],
) -> object:
    name = tool_call.name
    if name == "list_agents":
        return [
            AgentService.serialize_summary(db, agent).model_dump(mode="json")
            for agent in AgentService.list_agents(db)
            if agent.enabled and agent.agent_type == "specialized"
        ]
    if name == "get_agent":
        agent = AgentService.get_agent(db, _string_argument(arguments, "agent_id"))
        return AgentService.serialize_summary(db, agent).model_dump(mode="json")
    if name == "list_executions":
        runs = db.scalars(
            select(AgentRun)
            .where(AgentRun.chat_id == chat.id)
            .order_by(AgentRun.started_at, AgentRun.id)
        )
        return [_run_summary(item) for item in runs]
    if name == "get_execution_result":
        target = db.scalar(
            select(AgentRun).where(
                AgentRun.id == _string_argument(arguments, "run_id"),
                AgentRun.chat_id == chat.id,
            )
        )
        if target is None:
            raise AgentRunValidationError("No se encontró la ejecución solicitada.")
        return _run_summary(target)

    if chat.workspace_id is None:
        raise AgentRunValidationError(
            "Esta herramienta requiere un workspace asociado al chat."
        )
    workspace_id = chat.workspace_id
    path = _string_argument(arguments, "path", default="")
    if name == "list_files":
        return WorkspaceService.list_workspace_files(db, workspace_id, path)
    if name == "read_file":
        return WorkspaceService.read_workspace_file(
            db, workspace_id, _string_argument(arguments, "path")
        )
    if name == "write_file":
        return WorkspaceService.write_workspace_file(
            db,
            workspace_id,
            _string_argument(arguments, "path"),
            _string_argument(arguments, "content"),
            chat_id=chat.id,
        )
    if name == "edit_file":
        return WorkspaceService.edit_workspace_file(
            db,
            workspace_id,
            _string_argument(arguments, "path"),
            _string_argument(arguments, "old_text"),
            _string_argument(arguments, "new_text"),
            chat_id=chat.id,
        )
    if name == "delete_file":
        WorkspaceService.delete_workspace_file(
            db,
            workspace_id,
            _string_argument(arguments, "path"),
            chat_id=chat.id,
        )
        return {"deleted": True}
    if name == "create_directory":
        return WorkspaceService.create_workspace_directory(
            db,
            workspace_id,
            _string_argument(arguments, "path"),
            chat_id=chat.id,
        )
    if name == "search_files":
        limit = arguments.get("limit", 100)
        if not isinstance(limit, int) or isinstance(limit, bool):
            raise AgentRunValidationError("El límite de búsqueda debe ser entero.")
        return WorkspaceService.search_workspace_files(
            db,
            workspace_id,
            _string_argument(arguments, "query"),
            min(max(limit, 1), 500),
            "name",
        )
    if name == "search_in_files":
        limit = arguments.get("limit", 100)
        if not isinstance(limit, int) or isinstance(limit, bool):
            raise AgentRunValidationError("El límite de búsqueda debe ser entero.")
        return WorkspaceService.search_workspace_files(
            db,
            workspace_id,
            _string_argument(arguments, "query"),
            min(max(limit, 1), 500),
            "content",
        )
    raise AgentRunValidationError(f"La herramienta {name} no está implementada.")


def _string_argument(
    arguments: dict[str, object], key: str, default: str | None = None
) -> str:
    value = arguments.get(key, default)
    if not isinstance(value, str):
        raise AgentRunValidationError(f"El argumento {key} debe ser texto.")
    return value


def _run_summary(run: AgentRun) -> dict[str, object]:
    return {
        "id": run.id,
        "agent_id": run.agent_id,
        "agent_name": run.agent_name,
        "chat_id": run.chat_id,
        "parent_run_id": run.parent_run_id,
        "status": run.status,
        "task": run.task,
        "result": run.result,
        "error": run.error,
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "duration_ms": (
            max(0, int((run.finished_at - run.started_at).total_seconds() * 1000))
            if run.finished_at
            else None
        ),
    }
