import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db.models import Chat, Message, User, utc_now
from models.ChatModel import ChatStreamRequest
from providers.base import ProviderError, ProviderMessage
from providers.registry import build_provider_registry


class ChatNotFoundError(Exception):
    pass


def get_user_chat(db: Session, chat_id: str, user_id: int) -> Chat:
    chat = db.scalar(
        select(Chat).where(Chat.id == chat_id, Chat.user_id == user_id)
    )
    if chat is None:
        raise ChatNotFoundError("No se encontró el chat.")
    return chat


def _sse(event: str, payload: dict[str, object]) -> str:
    return (
        f"event: {event}\n"
        f"data: {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}\n\n"
    )


def _mark_message(db: Session, message: Message, status: str) -> None:
    message.status = status
    db.commit()
    db.refresh(message)


async def stream_chat(
    db: Session,
    user: User,
    chat: Chat,
    payload: ChatStreamRequest,
    request: Request,
) -> AsyncIterator[str]:
    user_message = Message(
        chat_id=chat.id,
        role="user",
        content=payload.content,
        status="completed",
        model=payload.model,
    )
    assistant_message = Message(
        chat_id=chat.id,
        role="assistant",
        content="",
        status="streaming",
        model=payload.model,
    )
    db.add_all([user_message, assistant_message])
    chat.updated_at = utc_now()
    db.commit()
    db.refresh(assistant_message)

    thinking = ""
    content = ""
    interrupted = False
    try:
        registry = build_provider_registry(db, user.id)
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
            num_ctx=payload.num_ctx,
            think=payload.think,
        ):
            if await request.is_disconnected():
                interrupted = True
                break
            if chunk.kind == "thinking":
                thinking += chunk.content
                assistant_message.thinking = thinking
                yield _sse("thinking", {"content": chunk.content})
            else:
                content += chunk.content
                assistant_message.content = content
                yield _sse("token", {"content": chunk.content})
            db.commit()

        if interrupted:
            assistant_message.content = content
            assistant_message.thinking = thinking or None
            _mark_message(db, assistant_message, "interrupted")
            return

        assistant_message.content = content
        assistant_message.thinking = thinking or None
        assistant_message.metadata_json = {
            "usage": {
                "tokens": len((thinking + content).split()),
                "num_ctx": payload.num_ctx,
            }
        }
        db.commit()
        db.refresh(assistant_message)
        yield _sse(
            "uso",
            {
                "tokens": len((thinking + content).split()),
                "num_ctx": payload.num_ctx,
                "percentage": (
                    round(len((thinking + content).split()) / payload.num_ctx * 100, 2)
                    if payload.num_ctx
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
        _mark_message(db, assistant_message, "interrupted")
        raise
    except ProviderError as error:
        assistant_message.content = content
        assistant_message.thinking = thinking or None
        _mark_message(db, assistant_message, "error")
        yield _sse("error", {"message": str(error), "message_id": assistant_message.id})

