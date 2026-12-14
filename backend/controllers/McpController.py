from typing import Any, NoReturn

from fastapi import HTTPException, status

from models.McpModel import (
    McpLocalServer,
    McpRemoteServer,
    parse_mcp_server,
    validate_server_name,
)
from services.McpClientService import mcp_manager, probe_mcp_server
from services.McpConfigService import (
    McpConfigConflictError,
    McpConfigIOError,
    McpConfigNotFoundError,
    McpConfigValidationError,
)
from services.McpConfigService import create_mcp_server as create_mcp_server_record
from services.McpConfigService import delete_mcp_server as delete_mcp_server_record
from services.McpConfigService import list_mcp_servers as list_mcp_server_records
from services.McpConfigService import update_mcp_server as update_mcp_server_record


def _raise_mcp_error(error: Exception) -> NoReturn:
    if isinstance(error, McpConfigNotFoundError):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, McpConfigConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from error
    if isinstance(error, (McpConfigValidationError, ValueError)):
        raise HTTPException(status_code=422, detail=str(error)) from error
    if isinstance(error, McpConfigIOError):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
    raise error


def _parse_server(
    name: str, data: dict[str, Any]
) -> McpLocalServer | McpRemoteServer:
    try:
        validate_server_name(name)
        return parse_mcp_server(data)
    except ValueError as error:
        _raise_mcp_error(error)


def _with_state(record: dict[str, Any]) -> dict[str, Any]:
    return {**record, **mcp_manager.state(record["name"])}


async def list_mcp_servers() -> list[dict[str, Any]]:
    await mcp_manager.reconcile()
    try:
        return [_with_state(record) for record in list_mcp_server_records()]
    except (McpConfigValidationError, McpConfigIOError) as error:
        _raise_mcp_error(error)


async def create_mcp_server(name: str, data: dict[str, Any]) -> dict[str, Any]:
    server = _parse_server(name, data)
    try:
        record = create_mcp_server_record(name, server)
    except (
        McpConfigConflictError,
        McpConfigIOError,
        McpConfigValidationError,
    ) as error:
        _raise_mcp_error(error)
    await mcp_manager.reconcile()
    return _with_state(record)


async def test_mcp_server(name: str, data: dict[str, Any]) -> dict[str, Any]:
    server = _parse_server(name, data)
    return await probe_mcp_server(name, server)


async def update_mcp_server(name: str, data: dict[str, Any]) -> dict[str, Any]:
    server = _parse_server(name, data)
    try:
        record = update_mcp_server_record(name, server)
    except (
        McpConfigIOError,
        McpConfigNotFoundError,
        McpConfigValidationError,
    ) as error:
        _raise_mcp_error(error)
    await mcp_manager.reconcile()
    return _with_state(record)


async def delete_mcp_server(name: str) -> None:
    try:
        delete_mcp_server_record(name)
    except (
        McpConfigIOError,
        McpConfigNotFoundError,
        McpConfigValidationError,
    ) as error:
        _raise_mcp_error(error)
    await mcp_manager.reconcile()
