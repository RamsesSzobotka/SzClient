from typing import Any, NoReturn

from fastapi import HTTPException, status

from models.McpModel import (
    McpLocalServer,
    McpRemoteServer,
    parse_mcp_server,
    validate_server_name,
)
from services.McpConfigService import (
    McpConfigConflictError,
    McpConfigIOError,
    McpConfigNotFoundError,
    McpConfigValidationError,
    create_mcp_server as create_mcp_server_record,
    delete_mcp_server as delete_mcp_server_record,
    list_mcp_servers as list_mcp_server_records,
    update_mcp_server as update_mcp_server_record,
)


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


def list_mcp_servers() -> list[dict[str, Any]]:
    try:
        return list_mcp_server_records()
    except (McpConfigValidationError, McpConfigIOError) as error:
        _raise_mcp_error(error)


def create_mcp_server(name: str, data: dict[str, Any]) -> dict[str, Any]:
    server = _parse_server(name, data)
    try:
        return create_mcp_server_record(name, server)
    except (
        McpConfigConflictError,
        McpConfigIOError,
        McpConfigValidationError,
    ) as error:
        _raise_mcp_error(error)


def update_mcp_server(name: str, data: dict[str, Any]) -> dict[str, Any]:
    server = _parse_server(name, data)
    try:
        return update_mcp_server_record(name, server)
    except (
        McpConfigIOError,
        McpConfigNotFoundError,
        McpConfigValidationError,
    ) as error:
        _raise_mcp_error(error)


def delete_mcp_server(name: str) -> None:
    try:
        delete_mcp_server_record(name)
    except (
        McpConfigIOError,
        McpConfigNotFoundError,
        McpConfigValidationError,
    ) as error:
        _raise_mcp_error(error)
