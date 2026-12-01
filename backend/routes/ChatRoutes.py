from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from controllers.ChatController import regenerate_message, stream_message
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.ChatModel import (
    ChatCreateRequest,
    ChatRegenerateRequest,
    ChatResponse,
    ChatStreamRequest,
    ChatUpdateRequest,
    MessageResponse,
)
from services.ChatService import (
    ChatConflictError,
    ChatNotFoundError,
    ChatValidationError,
    create_chat,
    delete_chat,
    get_user_chat,
    list_chat_messages,
    list_user_chats,
    update_chat,
)
from services.WorkspaceService import WorkspaceNotFoundError


router = APIRouter(prefix="/chats", tags=["chat"])


@router.post("", response_model=ChatResponse, status_code=status.HTTP_201_CREATED)
def create_chat_endpoint(
    payload: ChatCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    try:
        return create_chat(db, user.id, payload.title, payload.workspace_id)
    except WorkspaceNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("", response_model=list[ChatResponse])
def list_chats_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatResponse]:
    return list_user_chats(db, user.id)


@router.patch("/{chat_id}", response_model=ChatResponse)
def update_chat_endpoint(
    chat_id: str,
    payload: ChatUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    try:
        return update_chat(
            db, chat_id, user.id, payload.model_dump(exclude_unset=True)
        )
    except ChatNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except WorkspaceNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ChatValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_endpoint(
    chat_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    try:
        delete_chat(db, chat_id, user.id)
    except ChatNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{chat_id}/messages", response_model=list[MessageResponse])
def list_messages_endpoint(
    chat_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MessageResponse]:
    try:
        return list_chat_messages(db, chat_id, user.id)
    except ChatNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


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


@router.post("/{chat_id}/messages/{message_id}/regenerate")
async def regenerate_message_endpoint(
    chat_id: str,
    message_id: str,
    payload: ChatRegenerateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    try:
        chat = get_user_chat(db, chat_id, user.id)
        events = regenerate_message(db, user, chat, message_id, payload, request)
        return StreamingResponse(
            events,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    except ChatNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ChatConflictError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ChatValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

