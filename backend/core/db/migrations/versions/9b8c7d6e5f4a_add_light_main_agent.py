"""add light main agent

Revision ID: 9b8c7d6e5f4a
Revises: 8a7b6c5d4e3f
Create Date: 2026-12-16

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9b8c7d6e5f4a"
down_revision: str | Sequence[str] | None = "8a7b6c5d4e3f"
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
    # Builder tools plus agent management, without delegation or MCP.
    light_tools = [
        "list_files",
        "read_file",
        "write_file",
        "edit_file",
        "delete_file",
        "create_directory",
        "search_files",
        "search_in_files",
        "search_documents",
        "run_command",
        "command_status",
        "stop_command",
        "propose_agent",
        "create_agent",
        "update_agent",
        "delete_agent",
    ]
    existing_id = bind.scalar(
        sa.select(agents.c.id).where(agents.c.name == "Light").limit(1)
    )
    if existing_id is None:
        agent_id = "b2c3d4e5-6f7a-4b8c-9d0e-1f2a3b4c5d6e"
        now = sa.func.current_timestamp()
        bind.execute(
            agents.insert().values(
                id=agent_id,
                name="Light",
                description=(
                    "Builder ligero con prompt reducido; ejecuta cambios sin usar MCP "
                    "ni delegar tareas y puede gestionar subagentes con aprobación."
                ),
                specialty="implementación",
                agent_type="main",
                prompt_path="mainAgents/light.md",
                enabled=True,
                created_at=now,
                updated_at=now,
            )
        )
        bind.execute(
            configs.insert().values(
                agent_id=agent_id,
                allowed_tools=light_tools,
                use_mcp=False,
                settings={},
                updated_at=now,
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    seeded_ids = ("b2c3d4e5-6f7a-4b8c-9d0e-1f2a3b4c5d6e",)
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
