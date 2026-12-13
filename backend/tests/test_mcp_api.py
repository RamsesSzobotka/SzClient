import json
import os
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
        McpConfigService,
        "mcp_config_store",
        McpConfigStore(config_path),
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


def test_mcp_api_stores_literal_headers_in_config(
    client,
    mcp_config_path: Path,
) -> None:
    _register(client)
    secret = "Bearer literal-secret-value"

    created = client.post(
        "/mcp/servers",
        json={
            "name": "remote-test",
            "server": {
                "type": "remote",
                "url": "https://mcp.example.test/mcp",
                "disabled": True,
                "headers": {"Authorization": secret},
            },
        },
    )

    assert created.status_code == 201
    # El secreto se guarda literalmente en config.json (el archivo es local, gitignoreado)
    stored_text = mcp_config_path.read_text(encoding="utf-8")
    assert secret in stored_text
    stored = json.loads(stored_text)["mcp"]["servers"]["remote-test"]
    assert stored["headers"] == {"Authorization": secret}
    # No se crea .env
    assert not (mcp_config_path.parent / ".env").exists()


def test_mcp_api_update_replaces_literal_header(
    client,
    mcp_config_path: Path,
) -> None:
    _register(client)
    base = {
        "type": "remote",
        "url": "https://mcp.example.test/mcp",
        "disabled": True,
    }

    created = client.post(
        "/mcp/servers",
        json={
            "name": "remote-test",
            "server": {**base, "headers": {"Authorization": "Bearer viejo"}},
        },
    )
    assert created.status_code == 201

    updated = client.put(
        "/mcp/servers/remote-test",
        json={
            "server": {**base, "headers": {"Authorization": "Bearer nuevo"}}
        },
    )

    assert updated.status_code == 200
    assert "Bearer nuevo" in updated.text
    assert "Bearer viejo" not in updated.text
    stored = json.loads(mcp_config_path.read_text(encoding="utf-8"))
    assert (
        stored["mcp"]["servers"]["remote-test"]["headers"]["Authorization"]
        == "Bearer nuevo"
    )


def test_mcp_api_keeps_non_sensitive_headers_literal(
    client,
    mcp_config_path: Path,
) -> None:
    _register(client)

    created = client.post(
        "/mcp/servers",
        json={
            "name": "remote-test",
            "server": {
                "type": "remote",
                "url": "https://mcp.example.test/mcp",
                "disabled": True,
                "headers": {"X-Trace": "trace-123"},
            },
        },
    )

    assert created.status_code == 201
    stored = json.loads(mcp_config_path.read_text(encoding="utf-8"))
    assert (
        stored["mcp"]["servers"]["remote-test"]["headers"]["X-Trace"]
        == "trace-123"
    )
    assert not (mcp_config_path.parent / ".env").exists()


def test_mcp_api_multiple_headers_all_literal(
    client,
    mcp_config_path: Path,
) -> None:
    _register(client)

    created = client.post(
        "/mcp/servers",
        json={
            "name": "remote-test",
            "server": {
                "type": "remote",
                "url": "https://mcp.example.test/mcp",
                "disabled": True,
                "headers": {
                    "Authorization": "Bearer uno",
                    "X-Api-Key": "dos",
                },
            },
        },
    )

    assert created.status_code == 201
    stored = json.loads(mcp_config_path.read_text(encoding="utf-8"))
    assert stored["mcp"]["servers"]["remote-test"]["headers"] == {
        "Authorization": "Bearer uno",
        "X-Api-Key": "dos",
    }
    assert not (mcp_config_path.parent / ".env").exists()


def test_mcp_api_rejects_literal_secret_with_newlines(
    client,
    mcp_config_path: Path,
) -> None:
    _register(client)

    rejected = client.post(
        "/mcp/servers",
        json={
            "name": "remote-test",
            "server": {
                "type": "remote",
                "url": "https://mcp.example.test/mcp",
                "disabled": True,
                "headers": {"Authorization": "linea1\nlinea2"},
            },
        },
    )

    assert rejected.status_code == 422
    assert "saltos de línea" in rejected.text
    assert not (mcp_config_path.parent / ".env").exists()
    stored = json.loads(mcp_config_path.read_text(encoding="utf-8"))
    assert stored["mcp"]["servers"] == {}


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


def test_mcp_connection_test_requires_authentication(
    client, mcp_config_path: Path
) -> None:
    response = client.post(
        "/mcp/servers/test",
        json={
            "name": "probe-test",
            "server": {
                "type": "local",
                "command": [sys.executable, "tests/fixtures/mcp_test_server.py"],
            },
        },
    )
    assert response.status_code == 401


def test_mcp_connection_test_returns_tools_without_persisting(
    client, mcp_config_path: Path
) -> None:
    _register(client)
    before = mcp_config_path.read_bytes()

    response = client.post(
        "/mcp/servers/test",
        json={
            "name": "probe-test",
            "server": {
                "type": "local",
                "command": [sys.executable, "tests/fixtures/mcp_test_server.py"],
            },
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["error"] is None
    assert "probe-test_echo" in body["tools"]
    assert mcp_config_path.read_bytes() == before
    assert client.get("/mcp/servers").json() == []


def test_mcp_connection_test_reports_failure_and_missing_variable(
    client, mcp_config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client)
    failed = client.post(
        "/mcp/servers/test",
        json={
            "name": "probe-test",
            "server": {
                "type": "remote",
                "url": "http://127.0.0.1:9/mcp",
                "timeout": {"startup": 1000},
            },
        },
    )
    assert failed.status_code == 200
    assert failed.json()["ok"] is False
    assert failed.json()["error"]
    assert failed.json()["tools"] == []

    monkeypatch.delenv("MCP_MISSING_TOKEN", raising=False)
    missing = client.post(
        "/mcp/servers/test",
        json={
            "name": "probe-test",
            "server": {
                "type": "remote",
                "url": "https://mcp.example.test/mcp",
                "headers": {"Authorization": "{env:MCP_MISSING_TOKEN}"},
            },
        },
    )
    assert missing.status_code == 200
    assert missing.json()["ok"] is False
    assert "Falta la variable MCP_MISSING_TOKEN" in missing.json()["error"]


def test_mcp_connection_test_validates_definition_and_accepts_literals(
    client, mcp_config_path: Path
) -> None:
    _register(client)
    invalid = client.post(
        "/mcp/servers/test",
        json={"name": "probe-test", "server": {"type": "local", "command": []}},
    )
    assert invalid.status_code == 422
    assert "Definición MCP inválida" in invalid.text

    literal = client.post(
        "/mcp/servers/test",
        json={
            "name": "probe-test",
            "server": {
                "type": "remote",
                "url": "http://127.0.0.1:9/mcp",
                "timeout": {"startup": 1000},
                "headers": {"Authorization": "Bearer literal-secret"},
            },
        },
    )
    assert literal.status_code == 200
    assert literal.json()["ok"] is False
    assert literal.json()["tools"] == []
    assert "literal-secret" not in literal.text
    assert not (mcp_config_path.parent / ".env").exists()
    assert client.get("/mcp/servers").json() == []


def test_agent_permissions_include_use_mcp(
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
            "use_mcp": True,
            "agent_type": "specialized",
            "enabled": True,
        },
    )
    assert agent.status_code == 201, agent.text


def test_mcp_default_config_created_if_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Si falta config.json, se crea uno genérico con secciones mcp e indexing vacías."""
    config_path = tmp_path / "config.json"
    # No existe
    monkeypatch.setattr(
        McpConfigService,
        "mcp_config_store",
        McpConfigStore(config_path),
    )
    
    servers = McpConfigService.list_mcp_servers()
    assert servers == []
    
    # El archivo ahora existe con la estructura por defecto
    assert config_path.exists()
    stored = json.loads(config_path.read_text(encoding="utf-8"))
    assert "mcp" in stored
    assert "indexing" in stored
    assert stored["mcp"]["servers"] == {}
