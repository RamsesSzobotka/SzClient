import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from dataclasses import replace
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from core.config.settings import get_settings
from core.db.models import AgentRun, Attachment, Chat, Message, User, utc_now
from models.ChatModel import ChatRegenerateRequest, ChatStreamRequest
from providers.base import ProviderError, ProviderMessage
from providers.registry import build_provider_registry
from services import AttachmentService, CommandProcessService
from services.ToolCatalog import TOOLS
from services.WorkspaceService import get_workspace

logger = logging.getLogger(__name__)

# Herramientas que ya tienen un flujo de aprobación implementado en este módulo.
APPROVAL_HANDLERS = frozenset(
    {
        "run_command",
        "delete_file",
        "create_agent",
        "update_agent",
        "delete_agent",
    }
)


class ChatNotFoundError(Exception):
    pass


class ChatConflictError(Exception):
    pass


class ChatValidationError(Exception):
    pass


def get_user_chat(db: Session, chat_id: str, user_id: int) -> Chat:
    chat = db.scalar(
        select(Chat).where(
            Chat.id == chat_id,
            Chat.user_id == user_id,
            Chat.deleted_at.is_(None),
        )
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
            .where(Chat.user_id == user_id, Chat.deleted_at.is_(None))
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
    # Borrado lógico: el historial deja de ser accesible pero no se elimina.
    chat = get_user_chat(db, chat_id, user_id)
    chat.deleted_at = utc_now()
    db.commit()
    CommandProcessService.stop_chat(chat_id)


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


def _persist_run_thinking(db: Session, run: AgentRun, thinking: str) -> None:
    run.thinking = thinking or None
    db.commit()


HISTORY_TRUNCATED_MARKER = "\n[recortado]"
DEFAULT_HISTORY_MAX_CHARS = 48000


def _provider_message_size(message: ProviderMessage) -> int:
    return (
        len(message.role)
        + len(message.content)
        + len(message.name or "")
        + len(message.tool_call_id or "")
        + sum(
            len(call.id) + len(call.name) + len(call.arguments) + 4
            for call in message.tool_calls
        )
        + 4
    )


def _truncate_provider_message(
    message: ProviderMessage, max_size: int
) -> ProviderMessage:
    content_budget = max(0, max_size - _provider_message_size(message) + len(message.content))
    if len(message.content) <= content_budget:
        return message
    if content_budget <= len(HISTORY_TRUNCATED_MARKER):
        content = message.content[:content_budget]
    else:
        content = (
            message.content[: content_budget - len(HISTORY_TRUNCATED_MARKER)]
            + HISTORY_TRUNCATED_MARKER
        )
    return replace(message, content=content)


def _history_messages(
    db: Session, history: Sequence[Message]
) -> list[ProviderMessage]:
    """Convierte mensajes persistidos en mensajes de proveedor conservando los de herramienta."""
    attachment_ids = [
        attachment_id
        for message in history
        if message.role == "user"
        for attachment_id in _attachment_ids(message)
    ]
    attachments = (
        {
            attachment.id: attachment
            for attachment in db.scalars(
                select(Attachment).where(Attachment.id.in_(attachment_ids))
            )
        }
        if attachment_ids
        else {}
    )
    messages: list[ProviderMessage] = []
    for message in history:
        metadata = message.metadata_json or {}
        is_tool = message.role == "tool"
        name = metadata.get("tool") if is_tool else None
        tool_call_id = metadata.get("tool_call_id") if is_tool else None
        content = message.content
        images: tuple[str, ...] = ()
        if message.role == "user" and attachments:
            found = [
                attachments[attachment_id]
                for attachment_id in _attachment_ids(message)
                if attachment_id in attachments
            ]
            attached_images, attached_text = AttachmentService.attachment_blocks(found)
            if attached_text:
                content = f"{content}\n\n{attached_text}".strip()
            images = tuple(attached_images)
        messages.append(
            ProviderMessage(
                role=message.role,
                content=content,
                name=name if isinstance(name, str) else None,
                tool_call_id=tool_call_id if isinstance(tool_call_id, str) else None,
                images=images,
            )
        )
    return messages


def _attachment_ids(message: Message) -> list[str]:
    metadata = (message.metadata_json or {}).get("attachments")
    if not isinstance(metadata, list):
        return []
    return [
        item["id"]
        for item in metadata
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]


def _resolve_attachments(
    db: Session, user_id: int, payload: ChatStreamRequest
) -> list[Attachment]:
    try:
        return AttachmentService.resolve_pending(db, user_id, payload.attachment_ids)
    except AttachmentService.AttachmentValidationError as error:
        raise ChatValidationError(str(error)) from error


def _latest_user_has_attachments(history: Sequence[Message]) -> bool:
    for message in reversed(history):
        if message.role == "user":
            return bool(_attachment_ids(message))
    return False


def _failure_text(error: Exception, had_attachments: bool) -> str:
    """Explicación visible en la burbuja cuando el proveedor falla sin texto."""
    message = str(error).strip() or "error inesperado."
    text = f"No se pudo completar la respuesta: {message}"
    if had_attachments:
        text += (
            "\n\nSi adjuntaste imágenes o documentos, el modelo o proveedor "
            "seleccionado puede no aceptarlos; prueba con otro modelo o quita "
            "los adjuntos."
        )
    return text


def validate_stream_request(
    db: Session, user_id: int, payload: ChatStreamRequest
) -> None:
    """Valida antes de abrir el stream: el error todavía puede ser un 4xx normal."""
    if not payload.content.strip() and not payload.attachment_ids:
        raise ChatValidationError("Escribe un mensaje o adjunta un archivo.")
    _resolve_attachments(db, user_id, payload)


def _bounded_history(
    messages: Sequence[ProviderMessage], max_chars: int | None = None
) -> list[ProviderMessage]:
    """Recorta el historial al presupuesto descartando primero lo más antiguo.

    El presupuesto es en caracteres (estimación chars/4 por token, sin tokenizador).
    Los mensajes de sistema y el último turno del usuario nunca se descartan.
    Las llamadas y respuestas de herramientas se conservan como una unidad para no
    enviar secuencias incompletas que los proveedores rechacen.
    """
    budget = (
        max_chars
        if max_chars is not None
        else getattr(get_settings(), "history_max_chars", DEFAULT_HISTORY_MAX_CHARS)
    )
    budget = max(budget, 1)

    system_messages = [message for message in messages if message.role == "system"]
    first_system = next(
        (index for index, message in enumerate(messages) if message.role == "system"),
        None,
    )
    system = (
        ProviderMessage(
            role="system",
            content="\n\n".join(message.content for message in system_messages),
        )
        if system_messages
        else None
    )
    normalized: list[ProviderMessage] = []
    system_index: int | None = None
    for index, message in enumerate(messages):
        if message.role == "system":
            if index == first_system and system is not None:
                system_index = len(normalized)
                normalized.append(system)
            continue
        normalized.append(message)

    latest_user = max(
        (index for index, message in enumerate(normalized) if message.role == "user"),
        default=None,
    )
    required = {
        index
        for index in (system_index, latest_user)
        if index is not None
    }

    required_messages = [normalized[index] for index in sorted(required)]
    required_fixed_size = sum(
        _provider_message_size(message) - len(message.content)
        for message in required_messages
    )
    available_content = max(0, budget - required_fixed_size)
    content_limits = [0] * len(required_messages)
    if len(required_messages) == 1:
        content_limits[0] = min(
            len(required_messages[0].content), available_content
        )
    elif required_messages:
        for index, message in enumerate(required_messages):
            content_limits[index] = min(
                len(message.content), available_content // len(required_messages)
            )
        remaining = available_content - sum(content_limits)
        for index in reversed(range(len(required_messages))):
            extra = min(
                remaining,
                len(required_messages[index].content) - content_limits[index],
            )
            content_limits[index] += extra
            remaining -= extra

    selected_messages: dict[int, ProviderMessage] = {}
    used = 0
    for index, content_limit in zip(sorted(required), content_limits, strict=True):
        message = normalized[index]
        fixed_size = _provider_message_size(message) - len(message.content)
        bounded = _truncate_provider_message(message, fixed_size + content_limit)
        selected_messages[index] = bounded
        used += _provider_message_size(bounded)

    units: list[tuple[list[int], list[ProviderMessage]]] = []
    index = 0
    while index < len(normalized):
        if index in required:
            index += 1
            continue
        message = normalized[index]
        if message.role == "assistant" and message.tool_calls:
            tool_end = index + 1
            while tool_end < len(normalized) and normalized[tool_end].role == "tool":
                tool_end += 1
            tool_messages = normalized[index + 1 : tool_end]
            expected_ids = {call.id for call in message.tool_calls}
            actual_ids = [item.tool_call_id for item in tool_messages]
            if (
                expected_ids
                and len(actual_ids) == len(expected_ids)
                and set(actual_ids) == expected_ids
            ):
                unit_indices = list(range(index, tool_end))
                units.append((unit_indices, normalized[index:tool_end]))
                index = tool_end
                continue
            if message.content:
                units.append(([index], [replace(message, tool_calls=())]))
            index += 1
            continue
        if message.role == "tool":
            message = ProviderMessage(
                role="system",
                content=(
                    "Resultado de la herramienta "
                    f"{message.name or 'desconocida'}: {message.content}"
                ),
            )
        units.append(([index], [message]))
        index += 1

    for unit_indices, unit_messages in reversed(units):
        size = sum(_provider_message_size(message) for message in unit_messages)
        if used + size > budget:
            continue
        selected_messages.update(zip(unit_indices, unit_messages, strict=True))
        used += size

    return [selected_messages[index] for index in sorted(selected_messages)]


def _effective_agent_tools(chat: Chat, allowed_tools: list[str]) -> list[str]:
    """La búsqueda semántica solo existe si el chat tiene un workspace indexable."""
    if chat.workspace_id is not None:
        return allowed_tools
    return [name for name in allowed_tools if name != "search_documents"]


def _permitted_tool_names(
    allowed_tools: list[str], mcp_definitions: Sequence[dict[str, object]]
) -> list[str]:
    names = list(allowed_tools)
    for definition in mcp_definitions:
        function = definition.get("function")
        if isinstance(function, dict) and isinstance(function.get("name"), str):
            names.append(function["name"])
    return names


async def _mcp_tool_definitions(
    allowed_mcp: list[str],
) -> list[dict[str, object]]:
    from services.McpClientService import mcp_manager

    try:
        return await mcp_manager.tool_definitions(allowed_mcp)
    except Exception:
        logger.exception("Could not load MCP tool definitions")
        return []


def interrupt_stale_streaming_messages(db: Session) -> int:
    result = db.execute(
        update(Message)
        .where(Message.status == "streaming")
        .values(status="interrupted")
    )
    db.commit()
    return getattr(result, "rowcount", 0)


TITLE_PROMPT = (
    "Escribe un título de 2 a 6 palabras para el chat que empieza con el mensaje "
    "del usuario. Devuelve solo el título, en el idioma del mensaje, sin comillas "
    "ni punto final. No respondas al mensaje ni lo expliques.\n\n"
    'Mensaje: "Explícame sobre GraphQL" -> Título: Explicación de GraphQL\n'
    'Mensaje: "hola" -> Título: Saludo inicial\n'
    'Mensaje: "tienes acceso a engram?" -> Título: Acceso a Engram\n\n'
)
TITLE_MAX_CHARS = 60
_TITLE_LABELS = ("título:", "titulo:", "title:")


def _clean_title(raw: str) -> str | None:
    line = next((line.strip() for line in raw.splitlines() if line.strip()), "")
    title = line.strip("\"'`*# ")
    for label in _TITLE_LABELS:
        if title.lower().startswith(label):
            title = title[len(label) :].strip("\"'`* ")
            break
    if len(title) > TITLE_MAX_CHARS:
        # Corta en palabra completa para no dejar títulos a medias.
        title = title[:TITLE_MAX_CHARS].rsplit(" ", 1)[0] or title[:TITLE_MAX_CHARS]
    return title.strip("\"'`*# .,:;-") or None


async def _generate_title(
    db: Session, user_id: int, content: str, model_id: str
) -> str | None:
    """Título corto del primer mensaje; cualquier fallo deja el título actual."""
    try:
        registry = build_provider_registry(db, user_id)
        provider, model = registry.resolve(model_id)
        text = ""
        async for chunk in provider.generate_stream(
            model,
            [
                # Una sola instrucción de usuario: con system+user algunos modelos
                # contestan al mensaje en lugar de titularlo.
                ProviderMessage(
                    role="user",
                    content=f'{TITLE_PROMPT}Mensaje: "{content[:2000]}"\nTítulo:',
                ),
            ],
        ):
            if chunk.kind == "token":
                text += chunk.content
        return _clean_title(text)
    except ProviderError:
        return None
    except Exception:
        logger.exception("No se pudo generar el título del chat %s", model_id)
        return None


async def stream_chat(
    db: Session,
    user: User,
    chat: Chat,
    payload: ChatStreamRequest,
    is_disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[str]:
    is_first_message = (
        db.scalar(
            select(Message.id)
            .where(Message.chat_id == chat.id, Message.role == "user")
            .limit(1)
        )
        is None
    )
    content = payload.content.strip()
    if not content and not payload.attachment_ids:
        raise ChatValidationError("Escribe un mensaje o adjunta un archivo.")
    attachments = _resolve_attachments(db, user.id, payload)
    user_created_at = utc_now()
    user_message = Message(
        chat_id=chat.id,
        role="user",
        content=content,
        status="completed",
        model=payload.model,
        metadata_json=(
            {"attachments": AttachmentService.message_metadata(attachments)}
            if attachments
            else {}
        ),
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
    for attachment in attachments:
        attachment.chat_id = chat.id
    db.add_all([user_message, assistant_message])
    chat.updated_at = utc_now()
    db.commit()
    db.refresh(assistant_message)

    async for event in _stream_assistant(
        db, user, chat, assistant_message, payload, is_disconnected
    ):
        yield event

    if is_first_message and assistant_message.status == "completed":
        title_source = content or ", ".join(
            attachment.filename for attachment in attachments
        )
        title = await _generate_title(db, user.id, title_source, payload.model)
        if title is not None:
            chat.title = title
            db.commit()
            yield _sse("titulo", {"title": title})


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
    conversation = [message for message in history if message.role != "tool"]
    if (
        not conversation
        or conversation[-1].id != assistant_message.id
        or len(conversation) < 2
        or conversation[-2].role != "user"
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
        content=conversation[-2].content,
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
    assistant_index = next(
        index for index, message in enumerate(history) if message.id == assistant_message.id
    )
    return _stream_assistant(
        db,
        user,
        chat,
        assistant_message,
        stream_payload,
        is_disconnected,
        history_override=history[:assistant_index],
    )


async def _stream_assistant(
    db: Session,
    user: User,
    chat: Chat,
    assistant_message: Message,
    payload: ChatStreamRequest,
    is_disconnected: Callable[[], Awaitable[bool]],
    history_override: Sequence[Message] | None = None,
) -> AsyncIterator[str]:
    if payload.agent_id is not None:
        async for event in _stream_agent_assistant(
            db,
            user,
            chat,
            assistant_message,
            payload,
            is_disconnected,
            history_override=history_override,
        ):
            yield event
        return

    thinking = ""
    content = ""
    interrupted = False
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    last_persist = 0.0
    last_length = 0
    history: Sequence[Message] = ()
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
        history = (
            list(history_override)
            if history_override is not None
            else list(
                db.scalars(
                    select(Message)
                    .where(
                        Message.chat_id == chat.id,
                        Message.id != assistant_message.id,
                    )
                    .order_by(Message.created_at, Message.id)
                )
            )
        )
        messages = _bounded_history(_history_messages(db, history))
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
            now = time.monotonic()
            length = len(content) + len(thinking)
            if now - last_persist >= 0.5 or length - last_length >= 200:
                await run_in_threadpool(
                    _persist_progress, db, assistant_message, content, thinking
                )
                last_persist = now
                last_length = length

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
        assistant_message.content = content or _failure_text(
            error, _latest_user_has_attachments(history)
        )
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse("error", {"message": str(error), "message_id": assistant_message.id})
    except Exception:
        logger.exception(
            "Error inesperado durante el streaming del chat %s", chat.id
        )
        assistant_message.content = content or (
            "No se pudo completar la respuesta por un error inesperado."
        )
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


class ApprovalExpiredError(Exception):
    pass


SEARCH_DOCUMENTS_MAX_LIMIT = 20
SEARCH_DOCUMENTS_SNIPPET_CHARS = 400


async def _search_documents(
    db: Session,
    user: User,
    chat: Chat,
    model_id: str,
    arguments: dict[str, object],
) -> dict[str, object]:
    """Consulta el índice semántico del workspace y devuelve resultados compactos."""
    from services import WorkspaceIndexService
    from services.WorkspaceService import (
        WorkspaceFileError,
        WorkspaceNotFoundError,
    )

    if chat.workspace_id is None:
        return {
            "status": "error",
            "message": "Este chat no tiene un workspace para buscar documentos.",
        }
    query = arguments.get("query")
    if not isinstance(query, str) or not query.strip():
        return {"status": "error", "message": "La consulta no puede estar vacía."}
    limit = arguments.get("limit", 5)
    if not isinstance(limit, int) or isinstance(limit, bool):
        return {"status": "error", "message": "El límite debe ser un entero."}
    limit = min(max(limit, 1), SEARCH_DOCUMENTS_MAX_LIMIT)
    try:
        if not WorkspaceIndexService.workspace_has_index(chat.workspace_id, model_id):
            return {
                "status": "error",
                "message": (
                    "El workspace no tiene documentos indexados para este modelo. "
                    "Indexa el workspace antes de buscar."
                ),
            }
        results = await WorkspaceIndexService.search_workspace(
            db,
            chat.workspace_id,
            user.id,
            query.strip(),
            model_id,
            limit,
            include_shared=False,
        )
    except ProviderError as error:
        return {
            "status": "error",
            "message": f"No se pudo generar la búsqueda semántica: {error}",
        }
    except (WorkspaceFileError, WorkspaceNotFoundError) as error:
        return {"status": "error", "message": str(error)}

    documents = [
        {
            "path": str(result["path"]),
            "snippet": str(result["content"])[:SEARCH_DOCUMENTS_SNIPPET_CHARS],
            "score": round(1 - float(str(result["distance"])), 3),
        }
        for result in results
    ]
    if not documents:
        return {
            "query": query.strip(),
            "results": [],
            "message": "No se encontraron fragmentos relevantes en el índice.",
        }
    return {"query": query.strip(), "results": documents}


def _refresh_authorization(
    db: Session, model: type, authorization_id: str
) -> object | None:
    request = db.get(model, authorization_id)
    if request is not None:
        db.refresh(request)
    return request


async def _wait_for_authorization(
    db: Session,
    model: type,
    authorization_id: str,
    is_disconnected: Callable[[], Awaitable[bool]],
) -> object:
    from services import AgentRunService

    deadline = time.monotonic() + get_settings().approval_timeout_seconds
    while True:
        if await is_disconnected():
            raise AgentRunInterrupted()
        request = await run_in_threadpool(
            _refresh_authorization, db, model, authorization_id
        )
        if request is None:
            raise AgentRunService.AgentRunValidationError(
                "La solicitud de autorización dejó de estar disponible."
            )
        if getattr(request, "status", "") != "pending":
            return request
        if time.monotonic() >= deadline:
            raise ApprovalExpiredError(
                "La solicitud de aprobación expiró. Vuelve a intentarlo."
            )
        await asyncio.sleep(0.25)


async def _stream_agent_assistant(
    db: Session,
    user: User,
    chat: Chat,
    assistant_message: Message,
    payload: ChatStreamRequest,
    is_disconnected: Callable[[], Awaitable[bool]],
    history_override: Sequence[Message] | None = None,
) -> AsyncIterator[str]:
    from services import AgentRunService

    run = None
    content = ""
    thinking = ""
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    history: Sequence[Message] = ()
    try:
        agent, system_prompt, allowed_tools, allowed_mcp = (
            AgentRunService.get_agent_for_run(db, payload.agent_id or "")
        )
        allowed_tools = _effective_agent_tools(chat, allowed_tools)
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

        history = (
            list(history_override)
            if history_override is not None
            else list(
                db.scalars(
                    select(Message)
                    .where(
                        Message.chat_id == chat.id,
                        Message.id != assistant_message.id,
                    )
                    .order_by(Message.created_at, Message.id)
                )
            )
        )
        messages = _bounded_history(
            [
                ProviderMessage(role="system", content=system_prompt),
                *_history_messages(db, history),
            ]
        )
        mcp_definitions = await _mcp_tool_definitions(allowed_mcp)
        tool_definitions = AgentRunService.provider_tool_definitions(
            allowed_tools, mcp_definitions
        )
        permitted_tools = _permitted_tool_names(allowed_tools, mcp_definitions)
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
            allowed_tools=permitted_tools,
            allowed_mcp=allowed_mcp,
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
        content = str(run.result or content)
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
        assistant_message.content = content or _failure_text(
            error, _latest_user_has_attachments(history)
        )
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse(
            "error", {"message": str(error), "message_id": assistant_message.id}
        )
    except ApprovalExpiredError as error:
        if run is not None:
            AgentRunService.finish_agent_run(db, run, "error", content, str(error))
        assistant_message.content = content or _failure_text(
            error, _latest_user_has_attachments(history)
        )
        assistant_message.thinking = thinking or None
        chat.updated_at = utc_now()
        _mark_message(db, assistant_message, "error")
        yield _sse(
            "error", {"message": str(error), "message_id": assistant_message.id}
        )
    except ProviderError as error:
        if run is not None:
            AgentRunService.finish_agent_run(db, run, "error", content, str(error))
        assistant_message.content = content or _failure_text(
            error, _latest_user_has_attachments(history)
        )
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
        assistant_message.content = content or (
            "No se pudo completar la respuesta por un error inesperado."
        )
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
    allowed_mcp: list[str] | None = None,
    is_disconnected: Callable[[], Awaitable[bool]],
    delegation_state: dict[str, int],
    usage_stats: dict[str, int | None],
    root_message: Message | None,
    root_content: dict[str, str] | None,
    emit_text: bool,
) -> AsyncIterator[str]:
    import json
    from uuid import uuid4

    from pydantic import ValidationError

    from providers.base import ProviderToolCall
    from services import AgentRunService, AgentService, CommandService
    from services.WorkspaceService import (
        WorkspaceFileConflictError,
        WorkspaceFileError,
        WorkspaceNotFoundError,
        WorkspacePathError,
    )

    output: list[str] = []
    thinking: list[str] = []
    last_persist = 0.0
    last_length = 0
    mcp_tools: set[str] = set()
    for definition in tool_definitions:
        function = definition.get("function")
        if isinstance(function, dict):
            tool_name = function.get("name")
            if isinstance(tool_name, str) and tool_name not in TOOLS:
                mcp_tools.add(tool_name)
    for round_index in range(AgentRunService.MAX_TOOL_CALL_ROUNDS):
        partial_calls: dict[int, dict[str, str]] = {}
        round_content = ""
        messages = _bounded_history(messages)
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
                if chunk.prompt_tokens is not None:
                    usage_stats["prompt_tokens"] = (
                        usage_stats["prompt_tokens"] or 0
                    ) + chunk.prompt_tokens
                if chunk.completion_tokens is not None:
                    usage_stats["completion_tokens"] = (
                        usage_stats["completion_tokens"] or 0
                    ) + chunk.completion_tokens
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
                now = time.monotonic()
                length = len(root_content["content"]) + len(root_content["thinking"])
                if now - last_persist >= 0.5 or length - last_length >= 200:
                    await run_in_threadpool(
                        _persist_progress,
                        db,
                        root_message,
                        root_content["content"],
                        root_content["thinking"],
                    )
                    last_persist = now
                    last_length = length
            elif root_message is None:
                run_thinking = "".join(thinking)
                run.thinking = run_thinking or None
                now = time.monotonic()
                length = len(run_thinking)
                if now - last_persist >= 0.5 or length - last_length >= 200:
                    await run_in_threadpool(
                        _persist_run_thinking, db, run, run_thinking
                    )
                    last_persist = now
                    last_length = length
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
            yield _sse(
                "tool",
                {
                    "run_id": run.id,
                    "tool_call_id": tool_call.id,
                    "name": tool_call.name,
                    "status": "running",
                    "arguments": tool_call.arguments,
                    "result": None,
                },
            )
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
                        mcp_tools=mcp_tools,
                        allowed_mcp=allowed_mcp,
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
            spec = TOOLS.get(tool_call.name)
            if spec is None or not spec.requires_approval:
                AgentRunService.record_tool_message(
                    db,
                    chat,
                    run,
                    tool_call,
                    status,
                    result,
                    thinking_offset=len("".join(thinking)),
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
                    "arguments": tool_call.arguments,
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
    mcp_tools: set[str] | None = None,
    allowed_mcp: list[str] | None = None,
) -> AsyncIterator[str]:
    from core.db.models import AgentAuthorizationRequest, AuthorizationRequest
    from models.AgentModel import AgentCreate, AgentProposalRequest, AgentUpdate
    from models.CommandModel import CommandRunRequest
    from providers.base import ProviderMessage
    from services import AgentRunService, AgentService, CommandService
    from services.AgentProposalService import propose_agent
    from services.WorkspaceService import (
        WorkspaceFileError,
        WorkspaceFileNotFoundError,
        WorkspacePathError,
    )

    name = tool_call.name
    spec = TOOLS.get(name)
    if (
        spec is not None
        and spec.requires_approval
        and name not in APPROVAL_HANDLERS
    ):
        result = {
            "status": "denied",
            "message": (
                "La herramienta requiere aprobación del usuario y no está disponible."
            ),
        }
        AgentRunService.record_tool_message(
            db, chat, run, tool_call, "denied", result
        )
        outcome["result"] = result
        outcome["status"] = "denied"
        return
    if name not in TOOLS:
        if mcp_tools is None or name not in mcp_tools:
            outcome["result"] = {
                "status": "error",
                "message": "La herramienta MCP no está disponible.",
            }
            outcome["status"] = "error"
            return
        from services.McpClientService import mcp_manager

        try:
            status, payload = await mcp_manager.call_tool(
                allowed_mcp, name, arguments
            )
        except Exception as error:
            status = "error"
            payload = {"status": "error", "message": str(error)}
        outcome["result"] = payload
        outcome["status"] = status
        return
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
        child, child_prompt, child_tools, child_mcp = (
            AgentRunService.get_agent_for_run(db, agent_id)
        )
        if child.agent_type != "specialized":
            raise AgentRunService.AgentRunValidationError(
                "Solo se pueden delegar tareas a agentes especializados."
            )
        child_tools = _effective_agent_tools(chat, child_tools)
        child_mcp_definitions = await _mcp_tool_definitions(child_mcp)
        child_permitted = _permitted_tool_names(child_tools, child_mcp_definitions)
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
                allowed_tools=child_permitted,
                allowed_mcp=child_mcp,
                messages=child_messages,
                tool_definitions=AgentRunService.provider_tool_definitions(
                    child_tools, child_mcp_definitions
                ),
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
        background = arguments.get("background", False)
        if (
            not isinstance(command, str)
            or not isinstance(cwd, str)
            or not isinstance(background, bool)
        ):
            raise AgentRunService.AgentRunValidationError(
                "El comando y su directorio deben ser texto y background booleano."
            )
        payload = CommandRunRequest(command=command, cwd=cwd, background=background)
        response = await run_in_threadpool(
            CommandService.run_command, db, user, chat.id, payload, run.id
        )
        while response.status == "pending_approval":
            yield _sse(
                "aprobacion",
                {
                    "kind": "command",
                    "authorization_id": response.authorization_id,
                    "run_id": run.id,
                    "command": response.command,
                    "cwd": response.cwd,
                    "background": background,
                },
            )
            await _wait_for_authorization(
                db, AuthorizationRequest, response.authorization_id, is_disconnected
            )
            response = await run_in_threadpool(
                CommandService.run_command, db, user, chat.id, payload, run.id
            )
        outcome["result"] = response.model_dump(mode="json")
        outcome["status"] = response.status
        return
    if name in {"command_status", "stop_command"}:
        process_id = arguments.get("process_id")
        if not isinstance(process_id, str) or not process_id.strip():
            raise AgentRunService.AgentRunValidationError(
                "El identificador del proceso debe ser texto."
            )
        handler = (
            CommandService.command_status
            if name == "command_status"
            else CommandService.stop_command
        )
        outcome["result"] = await run_in_threadpool(
            handler, db, user, chat.id, process_id.strip()
        )
        outcome["status"] = "completed"
        return
    if name == "delete_file":
        path = arguments.get("path")
        if not isinstance(path, str):
            raise AgentRunService.AgentRunValidationError(
                "La ruta del archivo debe ser texto."
            )
        request = CommandService.request_file_deletion(
            db, user, chat.id, path, run.id
        )
        while request.status == "pending":
            yield _sse(
                "aprobacion",
                {
                    "kind": "delete_file",
                    "authorization_id": request.id,
                    "run_id": run.id,
                    "path": request.command,
                },
            )
            await _wait_for_authorization(
                db, AuthorizationRequest, request.id, is_disconnected
            )
            request = CommandService.request_file_deletion(
                db, user, chat.id, path, run.id
            )
        if request.status != "approved":
            outcome["result"] = {
                "status": "denied",
                "message": request.denial_reason
                or "El usuario denegó la eliminación del archivo.",
            }
            outcome["status"] = "denied"
            return
        try:
            outcome["result"] = CommandService.execute_file_deletion(
                db, user, chat.id, request.id
            )
            outcome["status"] = "completed"
        except (
            CommandService.CommandConflictError,
            CommandService.CommandValidationError,
            AgentRunService.AgentRunValidationError,
            WorkspaceFileError,
            WorkspaceFileNotFoundError,
            WorkspacePathError,
        ) as error:
            outcome["result"] = {"status": "error", "message": str(error)}
            outcome["status"] = "error"
            AgentRunService.record_tool_message(
                db, chat, run, tool_call, "error", outcome["result"]
            )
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
                    "use_mcp": bool(arguments.get("use_mcp", False)),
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
                    "agent": (
                        payload.model_dump(mode="json", exclude_none=True)
                        if payload is not None
                        else None
                    ),
                },
            )
            await _wait_for_authorization(
                db,
                AgentAuthorizationRequest,
                response.authorization_id,
                is_disconnected,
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
        outcome["result"] = response.model_dump(mode="json")
        outcome["status"] = response.status
        return
    if name == "search_documents":
        result = await _search_documents(db, user, chat, model_id, arguments)
        outcome["result"] = result
        outcome["status"] = str(result.get("status", "completed"))
        return
    outcome["result"] = AgentRunService.execute_read_or_workspace_tool(
        db, chat, run, tool_call, arguments
    )
    outcome["status"] = "completed"
