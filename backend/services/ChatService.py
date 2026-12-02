import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from core.db.models import Chat, Message, User, utc_now
from models.ChatModel import ChatRegenerateRequest, ChatStreamRequest
from providers.base import ProviderError, ProviderMessage
from providers.registry import build_provider_registry
from services.WorkspaceService import get_workspace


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

    usage = assistant_message.metadata_json.get("usage", {})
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
                    "mensaje": f"El proveedor {skipped.name} se omitió: {skipped.reason}.",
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
