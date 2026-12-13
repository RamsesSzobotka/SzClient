"""Cliente MCP: conexiones, catálogo y ejecución de herramientas.

Cada servidor habilitado corre en su propia tarea: los context managers del SDK
(transporte y sesión) se abren y se cierran siempre en la misma tarea, que es lo
que exige anyio. El resto de la aplicación habla con esa tarea por una cola.
"""

from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack, suppress
from dataclasses import dataclass, field
from datetime import timedelta
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import re
import time
from typing import Any

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult, TextContent, Tool

from core.config.settings import BACKEND_ROOT
from models.McpModel import McpLocalServer, McpRemoteServer, parse_mcp_server
from services import McpConfigService
from services.ToolCatalog import TOOLS


logger = logging.getLogger(__name__)

DEFAULT_TIMEOUTS = {"startup": 30000, "catalog": 30000, "execution": 600000}
RECONNECT_SECONDS = 30
HEALTH_SECONDS = 30
MAX_TOOL_NAME = 64
_ENV_REFERENCE = re.compile(r"\{env:([A-Za-z_][A-Za-z0-9_]*)\}")
_INVALID_NAME_CHAR = re.compile(r"[^A-Za-z0-9_-]")


class McpClientError(RuntimeError):
    pass


def resolve_env_references(value: str) -> str:
    return _ENV_REFERENCE.sub(lambda match: os.getenv(match.group(1), ""), value)


def missing_env_reference(values: dict[str, str]) -> str | None:
    """Devuelve la primera variable referenciada que falta o está vacía."""
    for value in values.values():
        for name in _ENV_REFERENCE.findall(value):
            if not os.getenv(name):
                return name
    return None


def exposed_tool_name(server: str, tool: str) -> str:
    base = _INVALID_NAME_CHAR.sub("_", f"{server}_{tool}")
    if len(base) <= MAX_TOOL_NAME:
        return base
    digest = sha256(base.encode("utf-8")).hexdigest()[:8]
    return f"{base[: MAX_TOOL_NAME - 9]}_{digest}"


@dataclass(frozen=True)
class McpTool:
    exposed_name: str
    server: str
    name: str
    description: str
    input_schema: dict[str, Any]

    def definition(self) -> dict[str, object]:
        return {
            "type": "function",
            "function": {
                "name": self.exposed_name,
                "description": self.description,
                "parameters": self.input_schema,
            },
        }


def _fingerprint(
    server: McpLocalServer | McpRemoteServer, timeouts: dict[str, int]
) -> str:
    data = {
        "server": server.model_dump(mode="json", exclude_none=True),
        "timeouts": timeouts,
    }
    return sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


def _server_timeouts(
    defaults: dict[str, int], server: McpLocalServer | McpRemoteServer
) -> dict[str, int]:
    timeouts = dict(defaults)
    if server.timeout is not None:
        for key, value in server.timeout.model_dump(exclude_none=True).items():
            timeouts[key] = value
    return timeouts


def _describe_error(error: BaseException) -> str:
    message = str(error).strip()
    if message:
        return message
    return error.__class__.__name__


def _serialize_result(result: CallToolResult) -> tuple[str, dict[str, object]]:
    content: list[object] = []
    for block in result.content:
        if isinstance(block, TextContent):
            content.append(block.text)
        else:
            content.append(block.model_dump(mode="json", exclude_none=True))
    payload: dict[str, object] = {"content": content}
    if result.structuredContent is not None:
        payload["structured"] = result.structuredContent
    status = "error" if result.isError else "completed"
    return status, payload


class _McpServerConnection:
    def __init__(
        self,
        name: str,
        server: McpLocalServer | McpRemoteServer,
        fingerprint: str,
        timeouts: dict[str, int],
    ) -> None:
        self.name = name
        self.server = server
        self.fingerprint = fingerprint
        self.timeouts = timeouts
        self.status = "connecting"
        self.error: str | None = None
        self.tools: list[McpTool] = []
        self.last_health = 0.0
        self.retry_at = 0.0
        self.task: asyncio.Task[None] | None = None
        self.queue: asyncio.Queue[
            tuple[str, Any, asyncio.Future[Any]]
        ] = asyncio.Queue()
        self.ready: asyncio.Future[None] | None = None
        self.session: ClientSession | None = None

    def start(self) -> None:
        self.status = "connecting"
        self.error = None
        self.tools = []
        self.ready = asyncio.get_running_loop().create_future()
        self.task = asyncio.get_running_loop().create_task(
            self._run(), name=f"mcp-{self.name}"
        )

    async def close(self) -> None:
        task = self.task
        if task is None or task.done():
            return
        if self.status == "connecting":
            task.cancel()
        else:
            future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
            self.queue.put_nowait(("close", None, future))
            with suppress(Exception, asyncio.TimeoutError):
                await asyncio.wait_for(future, 5)
            if not task.done():
                task.cancel()
        with suppress(asyncio.CancelledError, Exception):
            await task
        self.task = None
        self.session = None

    async def ping(self) -> None:
        await self._request("ping", None)

    async def call(self, name: str, arguments: dict[str, Any]) -> CallToolResult:
        return await self._request("call", (name, arguments))

    def mark_error(self, error: BaseException) -> None:
        if self.status == "error":
            return
        self.status = "error"
        self.error = _describe_error(error)
        self.tools = []
        self.retry_at = time.monotonic() + RECONNECT_SECONDS
        logger.warning("MCP server %s failed: %s", self.name, self.error)

    async def _request(self, operation: str, payload: Any) -> Any:
        if self.status != "connected" or self.task is None or self.task.done():
            raise McpClientError(f"El servidor MCP «{self.name}» no está conectado.")
        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self.queue.put_nowait((operation, payload, future))
        timeout = self._seconds("catalog" if operation == "ping" else "execution")
        return await asyncio.wait_for(future, timeout + 5)

    def _seconds(self, key: str) -> float:
        return self.timeouts[key] / 1000

    async def _run(self) -> None:
        try:
            async with AsyncExitStack() as stack:
                session = await self._connect(stack)
                self.session = session
                self.tools = await self._load_tools(session)
                self.status = "connected"
                self.error = None
                self.last_health = time.monotonic()
                self._resolve_ready()
                while True:
                    operation, payload, future = await self.queue.get()
                    if operation == "close":
                        if not future.done():
                            future.set_result(None)
                        return
                    try:
                        if operation == "ping":
                            await asyncio.wait_for(
                                session.send_ping(), self._seconds("catalog")
                            )
                            self.last_health = time.monotonic()
                            future.set_result(None)
                        else:
                            name, arguments = payload
                            future.set_result(
                                await session.call_tool(
                                    name,
                                    arguments,
                                    read_timeout_seconds=timedelta(
                                        milliseconds=self.timeouts["execution"]
                                    ),
                                )
                            )
                    except Exception as error:
                        if not future.done():
                            future.set_exception(error)
                        raise
        except asyncio.CancelledError:
            raise
        except Exception as error:
            self.mark_error(error)
        finally:
            self.session = None
            self._resolve_ready()

    def _resolve_ready(self) -> None:
        if self.ready is not None and not self.ready.done():
            self.ready.set_result(None)

    async def _connect(self, stack: AsyncExitStack) -> ClientSession:
        if isinstance(self.server, McpRemoteServer):
            missing = missing_env_reference(self.server.headers)
            if missing is not None:
                raise McpClientError(f"Falta la variable {missing} en backend/.env.")

        async with asyncio.timeout(self._seconds("startup")):
            if isinstance(self.server, McpLocalServer):
                environment = {
                    key: resolve_env_references(value)
                    for key, value in self.server.environment.items()
                }
                params = StdioServerParameters(
                    command=self.server.command[0],
                    args=self.server.command[1:],
                    env=environment or None,
                    cwd=self._working_directory(),
                )
                read, write = await stack.enter_async_context(stdio_client(params))
            else:
                headers = {
                    key: resolve_env_references(value)
                    for key, value in self.server.headers.items()
                }
                http_client = await stack.enter_async_context(
                    httpx.AsyncClient(
                        headers=headers,
                        timeout=httpx.Timeout(
                            self._seconds("startup"),
                            read=self._seconds("execution"),
                        ),
                    )
                )
                read, write, _ = await stack.enter_async_context(
                    streamable_http_client(self.server.url, http_client=http_client)
                )
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            return session

    def _working_directory(self) -> Path | None:
        if not isinstance(self.server, McpLocalServer) or not self.server.cwd:
            return None
        path = Path(self.server.cwd)
        return path if path.is_absolute() else (BACKEND_ROOT / path)

    async def _load_tools(self, session: ClientSession) -> list[McpTool]:
        tools: list[McpTool] = []
        cursor: str | None = None
        async with asyncio.timeout(self._seconds("catalog")):
            while True:
                result = await session.list_tools(cursor=cursor)
                tools.extend(self._adapt_tool(tool) for tool in result.tools)
                cursor = result.nextCursor
                if not cursor:
                    return tools

    def _adapt_tool(self, tool: Tool) -> McpTool:
        return McpTool(
            exposed_name=exposed_tool_name(self.name, tool.name),
            server=self.name,
            name=tool.name,
            description=tool.description or tool.name,
            input_schema=dict(tool.inputSchema),
        )


async def probe_mcp_server(
    name: str, server: McpLocalServer | McpRemoteServer
) -> dict[str, object]:
    """Conecta una definición sin registrarla y devuelve su catálogo."""
    connection = _McpServerConnection(
        name, server, "probe", _server_timeouts(DEFAULT_TIMEOUTS, server)
    )
    connection.start()
    try:
        assert connection.ready is not None
        await connection.ready
        if connection.status != "connected":
            return {"ok": False, "error": connection.error, "tools": []}
        return {
            "ok": True,
            "error": None,
            "tools": [tool.exposed_name for tool in connection.tools],
        }
    finally:
        await connection.close()


@dataclass
class _ServerState:
    name: str
    status: str = "disabled"
    error: str | None = None
    tools: list[McpTool] = field(default_factory=list)


class McpConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, _McpServerConnection] = {}
        self._disabled: dict[str, _ServerState] = {}
        self._lock: asyncio.Lock | None = None

    async def start(self) -> None:
        self._lock = asyncio.Lock()
        await self.reconcile(force=True)

    async def stop(self) -> None:
        lock = self._lock
        if lock is not None:
            async with lock:
                connections = list(self._connections.values())
                self._connections.clear()
                self._disabled.clear()
        else:
            connections = list(self._connections.values())
            self._connections.clear()
        await asyncio.gather(
            *(connection.close() for connection in connections),
            return_exceptions=True,
        )

    async def reconcile(self, force: bool = False) -> None:
        lock = self._ensure_lock()
        async with lock:
            try:
                definitions = McpConfigService.list_mcp_servers()
                timeouts = self._timeouts()
            except (McpConfigService.McpConfigError, ValueError, KeyError) as error:
                logger.warning("Could not reload MCP configuration: %s", error)
                return

            desired: dict[
                str, tuple[McpLocalServer | McpRemoteServer, str, dict[str, int]]
            ] = {}
            for item in definitions:
                server = parse_mcp_server(item["server"])
                server_timeouts = _server_timeouts(timeouts, server)
                desired[item["name"]] = (
                    server,
                    _fingerprint(server, server_timeouts),
                    server_timeouts,
                )

            for name in list(self._connections):
                if name not in desired or desired[name][0].disabled:
                    await self._connections[name].close()
                    del self._connections[name]
            for name in list(self._disabled):
                if name not in desired or not desired[name][0].disabled:
                    del self._disabled[name]

            now = time.monotonic()
            started: list[asyncio.Future[None]] = []
            for name, (server, fingerprint, server_timeouts) in desired.items():
                if server.disabled:
                    self._disabled[name] = _ServerState(name=name, status="disabled")
                    continue
                connection = self._connections.get(name)
                if connection is not None and connection.fingerprint != fingerprint:
                    await connection.close()
                    connection = None
                if connection is None:
                    connection = _McpServerConnection(
                        name, server, fingerprint, server_timeouts
                    )
                    self._connections[name] = connection
                    connection.start()
                elif connection.status == "error" and (
                    force or now >= connection.retry_at
                ):
                    await connection.close()
                    connection.start()
                if connection.status == "connecting" and connection.ready is not None:
                    started.append(connection.ready)

            if started:
                await asyncio.gather(*started, return_exceptions=True)
            await self._check_health(now)

    def state(self, name: str) -> dict[str, object]:
        if name in self._disabled:
            return self._state_payload(self._disabled[name])
        connection = self._connections.get(name)
        if connection is None:
            return {"status": "error", "error": "El servidor no está conectado.", "tools": []}
        return self._state_payload(
            _ServerState(
                name=connection.name,
                status=connection.status,
                error=connection.error,
                tools=connection.tools,
            )
        )

    async def tool_definitions(
        self, allowed_servers: list[str] | None
    ) -> list[dict[str, object]]:
        await self.reconcile()
        return [tool.definition() for tool in self._permitted_tools(allowed_servers)]

    async def call_tool(
        self, allowed_servers: list[str] | None, name: str, arguments: dict[str, Any]
    ) -> tuple[str, dict[str, object]]:
        await self.reconcile()
        tool = next(
            (
                tool
                for tool in self._permitted_tools(allowed_servers)
                if tool.exposed_name == name
            ),
            None,
        )
        if tool is None:
            raise McpClientError("La herramienta MCP no está disponible.")
        connection = self._connections[tool.server]
        try:
            result = await connection.call(tool.name, arguments)
        except Exception as error:
            connection.mark_error(error)
            raise McpClientError(
                f"El servidor MCP «{connection.name}» dejó de responder: "
                f"{_describe_error(error)}"
            ) from error
        return _serialize_result(result)

    def _permitted_tools(self, allowed_servers: list[str] | None) -> list[McpTool]:
        used = set(TOOLS)
        tools: list[McpTool] = []
        for connection in self._connections.values():
            if connection.status != "connected":
                continue
            if not self._allows(allowed_servers, connection.name):
                continue
            for tool in connection.tools:
                if tool.exposed_name in used:
                    logger.warning(
                        "Skipping MCP tool %s from %s: name already in use",
                        tool.name,
                        connection.name,
                    )
                    continue
                used.add(tool.exposed_name)
                tools.append(tool)
        return tools

    def _allows(self, allowed_servers: list[str] | None, name: str) -> bool:
        if not allowed_servers:
            return False
        return "*" in allowed_servers or name in allowed_servers

    async def _check_health(self, now: float) -> None:
        due = [
            connection
            for connection in self._connections.values()
            if connection.status == "connected"
            and now - connection.last_health >= HEALTH_SECONDS
        ]
        if not due:
            return

        async def ping(connection: _McpServerConnection) -> None:
            try:
                await connection.ping()
            except Exception as error:
                connection.mark_error(error)

        await asyncio.gather(*(ping(connection) for connection in due))

    def _ensure_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def _timeouts(self) -> dict[str, int]:
        timeouts = dict(DEFAULT_TIMEOUTS)
        for key, value in McpConfigService.get_mcp_timeouts().items():
            if key in timeouts and isinstance(value, int):
                timeouts[key] = value
        return timeouts

    @staticmethod
    def _state_payload(state: _ServerState) -> dict[str, object]:
        return {
            "name": state.name,
            "status": state.status,
            "error": state.error,
            "tools": [
                {"name": tool.exposed_name, "description": tool.description}
                for tool in state.tools
            ],
        }


mcp_manager = McpConnectionManager()
