from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    path: str = Field(min_length=1, max_length=4096)
    description: str | None = None
    create_missing: bool = False


class WorkspaceBrowseEntry(BaseModel):
    name: str
    path: str


class WorkspaceBrowseResponse(BaseModel):
    path: str
    parent: str | None
    roots: list[WorkspaceBrowseEntry]
    directories: list[WorkspaceBrowseEntry]


class WorkspaceReconnect(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


class WorkspaceSelection(BaseModel):
    workspace_id: str | None


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None
    path: str
    available: bool
    created_at: datetime
    updated_at: datetime
    last_opened_at: datetime | None


class WorkspaceTreeEntry(BaseModel):
    name: str
    path: str
    type: Literal["directory", "file", "symlink"]


class WorkspaceFileEntry(BaseModel):
    name: str
    path: str
    type: Literal["directory", "file"]


class WorkspaceFileContent(BaseModel):
    path: str
    content: str


class WorkspaceFileWriteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=4096)
    content: str = Field(max_length=1_000_000)


class WorkspaceFileEditRequest(BaseModel):
    path: str = Field(min_length=1, max_length=4096)
    old_text: str = Field(min_length=1, max_length=1_000_000)
    new_text: str = Field(max_length=1_000_000)


class WorkspaceDirectoryCreateRequest(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


class WorkspaceSearchResult(BaseModel):
    path: str
    match_type: Literal["name", "content"]
    line_number: int | None
    line: str | None


class WorkspaceSearchResponse(BaseModel):
    results: list[WorkspaceSearchResult]
    truncated: bool


class WorkspaceIndexResponse(BaseModel):
    files_indexed: int
    files_unchanged: int
    files_skipped: int
    files_removed: int
    chunks_indexed: int


class WorkspaceSemanticSearchResult(BaseModel):
    path: str
    source: Literal["workspace", "global", "memory"]
    content: str
    distance: float


class WorkspaceSemanticSearchResponse(BaseModel):
    results: list[WorkspaceSemanticSearchResult]


class WorkspaceChangeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: str
    chat_id: str | None
    path: str
    action: str
    diff: str | None
    created_at: datetime


class WorkspaceChangeRevertRequest(BaseModel):
    chat_id: str = Field(min_length=1, max_length=64)
    path: str | None = Field(default=None, max_length=4096)


class WorkspaceChangeKeepRequest(BaseModel):
    chat_id: str = Field(min_length=1, max_length=64)


class WorkspaceChangeActionResponse(BaseModel):
    updated: int
