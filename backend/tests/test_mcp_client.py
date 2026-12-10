import asyncio
import json
from pathlib import Path
import sys
import threading
import time

import pytest
import uvicorn
from mcp.server.fastmcp import FastMCP

from models.McpModel import parse_mcp_server
from providers.base import ProviderToolCall
from services import McpClientService, McpConfigService
from services.ChatService import _execute_agent_tool
from services.McpClientService import (
    McpClientError,
    McpConnectionManager,
    exposed_tool_name,
    resolve_env_references,
)
from services.McpConfigService import McpConfigStore


SERVER_SCRIPT = "tests/fixtures/mcp_test_server.py"


@pytest.fixture
def mcp_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> McpConfigStore:
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"mcp": {"servers": {}}}), encoding="utf-8")
    store = McpConfigStore(config_path)
    monkeypatch.setattr(McpConfigService, "mcp_config_store", store)
    return store


def _add_local(store: McpConfigStore, name: str = "local-test", **overrides) -> None:
    definition = {
        "type": "local",
        "command": [sys.executable, SERVER_SCRIPT],
        **overrides,
    }
    store.create_server(name, parse_mcp_server(definition))


def test_exposed_tool_name_sanitizes_and_truncates() -> None:
    assert exposed_tool_name("filesystem", "read_file") == "filesystem_read_file"
    assert exposed_tool_name("my server", "read/file") == "my_server_read_file"
    long_name = exposed_tool_name("server", "x" * 80)
    assert len(long_name) <= 64
    assert long_name == exposed_tool_name("server", "x" * 80)


def test_env_references_are_resolved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_TOKEN", "secret")
    assert resolve_env_references("Bearer {env:MCP_TOKEN}") == "Bearer secret"
    assert resolve_env_references("{env:MISSING}") == ""


def test_local_server_exposes_tools_and_obeys_permissions(mcp_store: McpConfigStore) -> None:
    _add_local(mcp_store)

    async def run() -> None:
        manager = McpConnectionManager()
        await manager.start()
        try:
            state = manager.state("local-test")
            assert state["status"] == "connected", state
            assert [tool["name"] for tool in state["tools"]] == [
                "local-test_echo",
                "local-test_crash",
            ]

            empty = await manager.tool_definitions([])
            other = await manager.tool_definitions(["other-server"])
            assert empty == []
            assert other == []

            definitions = await manager.tool_definitions(["local-test"])
            names = [item["function"]["name"] for item in definitions]
            assert "local-test_echo" in names

            wildcard = await manager.tool_definitions(["*"])
            assert len(wildcard) == len(definitions)

            status, result = await manager.call_tool(
                ["local-test"], "local-test_echo", {"text": "hola"}
            )
            assert status == "completed"
            assert result["content"] == ["hola"]

            with pytest.raises(McpClientError):
                await manager.call_tool(
                    ["other-server"], "local-test_echo", {"text": "hola"}
                )
        finally:
            await manager.stop()

    asyncio.run(run())


def test_disabled_server_is_not_connected(mcp_store: McpConfigStore) -> None:
    _add_local(mcp_store, disabled=True)

    async def run() -> None:
        manager = McpConnectionManager()
        await manager.start()
        try:
            state = manager.state("local-test")
            assert state["status"] == "disabled"
            assert state["tools"] == []
            assert await manager.tool_definitions(["*"]) == []
        finally:
            await manager.stop()

    asyncio.run(run())


def test_removed_server_loses_its_tools(mcp_store: McpConfigStore) -> None:
    _add_local(mcp_store)

    async def run() -> None:
        manager = McpConnectionManager()
        await manager.start()
        try:
            assert manager.state("local-test")["status"] == "connected"
            mcp_store.delete_server("local-test")
            await manager.reconcile()
            assert manager.state("local-test")["status"] == "error"
            assert await manager.tool_definitions(["*"]) == []
        finally:
            await manager.stop()

    asyncio.run(run())


def test_crashed_server_is_reported_and_tools_are_removed(
    mcp_store: McpConfigStore,
) -> None:
    _add_local(mcp_store, timeout={"execution": 3000})

    async def run() -> None:
        manager = McpConnectionManager()
        await manager.start()
        try:
            with pytest.raises(McpClientError):
                await manager.call_tool(["local-test"], "local-test_crash", {})
            state = manager.state("local-test")
            assert state["status"] == "error"
            assert state["error"]
            assert state["tools"] == []
            assert await manager.tool_definitions(["*"]) == []
        finally:
            await manager.stop()

    asyncio.run(run())


@pytest.fixture
def remote_mcp_url() -> str:
    app = FastMCP("remote-test", json_response=True)

    @app.tool()
    def echo(text: str) -> str:
        """Devuelve el texto recibido."""
        return text

    server = uvicorn.Server(
        uvicorn.Config(
            app.streamable_http_app(),
            host="127.0.0.1",
            port=0,
            log_level="warning",
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.01)
    assert server.started, "El servidor MCP remoto no arrancó"
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_remote_server_connects_and_calls_tools(
    mcp_store: McpConfigStore, remote_mcp_url: str
) -> None:
    mcp_store.create_server(
        "remote-test",
        parse_mcp_server({"type": "remote", "url": remote_mcp_url}),
    )

    async def run() -> None:
        manager = McpConnectionManager()
        await manager.start()
        try:
            state = manager.state("remote-test")
            assert state["status"] == "connected", state
            assert [tool["name"] for tool in state["tools"]] == ["remote-test_echo"]

            status, result = await manager.call_tool(
                ["remote-test"], "remote-test_echo", {"text": "remoto"}
            )
            assert status == "completed"
            assert result["content"] == ["remoto"]
        finally:
            await manager.stop()

    asyncio.run(run())


def test_chat_dispatch_invokes_mcp_tool_with_agent_permissions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeManager:
        async def call_tool(self, allowed, name, arguments):
            assert allowed == ["local-test"]
            return "completed", {"content": [f"{name}:{arguments['text']}"]}

    monkeypatch.setattr(McpClientService, "mcp_manager", FakeManager())

    async def run() -> None:
        outcome: dict[str, object] = {}
        tool_call = ProviderToolCall(
            id="call-1", name="local-test_echo", arguments='{"text": "hola"}'
        )
        generator = _execute_agent_tool(
            db=None,
            user=None,
            chat=None,
            agent=None,
            run=None,
            tool_call=tool_call,
            arguments={"text": "hola"},
            provider=None,
            model="model",
            model_id="model",
            num_ctx=None,
            think=None,
            is_disconnected=None,
            delegation_state={"rounds": 0},
            outcome=outcome,
            mcp_tools={"local-test_echo"},
            allowed_mcp=["local-test"],
        )
        async for _ in generator:
            pass
        assert outcome["status"] == "completed"
        assert outcome["result"] == {"content": ["local-test_echo:hola"]}

    asyncio.run(run())
