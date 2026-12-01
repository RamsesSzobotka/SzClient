from pathlib import Path
from typing import Literal, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from controllers.WorkspaceController import (
    add_workspace,
    create_directory,
    delete_file,
    edit_file,
    get_active,
    get_changes,
    get_files,
    get_tree,
    get_workspaces,
    open_existing_workspace,
    read_file,
    reconnect,
    remove_workspace,
    search_files,
    select_active,
    write_file,
)
from core.db.database import get_db
from core.security.auth import get_current_user
from models.WorkspaceModel import (
    WorkspaceCreate,
    WorkspaceChangeResponse,
    WorkspaceDirectoryCreateRequest,
    WorkspaceFileContent,
    WorkspaceFileEditRequest,
    WorkspaceFileEntry,
    WorkspaceFileWriteRequest,
    WorkspaceReconnect,
    WorkspaceResponse,
    WorkspaceSearchResponse,
    WorkspaceSelection,
    WorkspaceTreeEntry,
)
from services.WorkspaceService import (
    MAX_SEARCH_RESULTS,
    WorkspaceChangePersistenceError,
    WorkspaceFileConflictError,
    WorkspaceFileError,
    WorkspaceFileNotFoundError,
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


@router.get("/{workspace_id}/files", response_model=list[WorkspaceFileEntry])
def files_endpoint(
    workspace_id: str,
    path: str = Query(default="", max_length=4096),
    db: Session = Depends(get_db),
) -> list[dict[str, str]]:
    try:
        return get_files(db, workspace_id, path)
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileError,
    ) as error:
        _raise_workspace_error(error)


@router.get("/{workspace_id}/file", response_model=WorkspaceFileContent)
def read_file_endpoint(
    workspace_id: str,
    path: str = Query(min_length=1, max_length=4096),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        return read_file(db, workspace_id, path)
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileNotFoundError,
        WorkspaceFileError,
    ) as error:
        _raise_workspace_error(error)


@router.put(
    "/{workspace_id}/file",
    response_model=WorkspaceFileContent,
    status_code=status.HTTP_200_OK,
)
def write_file_endpoint(
    workspace_id: str,
    payload: WorkspaceFileWriteRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        return write_file(db, workspace_id, payload.path, payload.content)
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileNotFoundError,
        WorkspaceFileConflictError,
        WorkspaceFileError,
    ) as error:
        _raise_workspace_error(error)


@router.patch("/{workspace_id}/file", response_model=WorkspaceFileContent)
def edit_file_endpoint(
    workspace_id: str,
    payload: WorkspaceFileEditRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        return edit_file(
            db, workspace_id, payload.path, payload.old_text, payload.new_text
        )
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileNotFoundError,
        WorkspaceFileError,
    ) as error:
        _raise_workspace_error(error)


@router.delete("/{workspace_id}/file", status_code=status.HTTP_204_NO_CONTENT)
def delete_file_endpoint(
    workspace_id: str,
    path: str = Query(min_length=1, max_length=4096),
    db: Session = Depends(get_db),
) -> Response:
    try:
        delete_file(db, workspace_id, path)
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileNotFoundError,
        WorkspaceFileError,
    ) as error:
        _raise_workspace_error(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{workspace_id}/directories",
    response_model=WorkspaceFileEntry,
    status_code=status.HTTP_201_CREATED,
)
def create_directory_endpoint(
    workspace_id: str,
    payload: WorkspaceDirectoryCreateRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        result = create_directory(db, workspace_id, payload.path)
        name = Path(result["path"]).name
        return {"name": name, "path": result["path"], "type": "directory"}
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileConflictError,
        WorkspaceFileError,
    ) as error:
        _raise_workspace_error(error)


@router.get("/{workspace_id}/search", response_model=WorkspaceSearchResponse)
def search_endpoint(
    workspace_id: str,
    query: str = Query(min_length=1, max_length=4096),
    limit: int = Query(default=100, ge=1, le=MAX_SEARCH_RESULTS),
    mode: Literal["name", "content", "both"] = "content",
    db: Session = Depends(get_db),
) -> dict[str, object]:
    try:
        return search_files(db, workspace_id, query, limit, mode)
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileError,
    ) as error:
        _raise_workspace_error(error)


@router.get("/{workspace_id}/changes", response_model=list[WorkspaceChangeResponse])
def changes_endpoint(
    workspace_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[WorkspaceChangeResponse]:
    try:
        return get_changes(db, workspace_id, limit)
    except WorkspaceNotFoundError as error:
        _raise_workspace_error(error)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_endpoint(workspace_id: str, db: Session = Depends(get_db)) -> Response:
    try:
        remove_workspace(db, workspace_id)
    except WorkspaceNotFoundError as error:
        _raise_workspace_error(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
