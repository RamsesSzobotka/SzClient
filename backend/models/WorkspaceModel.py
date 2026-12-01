from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    path: str = Field(min_length=1, max_length=4096)
    description: str | None = None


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
