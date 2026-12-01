from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.orm import Session

from core.db.models import Chat, User
from models.ChatModel import ChatStreamRequest
from services.ChatService import stream_chat


def stream_message(
    db: Session,
    user: User,
    chat: Chat,
    payload: ChatStreamRequest,
    request: Request,
) -> AsyncIterator[str]:
    return stream_chat(db, user, chat, payload, request)

