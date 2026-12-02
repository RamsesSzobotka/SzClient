import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import timedelta

from core.db.models import AgentRun, Chat, Message, User, utc_now
from models.ChatModel import ChatRegenerateRequest, ChatStreamRequest
from providers.base import ProviderError, ProviderMessage
from providers.registry import build_provider_registry
from services.WorkspaceService import get_workspace
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)


class ChatNotFoundError(Exception):
    pass


class ChatConflictError(Exception):
    pass


class ChatValidationError(Exception):
    pass


def get_user_chat(db: Session, chat_id: str, user_id: int) -> Chat:
    chat = db.scalar(
        select(Chat).where(Chat.id == chat_id, Chat.user_id == user_id)
    )
    if chat is None:
        raise ChatNotFoundError("No se encontró el chat.")
    return chat


def create_chat(
    db: Session,
    user_id: int,
    title: str,
    workspace_id: str | None,
) -> Chat:
    if workspace_id is not None:
        get_workspace(db, workspace_id)
    chat = Chat(user_id=user_id, title=title, workspace_id=workspace_id)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


def list_user_chats(db: Session, user_id: int) -> list[Chat]:
    return list(
        db.scalars(
            select(Chat)
            .where(Chat.user_id == user_id)
            .order_by(Chat.updated_at.desc(), Chat.id)
        )
    )


def update_chat(
    db: Session,
    chat_id: str,
    user_id: int,
    fields: dict[str, object],
) -> Chat:
    chat = get_user_chat(db, chat_id, user_id)
    if "title" in fields:
        title = fields["title"]
        if not isinstance(title, str) or not title.strip():
            raise ChatValidationError("El título no puede estar vacío.")
        chat.title = title.strip()
    if "workspace_id" in fields:
        workspace_id = fields["workspace_id"]
        if workspace_id is not None and not isinstance(workspace_id, str):
            raise ChatValidationError("El workspace indicado no es válido.")
        if workspace_id is not None:
            get_workspace(db, workspace_id)
        chat.workspace_id = workspace_id
    chat.updated_at = utc_now()
    db.commit()
    db.refresh(chat)
    return chat


def delete_chat(db: Session, chat_id: str, user_id: int) -> None:
    chat = get_user_chat(db, chat_id, user_id)
    db.delete(chat)
    db.commit()


def list_chat_messages(
    db: Session,
    chat_id: str,
    user_id: int,
) -> list[Message]:
    get_user_chat(db, chat_id, user_id)
    return list(
        db.scalars(
            select(Message)
            .where(Message.chat_id == chat_id)
            .order_by(Message.created_at, Message.id)
        )
    )


def list_chat_agent_runs(
    db: Session, chat_id: str, user_id: int
) -> list[AgentRun]:
    get_user_chat(db, chat_id, user_id)
    return list(
        db.scalars(
            select(AgentRun)
            .where(AgentRun.chat_id == chat_id)
            .order_by(AgentRun.started_at, AgentRun.id)
        )
    )


def get_chat_agent_run(
    db: Session, chat_id: str, run_id: str, user_id: int
) -> AgentRun:
    get_user_chat(db, chat_id, user_id)
    run = db.scalar(
        select(AgentRun).where(
            AgentRun.id == run_id,
            AgentRun.chat_id == chat_id,
        )
    )
    if run is None:
        raise ChatNotFoundError("No se encontró la ejecución del agente.")
    return run


def _sse(event: str, payload: dict[str, object]) -> str:
    # Los eventos 'tool' y 'aprobacion' (issue 9) se emiten desde el loop de herramientas.
    return (
        f"event: {event}\n"
        f"data: {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}\n\n"
    )


def _mark_message(db: Session, message: Message, status: str) -> None:
    message.status = status
    db.commit()
    db.refresh(message)


def _persist_progress(
    db: Session, message: Message, content: str, thinking: str
) -> None:
    message.content = content
    message.thinking = thinking or None
    db.commit()


def interrupt_stale_streaming_messages(db: Session) -> int:
    result = db.execute(
        update(Message)
        .where(Message.status == "streaming")
        .values(status="interrupted")
    )
    db.commit()
    return result.rowcount


async def stream_chat(
    db: Session,
    user: User,
    chat: Chat,
    payload: ChatStreamRequest,
    is_disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[str]:
    user_created_at = utc_now()
    user_message = Message(
        chat_id=chat.id,
        role="user",
        content=payload.content,
        status="completed",
        model=payload.model,
        created_at=user_created_at,
    )
    assistant_message = Message(
        chat_id=chat.id,
        role="assistant",
        content="",
        status="streaming",
        model=payload.model,
        created_at=user_created_at + timedelta(microseconds=1),
    )
    db.add_all([user_message, assistant_message])
    chat.updated_at = utc_now()
    db.commit()
    db.refresh(assistant_message)

    async for event in _stream_assistant(
        db, user, chat, assistant_message, payload, is_disconnected
    ):
        yield event


def regenerate_chat_response(
    db: Session,
    user: User,
    chat: Chat,
    message_id: str,
    payload: ChatRegenerateRequest,
    is_disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[str]:
    history = list(
        db.scalars(
            select(Message)
            .where(Message.chat_id == chat.id)
            .order_by(Message.created_at, Message.id)
        )
    )
    assistant_message = next(
        (message for message in history if message.id == message_id),
        None,
    )
    if assistant_message is None or assistant_message.role != "assistant":
        raise ChatNotFoundError("No se encontró la respuesta del chat.")
    if assistant_message.status == "streaming":
        raise ChatConflictError("La respuesta todavía se está generando.")
    if (
        not history
        or history[-1].id != assistant_message.id
        or len(history) < 2
        or history[-2].role != "user"
    ):
        raise ChatConflictError(
            "Solo se puede regenerar la última respuesta del chat."
        )

    previous_metadata = assistant_message.metadata_json
    usage = previous_metadata.get("usage", {})
    previous_agent_id = previous_metadata.get("agent_id")
    model = payload.model or assistant_message.model
    if model is None:
        raise ChatValidationError("Indica el modelo para regenerar la respuesta.")
    previous_num_ctx = usage.get("num_ctx") if isinstance(usage, dict) else None
    num_ctx = payload.num_ctx
    if num_ctx is None and model == assistant_message.model:
        num_ctx = previous_num_ctx

    assistant_message.status = "streaming"
    assistant_message.content = ""
    assistant_message.thinking = None
    assistant_message.model = model
    assistant_message.metadata_json = {}
    chat.updated_at = utc_now()
    db.commit()
    db.refresh(assistant_message)

    stream_payload = ChatStreamRequest(
        content=history[-2].content,
        model=model,
        num_ctx=num_ctx if isinstance(num_ctx, int) and not isinstance(num_ctx, bool) else None,
        think=payload.think,
        agent_id=(
            payload.agent_id
            if payload.agent_id is not None
            else previous_agent_id
            if isinstance(previous_agent_id, str)
            else None
        ),
    )
    return _stream_assistant(
        db, user, chat, assistant_message, stream_payload, is_disconnected
    )


async def _stream_assistant(
    db: Session,
    user: User,
    chat: Chat,
    assistant_message: Message,
    payload: ChatStreamRequest,
    is_disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[str]:
    if payload.agent_id is not None:
        async for event in _stream_agent_assistant(
            db, user, chat, assistant_message, payload, is_disconnected
        ):
            yield event
        return

    thinking = ""
    content = ""
    interrupted = False
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    try:
        registry = build_provider_registry(db, user.id)
        for skipped in registry.skipped_providers:
            yield _sse(
                "aviso",
                {
                    "tipo": "proveedor_omitido",
                    "mensaje": (
                        f"El proveedor {skipped.name} se omitió: {skipped.reason}."
                    ),
                },
            )
        provider, model = registry.resolve(payload.model)
        history = list(
            db.scalars(
                select(Message)
                .where(Message.chat_id == chat.id, Message.id != assistant_message.id)
                .order_by(Message.created_at, Message.id)
            )
        )
        messages = [
            ProviderMessage(role=message.role, content=message.content)
            for message in history
            if message.role in {"user", "assistant", "system"}
        ]
        async for chunk in provider.generate_stream(
            model,
            messages,
            num_ctx=payload.num_ctx if provider.supports_num_ctx else None,
            think=payload.think if provider.supports_think else None,
        ):
            if await is_disconnected():
                interrupted = True
                break
            if chunk.kind == "thinking":
                thinking += chunk.content
                yield _sse("thinking", {"content": chunk.content})
            elif chunk.kind == "token":
                content += chunk.content
                yield _sse("token", {"content": chunk.content})
            else:
                prompt_tokens = chunk.prompt_tokens
                completion_tokens = chunk.completion_tokens
            await run_in_threadpool(
                _persist_progress, db, assistant_message, content, thinking
            )

        if interrupted:
            assistant_message.content = content
            assistant_message.thinking = thinking or None
            chat.updated_at = utc_now()
            _mark_message(db, assistant_message, "interrupted")
            return

        assistant_message.content = content
        assistant_message.thinking = thinking or None
        tokens = (
            prompt_tokens + completion_tokens
            if prompt_tokens is not None and completion_tokens is not None
            else None
        )
        usage_data = {
            "tokens": tokens,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "num_ctx": payload.num_ctx,
        }
        assistant_message.metadata_json = {"usage": usage_data}
        chat.context_tokens = tokens
        chat.updated_at = utc_now()
        db.commit()
        db.refresh(assistant_message)
        yield _sse(
            "uso",
            {
                "tokens": tokens,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "num_ctx": payload.num_ctx,
                "percentage": (
                    round(tokens / payload.num_ctx * 100, 2)
                    if tokens is not None and payload.num_ctx
                    else None
                ),
            },
        )
        _mark_message(db, assistant_message, "completed")
        yield _sse(
            "fin",
            {"message_id": assistant_message.id, "status": assistant_message.status},
        )
    except asyncio.CancelledError:
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "interrupted")
        raise
    except ProviderError as error:
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse("error", {"message": str(error), "message_id": assistant_message.id})
    except Exception:
        logger.exception(
            "Error inesperado durante el streaming del chat %s", chat.id
        )
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse(
            "error",
            {
                "message": "Ocurrió un error inesperado al generar la respuesta.",
                "message_id": assistant_message.id,
            },
        )


class AgentRunInterrupted(Exception):
    pass


async def _stream_agent_assistant(
    db: Session,
    user: User,
    chat: Chat,
    assistant_message: Message,
    payload: ChatStreamRequest,
    is_disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[str]:
    from services import AgentRunService

    run = None
    content = ""
    thinking = ""
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    try:
        agent, system_prompt, allowed_tools = AgentRunService.get_agent_for_run(
            db, payload.agent_id or ""
        )
        if agent.agent_type != "main":
            raise AgentRunService.AgentRunValidationError(
                "Selecciona un agente principal para iniciar la ejecución."
            )
        registry = build_provider_registry(db, user.id)
        for skipped in registry.skipped_providers:
            yield _sse(
                "aviso",
                {
                    "tipo": "proveedor_omitido",
                    "mensaje": (
                        f"El proveedor {skipped.name} se omitió: {skipped.reason}."
                    ),
                },
            )
        provider, model = registry.resolve(payload.model)
        run = AgentRunService.create_agent_run(
            db, chat, agent, payload.content
        )
        assistant_message.metadata_json = {
            "agent_id": agent.id,
            "agent_name": agent.name,
            "agent_run_id": run.id,
        }
        db.commit()
        yield _sse(
            "agent_run",
            {
                "id": run.id,
                "agent_id": agent.id,
                "agent_name": agent.name,
                "parent_run_id": None,
                "status": run.status,
            },
        )

        history = list(
            db.scalars(
                select(Message)
                .where(Message.chat_id == chat.id, Message.id != assistant_message.id)
                .order_by(Message.created_at, Message.id)
            )
        )
        messages = [
            ProviderMessage(role="system", content=system_prompt),
            *[
                ProviderMessage(role=message.role, content=message.content)
                for message in history
                if message.role in {"user", "assistant", "system"}
            ],
        ]
        tool_definitions = AgentRunService.provider_tool_definitions(allowed_tools)
        delegation_state = {"rounds": 0}
        usage_stats: dict[str, int | None] = {
            "prompt_tokens": None,
            "completion_tokens": None,
        }
        async for event in _run_agent_loop(
            db=db,
            user=user,
            chat=chat,
            provider=provider,
            model=model,
            model_id=payload.model,
            num_ctx=payload.num_ctx,
            think=payload.think,
            agent=agent,
            run=run,
            system_prompt=system_prompt,
            allowed_tools=allowed_tools,
            messages=messages,
            tool_definitions=tool_definitions,
            is_disconnected=is_disconnected,
            delegation_state=delegation_state,
            usage_stats=usage_stats,
            root_message=assistant_message,
            root_content={"content": content, "thinking": thinking},
            emit_text=True,
        ):
            if event.startswith("event: token\n"):
                data = json.loads(event.split("data: ", 1)[1].splitlines()[0])
                content += str(data.get("content", ""))
            elif event.startswith("event: thinking\n"):
                data = json.loads(event.split("data: ", 1)[1].splitlines()[0])
                thinking += str(data.get("content", ""))
            yield event

        prompt_tokens = usage_stats["prompt_tokens"]
        completion_tokens = usage_stats["completion_tokens"]
        content = str((run.result or content))
        assistant_message.content = run.result or content
        assistant_message.thinking = thinking or None
        tokens = (
            prompt_tokens + completion_tokens
            if prompt_tokens is not None and completion_tokens is not None
            else None
        )
        usage_data = {
            "tokens": tokens,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "num_ctx": payload.num_ctx,
        }
        assistant_message.metadata_json = {
            "usage": usage_data,
            "agent_id": agent.id,
            "agent_name": agent.name,
            "agent_run_id": run.id,
        }
        chat.context_tokens = tokens
        chat.updated_at = utc_now()
        db.commit()
        db.refresh(assistant_message)
        yield _sse(
            "uso",
            {
                **usage_data,
                "percentage": (
                    round(tokens / payload.num_ctx * 100, 2)
                    if tokens is not None and payload.num_ctx
                    else None
                ),
            },
        )
        _mark_message(db, assistant_message, "completed")
        yield _sse(
            "fin",
            {"message_id": assistant_message.id, "status": assistant_message.status},
        )
    except AgentRunInterrupted:
        if run is not None:
            content = str(run.result or content)
        if run is not None:
            from services.AgentRunService import finish_agent_run

            finish_agent_run(db, run, "interrupted", content)
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "interrupted")
    except asyncio.CancelledError:
        if run is not None:
            from services.AgentRunService import finish_agent_run

            finish_agent_run(db, run, "interrupted", content)
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "interrupted")
        raise
    except AgentRunService.AgentRunValidationError as error:
        if run is not None:
            AgentRunService.finish_agent_run(db, run, "error", content, str(error))
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse(
            "error", {"message": str(error), "message_id": assistant_message.id}
        )
    except ProviderError as error:
        if run is not None:
            AgentRunService.finish_agent_run(db, run, "error", content, str(error))
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse(
            "error", {"message": str(error), "message_id": assistant_message.id}
        )
    except Exception:
        logger.exception(
            "Error inesperado durante la ejecución del agente en chat %s", chat.id
        )
        if run is not None:
            AgentRunService.finish_agent_run(
                db, run, "error", content, "Ocurrió un error inesperado."
            )
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse(
            "error",
            {
                "message": "Ocurrió un error inesperado al ejecutar el agente.",
                "message_id": assistant_message.id,
            },
        )


async def _run_agent_loop(
    *,
    db: Session,
    user: User,
    chat: Chat,
    provider,
    model: str,
    model_id: str,
    num_ctx: int | None,
    think: bool | None,
    agent,
    run,
    system_prompt: str,
    allowed_tools: list[str],
    messages: list[ProviderMessage],
    tool_definitions: list[dict[str, object]],
    is_disconnected: Callable[[], Awaitable[bool]],
    delegation_state: dict[str, int],
    usage_stats: dict[str, int | None],
    root_message: Message | None,
    root_content: dict[str, str] | None,
    emit_text: bool,
) -> AsyncIterator[str]:
    import json
    from uuid import uuid4

    from providers.base import ProviderToolCall
    from pydantic import ValidationError
    from services import AgentRunService, AgentService, CommandService
    from services.WorkspaceService import (
        WorkspaceFileConflictError,
        WorkspaceFileError,
        WorkspaceNotFoundError,
        WorkspacePathError,
    )

    output: list[str] = []
    thinking: list[str] = []
    for round_index in range(AgentRunService.MAX_TOOL_CALL_ROUNDS):
        partial_calls: dict[int, dict[str, str]] = {}
        round_content = ""
        async for chunk in provider.generate_stream(
            model,
            messages,
            num_ctx=num_ctx if provider.supports_num_ctx else None,
            think=think if provider.supports_think else None,
            tools=tool_definitions or None,
        ):
            if await is_disconnected():
                raise AgentRunInterrupted()
            if chunk.kind == "thinking":
                thinking.append(chunk.content)
                if emit_text:
                    yield _sse("thinking", {"content": chunk.content})
            elif chunk.kind == "token":
                round_content += chunk.content
                output.append(chunk.content)
                if emit_text:
                    yield _sse("token", {"content": chunk.content})
            elif chunk.kind == "usage":
                usage_stats["prompt_tokens"] = chunk.prompt_tokens
                usage_stats["completion_tokens"] = chunk.completion_tokens
            elif chunk.kind == "tool_call":
                index = (
                    chunk.tool_call_index
                    if chunk.tool_call_index is not None
                    else len(partial_calls)
                )
                call = partial_calls.setdefault(
                    index, {"id": "", "name": "", "arguments": ""}
                )
                if chunk.tool_call_id:
                    call["id"] = chunk.tool_call_id
                if chunk.tool_name:
                    call["name"] += chunk.tool_name
                call["arguments"] += chunk.content
            if root_message is not None and root_content is not None:
                root_content["content"] = "".join(output)
                root_content["thinking"] = "".join(thinking)
                root_message.content = root_content["content"]
                root_message.thinking = root_content["thinking"] or None
                await run_in_threadpool(
                    _persist_progress,
                    db,
                    root_message,
                    root_content["content"],
                    root_content["thinking"],
                )
        if not partial_calls:
            break
        calls = [
            ProviderToolCall(
                id=call["id"] or str(uuid4()),
                name=call["name"],
                arguments=call["arguments"],
            )
            for _, call in sorted(partial_calls.items())
        ]
        messages.append(
            ProviderMessage(
                role="assistant",
                content=round_content,
                tool_calls=calls,
            )
        )
        for tool_call in calls:
            if await is_disconnected():
                raise AgentRunInterrupted()
            if tool_call.name not in allowed_tools:
                result: object = {
                    "status": "error",
                    "message": "El agente no tiene permiso para usar esta herramienta.",
                }
                status = "denied"
            else:
                try:
                    arguments = json.loads(tool_call.arguments or "{}")
                    if not isinstance(arguments, dict):
                        raise AgentRunService.AgentRunValidationError(
                            "Los argumentos de la herramienta deben ser un objeto."
                        )
                    outcome: dict[str, object] = {}
                    async for event in _execute_agent_tool(
                        db=db,
                        user=user,
                        chat=chat,
                        agent=agent,
                        run=run,
                        tool_call=tool_call,
                        arguments=arguments,
                        provider=provider,
                        model=model,
                        model_id=model_id,
                        num_ctx=num_ctx,
                        think=think,
                        is_disconnected=is_disconnected,
                        delegation_state=delegation_state,
                        outcome=outcome,
                    ):
                        yield event
                    result = outcome.get("result")
                    status = str(outcome.get("status", "error"))
                except json.JSONDecodeError:
                    result = {
                        "status": "error",
                        "message": "Argumentos JSON inválidos.",
                    }
                    status = "error"
                except (
                    AgentRunService.AgentRunValidationError,
                    AgentService.AgentNotFoundError,
                    AgentService.AgentConflictError,
                    AgentService.AgentValidationError,
                    AgentService.AgentPermissionError,
                    CommandService.CommandNotFoundError,
                    CommandService.CommandConflictError,
                    CommandService.CommandValidationError,
                    CommandService.CommandExecutionError,
                    WorkspaceFileError,
                    WorkspaceFileConflictError,
                    WorkspaceNotFoundError,
                    WorkspacePathError,
                    ValidationError,
                ) as error:
                    result = {"status": "error", "message": str(error)}
                    status = "error"
            if tool_call.name not in {
                "run_command",
                "propose_agent",
                "create_agent",
                "update_agent",
                "delete_agent",
            }:
                AgentRunService.record_tool_message(
                    db, chat, run, tool_call, status, result
                )
            messages.append(
                ProviderMessage(
                    role="tool",
                    content=json.dumps(
                        result, ensure_ascii=False, separators=(",", ":")
                    ),
                    name=tool_call.name or "unknown",
                    tool_call_id=tool_call.id,
                )
            )
            yield _sse(
                "tool",
                {
                    "run_id": run.id,
                    "tool_call_id": tool_call.id,
                    "name": tool_call.name,
                    "status": status,
                    "result": result,
                },
            )
        if round_index == AgentRunService.MAX_TOOL_CALL_ROUNDS - 1:
            raise AgentRunService.AgentRunValidationError(
                "La ejecución alcanzó el límite de llamadas a herramientas."
            )

    from services.AgentRunService import finish_agent_run

    result_text = "".join(output)
    finish_agent_run(db, run, "completed", result_text)
async def _execute_agent_tool(
    *,
    db: Session,
    user: User,
    chat: Chat,
    agent,
    run,
    tool_call,
    arguments: dict[str, object],
    provider,
    model: str,
    model_id: str,
    num_ctx: int | None,
    think: bool | None,
    is_disconnected: Callable[[], Awaitable[bool]],
    delegation_state: dict[str, int],
    outcome: dict[str, object],
) -> AsyncIterator[str]:
    from core.db.models import AgentAuthorizationRequest, AuthorizationRequest
    from models.AgentModel import AgentCreate, AgentProposalRequest, AgentUpdate
    from models.CommandModel import CommandRunRequest
    from providers.base import ProviderMessage
    from services import AgentRunService, AgentService, CommandService
    from services.AgentProposalService import propose_agent

    name = tool_call.name
    if name == "delegate_task":
        delegation_state["rounds"] += 1
        if delegation_state["rounds"] > AgentRunService.MAX_DELEGATION_ROUNDS:
            outcome["result"] = {
                "status": "error",
                "message": "Se alcanzó el límite de delegaciones de esta ejecución.",
            }
            outcome["status"] = "error"
            return
        agent_id = arguments.get("agent_id")
        task = arguments.get("task")
        context = arguments.get("context", "")
        if (
            not isinstance(agent_id, str)
            or not isinstance(task, str)
            or not task.strip()
        ):
            raise AgentRunService.AgentRunValidationError(
                "La delegación requiere agent_id y una tarea no vacía."
            )
        if context and not isinstance(context, str):
            raise AgentRunService.AgentRunValidationError(
                "El contexto de la delegación debe ser texto."
            )
        child, child_prompt, child_tools = AgentRunService.get_agent_for_run(
            db, agent_id
        )
        if child.agent_type != "specialized":
            raise AgentRunService.AgentRunValidationError(
                "Solo se pueden delegar tareas a agentes especializados."
            )
        child_run = AgentRunService.create_agent_run(
            db, chat, child, task, parent_run_id=run.id
        )
        yield_event = _sse(
            "agent_run",
            {
                "id": child_run.id,
                "agent_id": child.id,
                "agent_name": child.name,
                "parent_run_id": run.id,
                "status": child_run.status,
            },
        )
        yield yield_event
        child_messages = [
            ProviderMessage(role="system", content=child_prompt),
            ProviderMessage(
                role="user",
                content=task.strip() + (f"\n\nContext:\n{context}" if context else ""),
            ),
        ]
        try:
            async for event in _run_agent_loop(
                db=db,
                user=user,
                chat=chat,
                provider=provider,
                model=model,
                model_id=model_id,
                num_ctx=num_ctx,
                think=think,
                agent=child,
                run=child_run,
                system_prompt=child_prompt,
                allowed_tools=child_tools,
                messages=child_messages,
                tool_definitions=AgentRunService.provider_tool_definitions(child_tools),
                is_disconnected=is_disconnected,
                delegation_state=delegation_state,
                usage_stats={"prompt_tokens": None, "completion_tokens": None},
                root_message=None,
                root_content=None,
                emit_text=False,
            ):
                yield event
        except AgentRunInterrupted:
            AgentRunService.finish_agent_run(
                db, child_run, "interrupted", child_run.result
            )
            raise
        except Exception as error:
            AgentRunService.finish_agent_run(
                db, child_run, "error", child_run.result, str(error)
            )
            raise
        outcome["result"] = {
            "status": child_run.status,
            "result": child_run.result,
            "error": child_run.error,
        }
        outcome["status"] = child_run.status
        return
    if name == "run_command":
        command = arguments.get("command")
        cwd = arguments.get("cwd", ".")
        if not isinstance(command, str) or not isinstance(cwd, str):
            raise AgentRunService.AgentRunValidationError(
                "El comando y su directorio deben ser texto."
            )
        payload = CommandRunRequest(command=command, cwd=cwd)
        response = CommandService.run_command(db, user, chat.id, payload, run.id)
        while response.status == "pending_approval":
            yield _sse(
                "aprobacion",
                {
                    "kind": "command",
                    "authorization_id": response.authorization_id,
                    "run_id": run.id,
                    "command": response.command,
                    "cwd": response.cwd,
                },
            )
            while True:
                if await is_disconnected():
                    raise AgentRunInterrupted()
                request = db.get(AuthorizationRequest, response.authorization_id)
                if request is None:
                    raise AgentRunService.AgentRunValidationError(
                        "La solicitud de autorización dejó de estar disponible."
                    )
                db.refresh(request)
                if request.status != "pending":
                    break
                await asyncio.sleep(0.25)
            response = CommandService.run_command(db, user, chat.id, payload, run.id)
        outcome["result"] = response.model_dump(mode="json")
        outcome["status"] = response.status
        return
    if name == "propose_agent":
        description = arguments.get("description")
        if not isinstance(description, str):
            raise AgentRunService.AgentRunValidationError(
                "La descripción del agente debe ser texto."
            )
        proposal = await propose_agent(
            db, user, AgentProposalRequest(description=description, model=model_id)
        )
        outcome["result"] = proposal.model_dump(mode="json")
        outcome["status"] = "completed"
        return
    if name in {"create_agent", "update_agent", "delete_agent"}:
        target_agent_id = arguments.get("agent_id")
        action = {
            "create_agent": "create",
            "update_agent": "update",
            "delete_agent": "delete",
        }[name]
        payload = None
        if action == "create":
            payload = AgentCreate.model_validate(
                {
                    **arguments,
                    "agent_type": "specialized",
                    "enabled": True,
                    "allowed_mcp": arguments.get("allowed_mcp", []),
                }
            )
            target_agent_id = None
        elif action == "update":
            if not isinstance(target_agent_id, str):
                raise AgentRunService.AgentRunValidationError(
                    "La actualización requiere agent_id."
                )
            fields = {
                key: value
                for key, value in arguments.items()
                if key != "agent_id"
            }
            payload = AgentUpdate.model_validate(fields)
        elif not isinstance(target_agent_id, str):
            raise AgentRunService.AgentRunValidationError(
                "La eliminación requiere agent_id."
            )
        response = AgentService.request_agent_change(
            db,
            user,
            chat.id,
            action,
            agent.id,
            target_agent_id=(
                target_agent_id if isinstance(target_agent_id, str) else None
            ),
            payload=payload,
            agent_run_id=run.id,
        )
        while response.status == "pending_approval":
            yield _sse(
                "aprobacion",
                {
                    "kind": "agent",
                    "authorization_id": response.authorization_id,
                    "run_id": run.id,
                    "action": action,
                    "agent_id": response.agent_id,
                },
            )
            while True:
                if await is_disconnected():
                    raise AgentRunInterrupted()
                request = db.get(
                    AgentAuthorizationRequest, response.authorization_id
                )
                if request is None:
                    raise AgentRunService.AgentRunValidationError(
                        "La solicitud de autorización dejó de estar disponible."
                    )
                db.refresh(request)
                if request.status != "pending":
                    break
                await asyncio.sleep(0.25)
            response = AgentService.request_agent_change(
                db,
                user,
                chat.id,
                action,
                agent.id,
                target_agent_id=(
                    target_agent_id if isinstance(target_agent_id, str) else None
                ),
                payload=payload,
                agent_run_id=run.id,
            )
        outcome["result"] = response.model_dump(mode="json")
        outcome["status"] = response.status
        return
    outcome["result"] = AgentRunService.execute_read_or_workspace_tool(
        db, chat, run, tool_call, arguments
    )
    outcome["status"] = "completed"
