from typing import NoReturn

from fastapi import HTTPException
from sqlalchemy.orm import Session

from core.db.models import User
from models.AgentModel import (
    AgentAuthorizationDecisionRequest,
    AgentAuthorizationResponse,
    AgentChangeResponse,
    AgentCreate,
    AgentCreateRequest,
    AgentPermissionsChange,
    AgentPermissionsResponse,
    AgentPermissionsUpdate,
    AgentProposalRequest,
    AgentResponse,
    AgentSummary,
    AgentUpdate,
    AgentUpdateRequest,
)
from providers.base import ProviderError
from services import AgentService
from services.AgentProposalService import propose_agent as build_proposal
from services.AgentService import (
    AgentConflictError,
    AgentNotFoundError,
    AgentPermissionError,
    AgentValidationError,
)
from services.ChatService import ChatNotFoundError


def _raise_agent_error(error: Exception) -> NoReturn:
    if isinstance(error, (AgentNotFoundError, ChatNotFoundError)):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, AgentPermissionError):
        raise HTTPException(status_code=403, detail=str(error)) from error
    if isinstance(error, AgentConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from error
    if isinstance(error, AgentValidationError):
        raise HTTPException(status_code=422, detail=str(error)) from error
    if isinstance(error, ProviderError):
        raise HTTPException(status_code=502, detail=str(error)) from error
    if isinstance(error, RuntimeError):
        raise HTTPException(status_code=500, detail=str(error)) from error
    raise error


def list_agents(db: Session) -> list[AgentSummary]:
    return [
        AgentService.serialize_summary(db, agent)
        for agent in AgentService.list_agents(db)
    ]


def get_permissions(db: Session) -> AgentPermissionsResponse:
    return AgentPermissionsResponse(
        agents=AgentService.list_permissions(db),
        tools=AgentService.list_tools(),
        mcp_servers=AgentService.list_mcp_servers_for_permissions(),
    )


def update_permissions(
    db: Session, agent_id: str, payload: AgentPermissionsUpdate
) -> AgentPermissionsChange:
    try:
        return AgentService.update_permissions(db, agent_id, payload)
    except (AgentNotFoundError, AgentValidationError) as error:
        _raise_agent_error(error)


def get_agent(db: Session, agent_id: str) -> AgentResponse:
    try:
        return AgentService.serialize_agent(
            db, AgentService.get_agent(db, agent_id)
        )
    except AgentNotFoundError as error:
        _raise_agent_error(error)


def create_agent(db: Session, payload: AgentCreate) -> AgentResponse:
    try:
        agent = AgentService.create_agent(db, payload)
    except (AgentConflictError, AgentValidationError) as error:
        _raise_agent_error(error)
    return AgentService.serialize_agent(db, agent)


def update_agent(
    db: Session, agent_id: str, payload: AgentUpdate
) -> AgentResponse:
    try:
        agent = AgentService.update_agent(db, agent_id, payload)
    except (
        AgentNotFoundError,
        AgentConflictError,
        AgentValidationError,
    ) as error:
        _raise_agent_error(error)
    return AgentService.serialize_agent(db, agent)


def delete_agent(db: Session, agent_id: str) -> None:
    try:
        AgentService.delete_agent(db, agent_id)
    except AgentNotFoundError as error:
        _raise_agent_error(error)


async def propose_agent(
    db: Session, user: User, payload: AgentProposalRequest
) -> AgentCreate:
    try:
        return await build_proposal(db, user, payload)
    except (AgentValidationError, ProviderError, RuntimeError) as error:
        _raise_agent_error(error)


def request_create(
    db: Session, user: User, chat_id: str, payload: AgentCreateRequest
) -> AgentChangeResponse:
    try:
        return AgentService.request_agent_change(
            db,
            user,
            chat_id,
            "create",
            payload.acting_agent_id,
            payload=payload.agent,
        )
    except (
        ChatNotFoundError,
        AgentNotFoundError,
        AgentPermissionError,
        AgentValidationError,
    ) as error:
        _raise_agent_error(error)


def request_update(
    db: Session,
    user: User,
    chat_id: str,
    agent_id: str,
    payload: AgentUpdateRequest,
) -> AgentChangeResponse:
    try:
        return AgentService.request_agent_change(
            db,
            user,
            chat_id,
            "update",
            payload.acting_agent_id,
            target_agent_id=agent_id,
            payload=payload.agent,
        )
    except (
        ChatNotFoundError,
        AgentNotFoundError,
        AgentPermissionError,
        AgentValidationError,
    ) as error:
        _raise_agent_error(error)


def request_delete(
    db: Session, user: User, chat_id: str, agent_id: str, acting_agent_id: str
) -> AgentChangeResponse:
    try:
        return AgentService.request_agent_change(
            db,
            user,
            chat_id,
            "delete",
            acting_agent_id,
            target_agent_id=agent_id,
        )
    except (
        ChatNotFoundError,
        AgentNotFoundError,
        AgentPermissionError,
        AgentValidationError,
    ) as error:
        _raise_agent_error(error)


def decide_agent_authorization(
    db: Session,
    user: User,
    authorization_id: str,
    payload: AgentAuthorizationDecisionRequest,
) -> AgentAuthorizationResponse:
    try:
        request = AgentService.decide_agent_authorization(
            db, user, authorization_id, payload
        )
    except (AgentNotFoundError, AgentConflictError, AgentValidationError) as error:
        _raise_agent_error(error)
    return AgentAuthorizationResponse.model_validate(request)
