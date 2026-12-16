"""add orchestrator main agent

Revision ID: 8a7b6c5d4e3f
Revises: f2b3c4d5e6a7
Create Date: 2026-12-16

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8a7b6c5d4e3f"
down_revision: str | Sequence[str] | None = "d9e1f2a3b4c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    agents = sa.table(
        "agents",
        sa.column("id", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("specialty", sa.String),
        sa.column("agent_type", sa.String),
        sa.column("prompt_path", sa.String),
        sa.column("enabled", sa.Boolean),
        sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime),
    )
    configs = sa.table(
        "agent_configs",
        sa.column("agent_id", sa.String),
        sa.column("allowed_tools", sa.JSON),
        sa.column("use_mcp", sa.Boolean),
        sa.column("settings", sa.JSON),
        sa.column("updated_at", sa.DateTime),
    )
    # Orchestrator gets delegation tools plus read/workspace tools, but not "*"
    # It needs: list_agents, get_agent, delegate_task, list_executions, get_execution_result
    # Plus read/workspace tools for investigation before delegating
    orchestrator_tools = [
        "list_files",
        "read_file",
        "search_files",
        "search_in_files",
        "search_documents",
        "list_agents",
        "get_agent",
        "delegate_task",
        "list_executions",
        "get_execution_result",
    ]
    defaults = (
        (
            "8a7b6c5d-4e3f-4e79-a983-9c2d30a1b703",
            "Orchestrator",
            "Coordina tareas delegándolas a agentes especializados; solo ejecuta directamente cuando ningún agente encaja.",
            "orquestación",
            "mainAgents/orchestrator.md",
            orchestrator_tools,
        ),
    )
    for agent_id, name, description, specialty, prompt_path, tools in defaults:
        existing_id = bind.scalar(
            sa.select(agents.c.id).where(agents.c.name == name).limit(1)
        )
        if existing_id is not None:
            continue
        now = sa.func.current_timestamp()
        bind.execute(
            agents.insert().values(
                id=agent_id,
                name=name,
                description=description,
                specialty=specialty,
                agent_type="main",
                prompt_path=prompt_path,
                enabled=True,
                created_at=now,
                updated_at=now,
            )
        )
        bind.execute(
            configs.insert().values(
                agent_id=agent_id,
                allowed_tools=tools,
                use_mcp=False,
                settings={},
                updated_at=now,
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    seeded_ids = (
        "8a7b6c5d-4e3f-4e79-a983-9c2d30a1b703",
    )
    bind.execute(
        sa.text("DELETE FROM agent_configs WHERE agent_id IN :agent_ids").bindparams(
            sa.bindparam("agent_ids", expanding=True)
        ),
        {"agent_ids": seeded_ids},
    )
    bind.execute(
        sa.text("DELETE FROM agents WHERE id IN :agent_ids").bindparams(
            sa.bindparam("agent_ids", expanding=True)
        ),
        {"agent_ids": seeded_ids},
    )