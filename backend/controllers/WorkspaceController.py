from sqlalchemy.orm import Session

from core.db.models import Workspace
from models.WorkspaceModel import WorkspaceResponse
from services.WorkspaceService import (
    create_workspace,
    delete_workspace,
    get_active_workspace,
    list_workspace_tree,
    list_workspaces,
    open_workspace,
    reconnect_workspace,
    select_active_workspace,
    workspace_is_available,
)


def _serialize_workspace(workspace: Workspace) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        path=workspace.path,
        available=workspace_is_available(workspace.path),
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
        last_opened_at=workspace.last_opened_at,
    )


def serialize_workspace(workspace: Workspace | None) -> WorkspaceResponse | None:
    if workspace is None:
        return None
    return _serialize_workspace(workspace)


def get_workspaces(db: Session) -> list[WorkspaceResponse]:
    responses: list[WorkspaceResponse] = []
    for workspace in list_workspaces(db):
        responses.append(_serialize_workspace(workspace))
    return responses


def add_workspace(
    db: Session, name: str, path: str, description: str | None
) -> WorkspaceResponse:
    return _serialize_workspace(create_workspace(db, name, path, description))


def get_active(db: Session) -> WorkspaceResponse | None:
    return serialize_workspace(get_active_workspace(db))


def select_active(db: Session, workspace_id: str | None) -> WorkspaceResponse | None:
    return serialize_workspace(select_active_workspace(db, workspace_id))


def open_existing_workspace(db: Session, workspace_id: str) -> WorkspaceResponse:
    return _serialize_workspace(open_workspace(db, workspace_id))


def reconnect(
    db: Session, workspace_id: str, path: str
) -> WorkspaceResponse:
    return _serialize_workspace(reconnect_workspace(db, workspace_id, path))


def remove_workspace(db: Session, workspace_id: str) -> None:
    delete_workspace(db, workspace_id)


def get_tree(
    db: Session, workspace_id: str, relative_path: str
) -> list[dict[str, str]]:
    return list_workspace_tree(db, workspace_id, relative_path)
