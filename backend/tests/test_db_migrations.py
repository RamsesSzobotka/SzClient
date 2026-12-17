import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from core.db.database import create_sqlite_engine

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def test_initial_migration_creates_and_reverts_schema(tmp_path: Path) -> None:
    database_path = tmp_path / "schema-test.sqlite"
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")

    command.upgrade(config, "head")
    command.check(config)

    engine = create_sqlite_engine(f"sqlite:///{database_path.as_posix()}")
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    assert {
        "users",
        "user_sessions",
        "user_settings",
        "providers",
        "workspaces",
        "workspace_state",
        "workspace_index_files",
        "chats",
        "messages",
        "attachments",
        "workspace_changes",
        "agents",
        "agent_configs",
        "agent_runs",
        "agent_authorization_requests",
        "authorization_requests",
    }.issubset(table_names)
    with engine.connect() as connection:
        main_agents = set(
            connection.scalars(
                text("SELECT name FROM agents WHERE agent_type = 'main'")
            )
        )
        assert {"Plan", "Build", "Orchestrator", "Light"}.issubset(main_agents)
        plan_tools = connection.scalar(
            text(
                "SELECT agent_configs.allowed_tools FROM agent_configs "
                "JOIN agents ON agents.id = agent_configs.agent_id "
                "WHERE agents.name = 'Plan'"
            )
        )
        use_mcp = dict(
            connection.execute(
                text(
                    "SELECT agents.name, agent_configs.use_mcp FROM agent_configs "
                    "JOIN agents ON agents.id = agent_configs.agent_id"
                )
            ).all()
        )
    assert "list_agents" in json.loads(plan_tools)
    assert use_mcp == {"Plan": 0, "Build": 1, "Orchestrator": 0, "Light": 0}
    config_columns = {
        column["name"] for column in inspector.get_columns("agent_configs")
    }
    assert "use_mcp" in config_columns
    assert "allowed_mcp" not in config_columns
    assert "agent_run_id" in {
        column["name"] for column in inspector.get_columns("authorization_requests")
    }
    assert {
        "ix_chats_user_updated",
        "ix_chats_workspace_updated",
    }.issubset({index["name"] for index in inspector.get_indexes("chats")})
    assert "ix_user_sessions_user_expires" in {
        index["name"] for index in inspector.get_indexes("user_sessions")
    }

    command.downgrade(config, "base")
    remaining_tables = set(inspect(engine).get_table_names())
    application_tables = table_names - {"alembic_version"}
    assert not application_tables.intersection(remaining_tables)
    engine.dispose()


def test_provider_owner_rule_allows_user_providers_and_shared_ollama(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "provider-test.sqlite"
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")
    command.upgrade(config, "head")

    engine = create_sqlite_engine(f"sqlite:///{database_path.as_posix()}")
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1

    with engine.begin() as connection:
        result = connection.execute(
            text(
                "INSERT INTO users (username, email, password_hash, created_at, updated_at) "
                "VALUES ('alice', 'alice@example.test', 'hash', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            )
        )
        user_id = result.lastrowid
        connection.execute(
            text(
                "INSERT INTO providers "
                "(id, owner_user_id, name, provider_type, api_key_encrypted, config, enabled, created_at, updated_at) "
                "VALUES ('ollama-local', NULL, 'Ollama local', 'ollama', NULL, '{}', 1, "
                "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO providers "
                "(id, owner_user_id, name, provider_type, api_key_encrypted, config, enabled, created_at, updated_at) "
                "VALUES ('alice-provider', :user_id, 'Personal provider', 'openai_compatible', "
                "'encrypted-key', '{}', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ),
            {"user_id": user_id},
        )

    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO providers "
                    "(id, owner_user_id, name, provider_type, api_key_encrypted, config, enabled, created_at, updated_at) "
                    "VALUES ('unowned-provider', NULL, 'Unowned provider', 'openai_compatible', "
                    "'encrypted-key', '{}', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )

    engine.dispose()
