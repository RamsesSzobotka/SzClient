from typing import Any

from fastapi import APIRouter, Body, Depends, Path, Response, status

from controllers.McpController import (
    create_mcp_server,
    delete_mcp_server,
    list_mcp_servers,
    test_mcp_server,
    update_mcp_server,
)
from core.db.models import User
from core.security.auth import get_current_user
from models.McpModel import (
    McpServerResponse,
    McpServerTestRequest,
    McpServerTestResponse,
    McpServerUpdateRequest,
    McpServerUpsertRequest,
)

_SERVER_NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"
router = APIRouter(prefix="/mcp/servers", tags=["mcp"])


@router.get("", response_model=list[McpServerResponse])
async def list_mcp_servers_endpoint(
    _user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return await list_mcp_servers()


@router.post(
    "",
    response_model=McpServerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_mcp_server_endpoint(
    payload: McpServerUpsertRequest,
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return await create_mcp_server(payload.name, payload.server)


@router.post("/test", response_model=McpServerTestResponse)
async def test_mcp_server_endpoint(
    payload: McpServerTestRequest,
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return await test_mcp_server(payload.name, payload.server)


@router.put("/{name}", response_model=McpServerResponse)
async def update_mcp_server_endpoint(
    name: str = Path(pattern=_SERVER_NAME_PATTERN),
    payload: McpServerUpdateRequest = Body(...),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return await update_mcp_server(name, payload.server)


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mcp_server_endpoint(
    name: str = Path(pattern=_SERVER_NAME_PATTERN),
    _user: User = Depends(get_current_user),
) -> Response:
    await delete_mcp_server(name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
