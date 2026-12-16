from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from controllers.ChatController import (
    create_chat,
    delete_chat,
    get_agent_run,
    list_agent_runs,
    list_chats,
    list_messages,
    regenerate_message,
    stream_message,
    update_chat,
)
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.ChatModel import (
    AgentRunResponse,
    ChatCreateRequest,
    ChatRegenerateRequest,
    ChatResponse,
    ChatStreamRequest,
    ChatUpdateRequest,
    MessageResponse,
)

router = APIRouter(prefix="/chats", tags=["chat"])

STREAM_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


@router.post("", response_model=ChatResponse, status_code=status.HTTP_201_CREATED)
def create_chat_endpoint(
    payload: ChatCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    return create_chat(db, user.id, payload)


@router.get("", response_model=list[ChatResponse])
def list_chats_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatResponse]:
    return list_chats(db, user.id)


@router.patch("/{chat_id}", response_model=ChatResponse)
def update_chat_endpoint(
    chat_id: str,
    payload: ChatUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    return update_chat(db, user.id, chat_id, payload)


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_endpoint(
    chat_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_chat(db, user.id, chat_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{chat_id}/messages", response_model=list[MessageResponse])
def list_messages_endpoint(
    chat_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MessageResponse]:
    return list_messages(db, user.id, chat_id)


@router.get(
    "/{chat_id}/agent-runs", response_model=list[AgentRunResponse]
)
def list_agent_runs_endpoint(
    chat_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AgentRunResponse]:
    return list_agent_runs(db, user.id, chat_id)


@router.get(
    "/{chat_id}/agent-runs/{run_id}", response_model=AgentRunResponse
)
def get_agent_run_endpoint(
    chat_id: str,
    run_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentRunResponse:
    return get_agent_run(db, user.id, chat_id, run_id)


@router.post("/{chat_id}/messages/stream")
async def stream_message_endpoint(
    chat_id: str,
    payload: ChatStreamRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    return StreamingResponse(
        stream_message(db, user, chat_id, payload, request.is_disconnected),
        media_type="text/event-stream",
        headers=STREAM_HEADERS,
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
    return StreamingResponse(
        regenerate_message(
            db, user, chat_id, message_id, payload, request.is_disconnected
        ),
        media_type="text/event-stream",
        headers=STREAM_HEADERS,
    )
