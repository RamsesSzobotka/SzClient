from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from controllers.WorkspaceController import (
    add_workspace,
    browse,
    create_directory,
    delete_file,
    edit_file,
    get_active,
    get_changes,
    get_files,
    get_tree,
    get_workspaces,
    keep_changes,
    open_existing_workspace,
    raise_workspace_error,
    read_file,
    reconnect,
    remove_workspace,
    reveal,
    revert_changes,
    search_files,
    select_active,
    write_file,
)
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.WorkspaceModel import (
    WorkspaceBrowseResponse,
    WorkspaceChangeActionResponse,
    WorkspaceChangeKeepRequest,
    WorkspaceChangeResponse,
    WorkspaceChangeRevertRequest,
    WorkspaceCreate,
    WorkspaceDirectoryCreateRequest,
    WorkspaceFileContent,
    WorkspaceFileEditRequest,
    WorkspaceFileEntry,
    WorkspaceFileWriteRequest,
    WorkspaceReconnect,
    WorkspaceResponse,
    WorkspaceIndexResponse,
    WorkspaceSemanticSearchResponse,
    WorkspaceSearchResponse,
    WorkspaceSelection,
    WorkspaceTreeEntry,
)
from services.WorkspaceService import (
    MAX_SEARCH_RESULTS,
    WorkspaceFileConflictError,
    WorkspaceFileError,
    WorkspaceFileNotFoundError,
    WorkspaceConflictError,
    WorkspaceNotFoundError,
    WorkspacePathError,
)
from services.WorkspaceIndexService import index_workspace, search_workspace
from providers.base import ProviderError


router = APIRouter(
    prefix="/workspaces",
    tags=["workspaces"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[WorkspaceResponse])
def list_endpoint(db: Session = Depends(get_db)) -> list[WorkspaceResponse]:
    return get_workspaces(db)


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_endpoint(
    payload: WorkspaceCreate, db: Session = Depends(get_db)
) -> WorkspaceResponse:
    try:
        return add_workspace(
            db,
            payload.name,
            payload.path,
            payload.description,
            payload.create_missing,
        )
    except (WorkspacePathError, WorkspaceConflictError) as error:
        raise_workspace_error(error)


@router.get("/browse", response_model=WorkspaceBrowseResponse)
def browse_endpoint(
    path: str = Query(default="", max_length=4096),
) -> dict[str, object]:
    try:
        return browse(path)
    except WorkspacePathError as error:
        raise_workspace_error(error)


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
        raise_workspace_error(error)


@router.post("/{workspace_id}/open", response_model=WorkspaceResponse)
def open_endpoint(
    workspace_id: str, db: Session = Depends(get_db)
) -> WorkspaceResponse:
    try:
        return open_existing_workspace(db, workspace_id)
    except (WorkspaceNotFoundError, WorkspacePathError) as error:
        raise_workspace_error(error)


@router.post("/{workspace_id}/reconnect", response_model=WorkspaceResponse)
def reconnect_endpoint(
    workspace_id: str,
    payload: WorkspaceReconnect,
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    try:
        return reconnect(db, workspace_id, payload.path)
    except (WorkspaceNotFoundError, WorkspaceConflictError, WorkspacePathError) as error:
        raise_workspace_error(error)


@router.post(
    "/{workspace_id}/reveal", status_code=status.HTTP_204_NO_CONTENT
)
def reveal_endpoint(
    workspace_id: str, db: Session = Depends(get_db)
) -> Response:
    try:
        reveal(db, workspace_id)
    except (WorkspaceNotFoundError, WorkspacePathError) as error:
        raise_workspace_error(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{workspace_id}/tree", response_model=list[WorkspaceTreeEntry])
def tree_endpoint(
    workspace_id: str,
    path: str = Query(default="", max_length=4096),
    db: Session = Depends(get_db),
) -> list[dict[str, str]]:
    try:
        return get_tree(db, workspace_id, path)
    except (WorkspaceNotFoundError, WorkspacePathError) as error:
        raise_workspace_error(error)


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
        raise_workspace_error(error)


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
        raise_workspace_error(error)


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
        raise_workspace_error(error)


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
        raise_workspace_error(error)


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
        raise_workspace_error(error)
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
        return create_directory(db, workspace_id, payload.path)
    except (
        WorkspaceNotFoundError,
        WorkspacePathError,
        WorkspaceFileConflictError,
        WorkspaceFileError,
    ) as error:
        raise_workspace_error(error)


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
        raise_workspace_error(error)


@router.post("/{workspace_id}/index", response_model=WorkspaceIndexResponse)
async def index_endpoint(
    workspace_id: str,
    model_id: str = Query(min_length=1, max_length=320),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    try:
        return await index_workspace(db, workspace_id, user.id, model_id)
    except (WorkspaceNotFoundError, WorkspacePathError, WorkspaceFileError) as error:
        raise_workspace_error(error)
    except ProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.get(
    "/{workspace_id}/semantic-search",
    response_model=WorkspaceSemanticSearchResponse,
)
async def semantic_search_endpoint(
    workspace_id: str,
    query: str = Query(min_length=1, max_length=4096),
    model_id: str = Query(min_length=1, max_length=320),
    limit: int = Query(default=5, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, list[dict[str, object]]]:
    try:
        results = await search_workspace(
            db, workspace_id, user.id, query, model_id, limit
        )
    except WorkspaceNotFoundError as error:
        raise_workspace_error(error)
    except WorkspaceFileError as error:
        raise_workspace_error(error)
    except ProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"results": results}


@router.get("/{workspace_id}/changes", response_model=list[WorkspaceChangeResponse])
def changes_endpoint(
    workspace_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    chat_id: str | None = Query(default=None, max_length=64),
    db: Session = Depends(get_db),
) -> list[WorkspaceChangeResponse]:
    try:
        return get_changes(db, workspace_id, limit, chat_id)
    except WorkspaceNotFoundError as error:
        raise_workspace_error(error)


@router.post(
    "/{workspace_id}/changes/revert",
    response_model=WorkspaceChangeActionResponse,
)
def revert_changes_endpoint(
    workspace_id: str,
    payload: WorkspaceChangeRevertRequest,
    db: Session = Depends(get_db),
) -> WorkspaceChangeActionResponse:
    try:
        updated = revert_changes(db, workspace_id, payload.chat_id, payload.path)
    except (
        WorkspaceNotFoundError,
        WorkspaceFileNotFoundError,
        WorkspacePathError,
        WorkspaceFileError,
    ) as error:
        raise_workspace_error(error)
    return WorkspaceChangeActionResponse(updated=updated)


@router.post(
    "/{workspace_id}/changes/keep",
    response_model=WorkspaceChangeActionResponse,
)
def keep_changes_endpoint(
    workspace_id: str,
    payload: WorkspaceChangeKeepRequest,
    db: Session = Depends(get_db),
) -> WorkspaceChangeActionResponse:
    try:
        updated = keep_changes(db, workspace_id, payload.chat_id)
    except (WorkspaceNotFoundError, WorkspacePathError) as error:
        raise_workspace_error(error)
    return WorkspaceChangeActionResponse(updated=updated)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_endpoint(workspace_id: str, db: Session = Depends(get_db)) -> Response:
    try:
        remove_workspace(db, workspace_id)
    except WorkspaceNotFoundError as error:
        raise_workspace_error(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
