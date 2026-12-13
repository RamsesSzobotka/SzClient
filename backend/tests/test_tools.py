from pathlib import Path

import pytest

from Main import app
from core.db.models import Chat
from providers.base import ProviderToolCall
from services import AgentRunService
from services.AgentRunService import provider_tool_definitions
from services.ToolCatalog import TOOLS
from services.WorkspaceService import WorkspacePathError


def _register(client) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": "tools-user",
            "email": "tools-user@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201


def _chat(client, tmp_path: Path, *, with_workspace: bool = True) -> tuple[str, Path]:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    workspace_id = None
    if with_workspace:
        workspace = client.post(
            "/workspaces", json={"name": "Project", "path": str(root)}
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
    chat = client.post(
        "/chats", json={"title": "Herramientas", "workspace_id": workspace_id}
    )
    assert chat.status_code == 201
    return chat.json()["id"], root


def _call(client, chat_id: str, name: str, arguments: dict[str, object]):
    with app.state.testing_session() as db:
        chat = db.get(Chat, chat_id)
        assert chat is not None
        return AgentRunService.execute_read_or_workspace_tool(
            db,
            chat,
            None,
            ProviderToolCall(id="call-1", name=name, arguments="{}"),
            arguments,
        )


def test_catalog_marks_destructive_and_agent_management_tools() -> None:
    assert {
        name for name, spec in TOOLS.items() if spec.requires_approval
    } == {
        "delete_file",
        "run_command",
        "create_agent",
        "update_agent",
        "delete_agent",
    }
    assert {
        name for name, spec in TOOLS.items() if spec.agent_management
    } == {
        "propose_agent",
        "create_agent",
        "update_agent",
        "delete_agent",
    }
    assert {name for name, spec in TOOLS.items() if spec.agent_delegation} == {
        "delegate_task"
    }
    assert all(spec.parameters["type"] == "object" for spec in TOOLS.values())


def test_provider_tool_definitions_only_expose_granted_and_mcp_tools() -> None:
    mcp_tools = [
        {
            "type": "function",
            "function": {
                "name": "remote_echo",
                "description": "Echo.",
                "parameters": {"type": "object"},
            },
        }
    ]

    definitions = provider_tool_definitions(
        ["read_file", "not_a_registered_tool"], mcp_tools
    )

    assert [item["function"]["name"] for item in definitions] == [
        "read_file",
        "remote_echo",
    ]


def test_file_tools_reject_paths_outside_the_workspace(
    client, tmp_path: Path
) -> None:
    chat_id, root = _chat(client, tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secreto", encoding="utf-8")
    (root / ".env").write_text("API_KEY=secret", encoding="utf-8")

    attempts = [
        ("read_file", {"path": "../outside/secret.txt"}),
        ("read_file", {"path": str(outside / "secret.txt")}),
        ("read_file", {"path": ".env"}),
        ("write_file", {"path": "../outside/escaped.txt", "content": "x"}),
        ("list_files", {"path": "../outside"}),
        ("create_directory", {"path": "../outside/new"}),
    ]
    for name, arguments in attempts:
        with pytest.raises(WorkspacePathError):
            _call(client, chat_id, name, arguments)

    assert (outside / "secret.txt").read_text(encoding="utf-8") == "secreto"
    assert not (outside / "escaped.txt").exists()
    assert not (outside / "new").exists()


def test_workspace_tools_fail_closed_without_a_workspace(client, tmp_path: Path) -> None:
    chat_id, _ = _chat(client, tmp_path, with_workspace=False)

    with pytest.raises(AgentRunService.AgentRunValidationError, match="workspace"):
        _call(client, chat_id, "read_file", {"path": "notes.txt"})


def test_file_and_search_tools_operate_inside_the_workspace(
    client, tmp_path: Path
) -> None:
    chat_id, root = _chat(client, tmp_path)
    assert _call(client, chat_id, "create_directory", {"path": "src"}) == {
        "path": "src"
    }

    written = _call(
        client,
        chat_id,
        "write_file",
        {"path": "src/main.py", "content": "hola mundo\n"},
    )
    assert written == {"path": "src/main.py", "content": "hola mundo\n"}
    assert (root / "src" / "main.py").read_text(encoding="utf-8") == "hola mundo\n"

    assert _call(client, chat_id, "read_file", {"path": "src/main.py"}) == {
        "path": "src/main.py",
        "content": "hola mundo\n",
    }

    edited = _call(
        client,
        chat_id,
        "edit_file",
        {"path": "src/main.py", "old_text": "mundo", "new_text": "SzClient"},
    )
    assert edited["content"] == "hola SzClient\n"
    assert (root / "src" / "main.py").read_text(encoding="utf-8") == "hola SzClient\n"

    assert _call(client, chat_id, "list_files", {"path": "src"}) == [
        {"name": "main.py", "path": "src/main.py", "type": "file"}
    ]

    by_name = _call(client, chat_id, "search_files", {"query": "MAIN.PY", "limit": 5})
    assert [result["path"] for result in by_name["results"]] == ["src/main.py"]
    assert by_name["results"][0]["match_type"] == "name"
    assert by_name["truncated"] is False

    by_content = _call(
        client, chat_id, "search_in_files", {"query": "szclient", "limit": 5}
    )
    assert by_content["results"] == [
        {
            "path": "src/main.py",
            "match_type": "content",
            "line_number": 1,
            "line": "hola SzClient",
        }
    ]

    assert _call(client, chat_id, "create_directory", {"path": "docs"}) == {
        "path": "docs"
    }
    assert (root / "docs").is_dir()
