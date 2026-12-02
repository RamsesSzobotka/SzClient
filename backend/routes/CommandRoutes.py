from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.CommandController import decide_authorization, run_command
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.CommandModel import (
    AuthorizationDecisionRequest,
    AuthorizationResponse,
    CommandRunRequest,
    CommandRunResponse,
)


router = APIRouter(tags=["commands"])


@router.post("/chats/{chat_id}/commands", response_model=CommandRunResponse)
def run_command_endpoint(
    chat_id: str,
    payload: CommandRunRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CommandRunResponse:
    return run_command(db, user, chat_id, payload)


@router.post(
    "/authorizations/{authorization_id}/decision",
    response_model=AuthorizationResponse,
)
def decide_authorization_endpoint(
    authorization_id: str,
    payload: AuthorizationDecisionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthorizationResponse:
    return decide_authorization(db, user, authorization_id, payload)
