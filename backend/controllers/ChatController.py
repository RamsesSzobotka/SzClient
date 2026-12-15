from collections.abc import AsyncIterator, Awaitable, Callable

from fastapi import HTTPException
from sqlalchemy.orm import Session

from core.db.models import User
from models.ChatModel import (
    AgentRunResponse,
    ChatCreateRequest,
    ChatRegenerateRequest,
    ChatResponse,
    ChatStreamRequest,
    ChatUpdateRequest,
    MessageResponse,
)
from services import ChatService
from services.WorkspaceService import WorkspaceNotFoundError

DisconnectCheck = Callable[[], Awaitable[bool]]


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, (ChatService.ChatNotFoundError, WorkspaceNotFoundError)):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, ChatService.ChatConflictError):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, ChatService.ChatValidationError):
        return HTTPException(status_code=422, detail=str(error))
    raise error


def create_chat(
    db: Session, user_id: int, payload: ChatCreateRequest
) -> ChatResponse:
    try:
        chat = ChatService.create_chat(
            db, user_id, payload.title, payload.workspace_id
        )
    except WorkspaceNotFoundError as error:
        raise _http_error(error) from error
    return ChatResponse.model_validate(chat)


def list_chats(db: Session, user_id: int) -> list[ChatResponse]:
    return [
        ChatResponse.model_validate(chat)
        for chat in ChatService.list_user_chats(db, user_id)
    ]


def update_chat(
    db: Session, user_id: int, chat_id: str, payload: ChatUpdateRequest
) -> ChatResponse:
    try:
        chat = ChatService.update_chat(
            db, chat_id, user_id, payload.model_dump(exclude_unset=True)
        )
    except (
        ChatService.ChatNotFoundError,
        WorkspaceNotFoundError,
        ChatService.ChatValidationError,
    ) as error:
        raise _http_error(error) from error
    return ChatResponse.model_validate(chat)


def delete_chat(db: Session, user_id: int, chat_id: str) -> None:
    try:
        ChatService.delete_chat(db, chat_id, user_id)
    except ChatService.ChatNotFoundError as error:
        raise _http_error(error) from error


def list_messages(
    db: Session, user_id: int, chat_id: str
) -> list[MessageResponse]:
    try:
        messages = ChatService.list_chat_messages(db, chat_id, user_id)
    except ChatService.ChatNotFoundError as error:
        raise _http_error(error) from error
    return [MessageResponse.model_validate(message) for message in messages]


def list_agent_runs(
    db: Session, user_id: int, chat_id: str
) -> list[AgentRunResponse]:
    try:
        runs = ChatService.list_chat_agent_runs(db, chat_id, user_id)
    except ChatService.ChatNotFoundError as error:
        raise _http_error(error) from error
    return [AgentRunResponse.model_validate(run) for run in runs]


def get_agent_run(
    db: Session, user_id: int, chat_id: str, run_id: str
) -> AgentRunResponse:
    try:
        run = ChatService.get_chat_agent_run(db, chat_id, run_id, user_id)
    except ChatService.ChatNotFoundError as error:
        raise _http_error(error) from error
    return AgentRunResponse.model_validate(run)


def stream_message(
    db: Session,
    user: User,
    chat_id: str,
    payload: ChatStreamRequest,
    is_disconnected: DisconnectCheck,
) -> AsyncIterator[str]:
    try:
        chat = ChatService.get_user_chat(db, chat_id, user.id)
        ChatService.validate_stream_request(db, user.id, payload)
    except (
        ChatService.ChatNotFoundError,
        ChatService.ChatValidationError,
    ) as error:
        raise _http_error(error) from error
    return ChatService.stream_chat(db, user, chat, payload, is_disconnected)


def regenerate_message(
    db: Session,
    user: User,
    chat_id: str,
    message_id: str,
    payload: ChatRegenerateRequest,
    is_disconnected: DisconnectCheck,
) -> AsyncIterator[str]:
    try:
        chat = ChatService.get_user_chat(db, chat_id, user.id)
        return ChatService.regenerate_chat_response(
            db, user, chat, message_id, payload, is_disconnected
        )
    except (
        ChatService.ChatNotFoundError,
        ChatService.ChatConflictError,
        ChatService.ChatValidationError,
    ) as error:
        raise _http_error(error) from error
