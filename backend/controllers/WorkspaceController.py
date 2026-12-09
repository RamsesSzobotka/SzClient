from pathlib import Path
from typing import Literal, NoReturn

from fastapi import HTTPException
from sqlalchemy.orm import Session

from core.db.models import Workspace
from models.WorkspaceModel import WorkspaceChangeResponse, WorkspaceResponse
from services.WorkspaceService import (
    UnsafeWorkspacePathError,
    WorkspaceChangePersistenceError,
    WorkspaceConflictError,
    WorkspaceFileConflictError,
    WorkspaceFileError,
    WorkspaceFileNotFoundError,
    WorkspaceNotFoundError,
    WorkspacePathError,
    browse_directories,
    create_workspace,
    create_workspace_directory,
    delete_workspace,
    delete_workspace_file,
    edit_workspace_file,
    get_active_workspace,
    keep_workspace_changes,
    list_workspace_changes,
    list_workspace_files,
    list_workspace_tree,
    list_workspaces,
    open_workspace,
    read_workspace_file,
    reconnect_workspace,
    revert_workspace_change,
    revert_workspace_chat_changes,
    reveal_workspace,
    search_workspace_files,
    select_active_workspace,
    workspace_is_available,
    write_workspace_file,
)


def raise_workspace_error(error: Exception) -> NoReturn:
    if isinstance(error, WorkspaceNotFoundError):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, WorkspaceFileNotFoundError):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, WorkspaceConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from error
    if isinstance(error, WorkspaceFileConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from error
    if isinstance(error, WorkspaceChangePersistenceError):
        raise HTTPException(status_code=500, detail=str(error)) from error
    if isinstance(error, UnsafeWorkspacePathError):
        raise HTTPException(status_code=400, detail=str(error)) from error
    if isinstance(error, WorkspaceFileError):
        raise HTTPException(status_code=400, detail=str(error)) from error
    if isinstance(error, WorkspacePathError):
        raise HTTPException(status_code=400, detail=str(error)) from error
    raise error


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
    db: Session,
    name: str,
    path: str,
    description: str | None,
    create_missing: bool = False,
) -> WorkspaceResponse:
    return _serialize_workspace(
        create_workspace(db, name, path, description, create_missing)
    )


def browse(path: str | None) -> dict[str, object]:
    return browse_directories(path)


def reveal(db: Session, workspace_id: str) -> None:
    reveal_workspace(db, workspace_id)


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


def get_files(
    db: Session, workspace_id: str, relative_path: str
) -> list[dict[str, str]]:
    return list_workspace_files(db, workspace_id, relative_path)


def read_file(db: Session, workspace_id: str, relative_path: str) -> dict[str, str]:
    return read_workspace_file(db, workspace_id, relative_path)


def write_file(
    db: Session, workspace_id: str, relative_path: str, content: str
) -> dict[str, str]:
    return write_workspace_file(db, workspace_id, relative_path, content)


def edit_file(
    db: Session,
    workspace_id: str,
    relative_path: str,
    old_text: str,
    new_text: str,
) -> dict[str, str]:
    return edit_workspace_file(
        db, workspace_id, relative_path, old_text, new_text
    )


def delete_file(db: Session, workspace_id: str, relative_path: str) -> None:
    delete_workspace_file(db, workspace_id, relative_path)


def create_directory(
    db: Session, workspace_id: str, relative_path: str
) -> dict[str, str]:
    result = create_workspace_directory(db, workspace_id, relative_path)
    return {
        "name": Path(result["path"]).name,
        "path": result["path"],
        "type": "directory",
    }


def search_files(
    db: Session,
    workspace_id: str,
    query: str,
    limit: int,
    mode: Literal["name", "content", "both"],
) -> dict[str, object]:
    return search_workspace_files(db, workspace_id, query, limit, mode)


def get_changes(
    db: Session,
    workspace_id: str,
    limit: int,
    chat_id: str | None = None,
) -> list[WorkspaceChangeResponse]:
    return [
        WorkspaceChangeResponse.model_validate(change)
        for change in list_workspace_changes(db, workspace_id, limit, chat_id)
    ]


def revert_changes(
    db: Session,
    workspace_id: str,
    chat_id: str,
    relative_path: str | None = None,
) -> int:
    if relative_path:
        return revert_workspace_change(db, workspace_id, chat_id, relative_path)
    return revert_workspace_chat_changes(db, workspace_id, chat_id)


def keep_changes(db: Session, workspace_id: str, chat_id: str) -> int:
    return keep_workspace_changes(db, workspace_id, chat_id)
