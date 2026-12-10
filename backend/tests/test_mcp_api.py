import json
from pathlib import Path
import sys

import pytest

from services import McpConfigService
from services.McpConfigService import McpConfigStore


@pytest.fixture
def mcp_config_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "mcp": {"timeout": {"startup": 1000}, "servers": {}},
                "indexing": {"exclude_directories": [".git"]},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        McpConfigService, "mcp_config_store", McpConfigStore(config_path)
    )
    return config_path


def _register(client) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": "mcp-user",
            "email": "mcp-user@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201


def test_mcp_servers_require_authentication_and_support_crud(
    client, mcp_config_path: Path
) -> None:
    assert client.get("/mcp/servers").status_code == 401
    _register(client)

    created = client.post(
        "/mcp/servers",
        json={
            "name": "local-test",
            "server": {
                "type": "local",
                "command": [sys.executable, "tests/fixtures/mcp_test_server.py"],
            },
        },
    )
    assert created.status_code == 201
    assert created.json()["server"]["disabled"] is False
    assert created.json()["status"] == "connected"
    assert created.json()["tools"][0]["name"] == "local-test_echo"

    duplicate = client.post(
        "/mcp/servers",
        json={
            "name": "local-test",
            "server": {
                "type": "local",
                "command": ["python", "other.py"],
            },
        },
    )
    assert duplicate.status_code == 409

    updated = client.put(
        "/mcp/servers/local-test",
        json={
            "server": {
                "type": "remote",
                "url": "https://mcp.example.test/mcp",
                "disabled": True,
            }
        },
    )
    assert updated.status_code == 200
    assert updated.json()["server"]["type"] == "remote"
    assert updated.json()["status"] == "disabled"
    assert updated.json()["tools"] == []

    stored = json.loads(mcp_config_path.read_text(encoding="utf-8"))
    assert stored["mcp"]["timeout"] == {"startup": 1000}
    assert stored["indexing"] == {"exclude_directories": [".git"]}
    assert stored["mcp"]["servers"]["local-test"]["disabled"] is True

    deleted = client.delete("/mcp/servers/local-test")
    assert deleted.status_code == 204
    assert client.get("/mcp/servers").json() == []


def test_mcp_api_only_returns_secret_references_and_rejects_plain_secrets(
    client, mcp_config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client)
    secret = "never-return-this-secret"
    monkeypatch.setenv("MCP_TEST_TOKEN", secret)
    config = {
        "type": "remote",
        "url": "https://mcp.example.test/mcp",
        "headers": {"Authorization": "Bearer {env:MCP_TEST_TOKEN}"},
    }

    created = client.post(
        "/mcp/servers", json={"name": "remote-test", "server": config}
    )
    assert created.status_code == 201
    assert "{env:MCP_TEST_TOKEN}" in created.text
    assert secret not in created.text
    assert secret not in mcp_config_path.read_text(encoding="utf-8")

    rejected = client.put(
        "/mcp/servers/remote-test",
        json={
            "server": {
                **config,
                "headers": {"Authorization": f"Bearer {secret}"},
            }
        },
    )
    assert rejected.status_code == 422
    assert secret not in rejected.text
    stored = json.loads(mcp_config_path.read_text(encoding="utf-8"))
    assert (
        stored["mcp"]["servers"]["remote-test"]["headers"]["Authorization"]
        == "Bearer {env:MCP_TEST_TOKEN}"
    )


def test_invalid_external_json_is_reported_without_overwriting_file(
    client, mcp_config_path: Path
) -> None:
    _register(client)
    invalid_json = b'{"mcp":'
    mcp_config_path.write_bytes(invalid_json)

    listed = client.get("/mcp/servers")
    assert listed.status_code == 422
    assert "JSON válido" in listed.text

    rejected = client.post(
        "/mcp/servers",
        json={
            "name": "valid",
            "server": {"type": "local", "command": ["python", "server.py"]},
        },
    )
    assert rejected.status_code == 422
    assert mcp_config_path.read_bytes() == invalid_json


def test_mcp_api_reloads_valid_external_changes(
    client, mcp_config_path: Path
) -> None:
    _register(client)
    assert client.get("/mcp/servers").json() == []
    mcp_config_path.write_text(
        json.dumps(
            {
                "mcp": {
                    "servers": {
                        "external": {
                            "type": "remote",
                            "url": "https://mcp.example.test/mcp",
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    response = client.get("/mcp/servers")

    assert response.status_code == 200
    assert response.json()[0]["name"] == "external"

def test_agent_permissions_include_and_validate_mcp_servers(
    client, mcp_config_path: Path
) -> None:
    _register(client)
    server = client.post(
        "/mcp/servers",
        json={
            "name": "local-test",
            "server": {
                "type": "local",
                "command": [sys.executable, "tests/fixtures/mcp_test_server.py"],
                "disabled": True,
            },
        },
    )
    assert server.status_code == 201

    agent = client.post(
        "/agents",
        json={
            "name": "Lector MCP",
            "description": "Consulta el servidor MCP",
            "specialty": None,
            "system_prompt": "Read from MCP.",
            "allowed_tools": [],
            "allowed_mcp": ["local-test"],
            "agent_type": "specialized",
            "enabled": True,
        },
    )
    assert agent.status_code == 201, agent.text
    agent_id = agent.json()["id"]

    permissions = client.get("/agent-permissions")
    assert permissions.status_code == 200
    assert [item["name"] for item in permissions.json()["mcp_servers"]] == [
        "local-test"
    ]

    updated = client.put(
        f"/agents/{agent_id}/permissions",
        json={"allowed_tools": [], "allowed_mcp": ["local-test"]},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["allowed_mcp"] == ["local-test"]
    assert body["added_mcp"] == []
    assert body["removed_mcp"] == []

    unknown = client.put(
        f"/agents/{agent_id}/permissions",
        json={"allowed_tools": [], "allowed_mcp": ["missing"]},
    )
    assert unknown.status_code == 422

    wildcard = client.put(
        f"/agents/{agent_id}/permissions",
        json={"allowed_tools": [], "allowed_mcp": ["*"]},
    )
    assert wildcard.status_code == 422
