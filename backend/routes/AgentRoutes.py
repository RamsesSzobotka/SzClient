from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from controllers.AgentController import (
    create_agent,
    decide_agent_authorization,
    delete_agent,
    get_agent,
    get_permissions,
    list_agents,
    propose_agent,
    request_create,
    request_delete,
    request_update,
    update_agent,
    update_permissions,
)
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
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


router = APIRouter(
    tags=["agents"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/agents", response_model=list[AgentSummary])
def list_endpoint(db: Session = Depends(get_db)) -> list[AgentSummary]:
    return list_agents(db)


@router.get("/agent-permissions", response_model=AgentPermissionsResponse)
def permissions_endpoint(db: Session = Depends(get_db)) -> AgentPermissionsResponse:
    return get_permissions(db)


@router.put(
    "/agents/{agent_id}/permissions", response_model=AgentPermissionsChange
)
def update_permissions_endpoint(
    agent_id: str,
    payload: AgentPermissionsUpdate,
    db: Session = Depends(get_db),
) -> AgentPermissionsChange:
    return update_permissions(db, agent_id, payload)


@router.post(
    "/agents/proposals",
    response_model=AgentCreate,
    status_code=status.HTTP_200_OK,
)
async def propose_endpoint(
    payload: AgentProposalRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentCreate:
    return await propose_agent(db, user, payload)


@router.post(
    "/agents",
    response_model=AgentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_endpoint(
    payload: AgentCreate, db: Session = Depends(get_db)
) -> AgentResponse:
    return create_agent(db, payload)


@router.get("/agents/{agent_id}", response_model=AgentResponse)
def get_endpoint(agent_id: str, db: Session = Depends(get_db)) -> AgentResponse:
    return get_agent(db, agent_id)


@router.patch("/agents/{agent_id}", response_model=AgentResponse)
def update_endpoint(
    agent_id: str, payload: AgentUpdate, db: Session = Depends(get_db)
) -> AgentResponse:
    return update_agent(db, agent_id, payload)


@router.delete("/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_endpoint(agent_id: str, db: Session = Depends(get_db)) -> Response:
    delete_agent(db, agent_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/chats/{chat_id}/agents", response_model=AgentChangeResponse)
def request_create_endpoint(
    chat_id: str,
    payload: AgentCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentChangeResponse:
    return request_create(db, user, chat_id, payload)


@router.patch(
    "/chats/{chat_id}/agents/{agent_id}", response_model=AgentChangeResponse
)
def request_update_endpoint(
    chat_id: str,
    agent_id: str,
    payload: AgentUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentChangeResponse:
    return request_update(db, user, chat_id, agent_id, payload)


@router.delete(
    "/chats/{chat_id}/agents/{agent_id}", response_model=AgentChangeResponse
)
def request_delete_endpoint(
    chat_id: str,
    agent_id: str,
    acting_agent_id: str = Query(min_length=1, max_length=36),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentChangeResponse:
    return request_delete(db, user, chat_id, agent_id, acting_agent_id)


@router.post(
    "/agent-authorizations/{authorization_id}/decision",
    response_model=AgentAuthorizationResponse,
)
def decide_authorization_endpoint(
    authorization_id: str,
    payload: AgentAuthorizationDecisionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentAuthorizationResponse:
    return decide_agent_authorization(db, user, authorization_id, payload)
