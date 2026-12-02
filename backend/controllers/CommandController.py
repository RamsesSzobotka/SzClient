from fastapi import HTTPException
from sqlalchemy.orm import Session

from core.db.models import User
from models.CommandModel import (
    AuthorizationDecisionRequest,
    AuthorizationResponse,
    CommandRunRequest,
    CommandRunResponse,
)
from services import CommandService
from services.ChatService import ChatNotFoundError
from services.CommandService import (
    CommandConflictError,
    CommandNotFoundError,
    CommandValidationError,
)
from services.WorkspaceService import (
    UnsafeWorkspacePathError,
    WorkspaceNotFoundError,
    WorkspacePathError,
)


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, (ChatNotFoundError, CommandNotFoundError, WorkspaceNotFoundError)):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, CommandConflictError):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, CommandValidationError):
        return HTTPException(status_code=422, detail=str(error))
    if isinstance(error, (UnsafeWorkspacePathError, WorkspacePathError)):
        return HTTPException(status_code=400, detail=str(error))
    raise error


def run_command(
    db: Session, user: User, chat_id: str, payload: CommandRunRequest
) -> CommandRunResponse:
    try:
        return CommandService.run_command(db, user, chat_id, payload)
    except (
        ChatNotFoundError,
        WorkspaceNotFoundError,
        CommandValidationError,
        UnsafeWorkspacePathError,
        WorkspacePathError,
    ) as error:
        raise _http_error(error) from error


def decide_authorization(
    db: Session,
    user: User,
    authorization_id: str,
    payload: AuthorizationDecisionRequest,
) -> AuthorizationResponse:
    try:
        request = CommandService.decide_authorization(
            db, user, authorization_id, payload
        )
    except (CommandNotFoundError, CommandConflictError) as error:
        raise _http_error(error) from error
    return AuthorizationResponse.model_validate(request)
