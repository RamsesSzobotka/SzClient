import json
from pathlib import Path

import pytest

from services import McpConfigService
from services.McpConfigService import McpConfigStore


def test_mcp_configuration_is_reparsed_only_after_content_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.json"
    config_path.write_text('{"mcp":{"servers":{}}}', encoding="utf-8")
    store = McpConfigStore(config_path)
    parse_count = 0
    original_loads = json.loads

    def count_loads(value: bytes):
        nonlocal parse_count
        parse_count += 1
        return original_loads(value)

    monkeypatch.setattr(McpConfigService.json, "loads", count_loads)

    assert store.list_servers() == []
    assert store.list_servers() == []
    assert parse_count == 1

    config_path.write_text(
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

    assert store.list_servers()[0]["name"] == "external"
    assert parse_count == 2
