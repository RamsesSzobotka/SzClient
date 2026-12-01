from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from controllers.ChatController import stream_message
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.ChatModel import ChatStreamRequest
from services.ChatService import ChatNotFoundError, get_user_chat


router = APIRouter(prefix="/chats", tags=["chat"])


@router.post("/{chat_id}/messages/stream")
async def stream_message_endpoint(
    chat_id: str,
    payload: ChatStreamRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    try:
        chat = get_user_chat(db, chat_id, user.id)
    except ChatNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return StreamingResponse(
        stream_message(db, user, chat, payload, request),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

