from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.orm import Session

from core.db.models import Chat, User
from models.ChatModel import ChatRegenerateRequest, ChatStreamRequest
from services.ChatService import regenerate_chat_response, stream_chat


def stream_message(
    db: Session,
    user: User,
    chat: Chat,
    payload: ChatStreamRequest,
    request: Request,
) -> AsyncIterator[str]:
    return stream_chat(db, user, chat, payload, request)


def regenerate_message(
    db: Session,
    user: User,
    chat: Chat,
    message_id: str,
    payload: ChatRegenerateRequest,
    request: Request,
) -> AsyncIterator[str]:
    return regenerate_chat_response(db, user, chat, message_id, payload, request)

