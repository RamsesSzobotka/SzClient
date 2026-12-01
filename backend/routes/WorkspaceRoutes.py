from typing import NoReturn

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from controllers.WorkspaceController import (
    add_workspace,
    get_active,
    get_tree,
    get_workspaces,
    open_existing_workspace,
    reconnect,
    remove_workspace,
    select_active,
)
from core.db.database import get_db
from core.security.auth import get_current_user
from models.WorkspaceModel import (
    WorkspaceCreate,
    WorkspaceReconnect,
    WorkspaceResponse,
    WorkspaceSelection,
    WorkspaceTreeEntry,
)
from services.WorkspaceService import (
    UnsafeWorkspacePathError,
    WorkspaceConflictError,
    WorkspaceNotFoundError,
    WorkspacePathError,
)


router = APIRouter(
    prefix="/workspaces",
    tags=["workspaces"],
    dependencies=[Depends(get_current_user)],
)


def _raise_workspace_error(error: Exception) -> NoReturn:
    if isinstance(error, WorkspaceNotFoundError):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, WorkspaceConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from error
    if isinstance(error, UnsafeWorkspacePathError):
        raise HTTPException(status_code=400, detail=str(error)) from error
    if isinstance(error, WorkspacePathError):
        raise HTTPException(status_code=400, detail=str(error)) from error
    raise error


@router.get("", response_model=list[WorkspaceResponse])
def list_endpoint(db: Session = Depends(get_db)) -> list[WorkspaceResponse]:
    return get_workspaces(db)


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_endpoint(
    payload: WorkspaceCreate, db: Session = Depends(get_db)
) -> WorkspaceResponse:
    try:
        return add_workspace(db, payload.name, payload.path, payload.description)
    except (WorkspacePathError, WorkspaceConflictError) as error:
        _raise_workspace_error(error)


@router.get("/active", response_model=WorkspaceResponse | None)
def active_endpoint(db: Session = Depends(get_db)) -> WorkspaceResponse | None:
    return get_active(db)


@router.put("/active", response_model=WorkspaceResponse | None)
def select_endpoint(
    payload: WorkspaceSelection, db: Session = Depends(get_db)
) -> WorkspaceResponse | None:
    try:
        return select_active(db, payload.workspace_id)
    except WorkspaceNotFoundError as error:
        _raise_workspace_error(error)


@router.post("/{workspace_id}/open", response_model=WorkspaceResponse)
def open_endpoint(
    workspace_id: str, db: Session = Depends(get_db)
) -> WorkspaceResponse:
    try:
        return open_existing_workspace(db, workspace_id)
    except (WorkspaceNotFoundError, WorkspacePathError) as error:
        _raise_workspace_error(error)


@router.post("/{workspace_id}/reconnect", response_model=WorkspaceResponse)
def reconnect_endpoint(
    workspace_id: str,
    payload: WorkspaceReconnect,
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    try:
        return reconnect(db, workspace_id, payload.path)
    except (WorkspaceNotFoundError, WorkspaceConflictError, WorkspacePathError) as error:
        _raise_workspace_error(error)


@router.get("/{workspace_id}/tree", response_model=list[WorkspaceTreeEntry])
def tree_endpoint(
    workspace_id: str,
    path: str = Query(default="", max_length=4096),
    db: Session = Depends(get_db),
) -> list[dict[str, str]]:
    try:
        return get_tree(db, workspace_id, path)
    except (WorkspaceNotFoundError, WorkspacePathError) as error:
        _raise_workspace_error(error)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_endpoint(workspace_id: str, db: Session = Depends(get_db)) -> Response:
    try:
        remove_workspace(db, workspace_id)
    except WorkspaceNotFoundError as error:
        _raise_workspace_error(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
