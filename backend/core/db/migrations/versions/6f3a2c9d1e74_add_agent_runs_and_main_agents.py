"""add agent runs and main agents

Revision ID: 6f3a2c9d1e74
Revises: 4a1d9f7c2b60
Create Date: 2026-12-02

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "6f3a2c9d1e74"
down_revision: Union[str, Sequence[str], None] = "4a1d9f7c2b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=True),
        sa.Column("agent_name", sa.String(length=120), nullable=False),
        sa.Column("chat_id", sa.String(length=36), nullable=False),
        sa.Column("parent_run_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("task", sa.Text(), nullable=False),
        sa.Column("result", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('running', 'completed', 'error', 'interrupted')",
            name="ck_agent_runs_status",
        ),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["parent_run_id"], ["agent_runs.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_agent_runs_chat_started", "agent_runs", ["chat_id", "started_at"]
    )
    op.create_index("ix_agent_runs_parent", "agent_runs", ["parent_run_id"])
    with op.batch_alter_table("authorization_requests") as batch_op:
        batch_op.add_column(
            sa.Column("agent_run_id", sa.String(length=36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_authorization_requests_agent_run",
            "agent_runs",
            ["agent_run_id"],
            ["id"],
            ondelete="SET NULL",
        )
    with op.batch_alter_table("agent_authorization_requests") as batch_op:
        batch_op.add_column(
            sa.Column("agent_run_id", sa.String(length=36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_agent_authorization_requests_agent_run",
            "agent_runs",
            ["agent_run_id"],
            ["id"],
            ondelete="SET NULL",
        )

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
        sa.column("allowed_mcp", sa.JSON),
        sa.column("settings", sa.JSON),
        sa.column("updated_at", sa.DateTime),
    )
    defaults = (
        (
            "5e8a9e3f-2e5e-4e79-a983-9c2d30a1b701",
            "Plan",
            "Analiza y planifica tareas sin modificar archivos ni ejecutar comandos.",
            "planificación",
            "mainAgents/plan.md",
            [
                "list_files",
                "read_file",
                "search_files",
                "search_in_files",
                "delegate_task",
            ],
        ),
        (
            "5e8a9e3f-2e5e-4e79-a983-9c2d30a1b702",
            "Build",
            "Implementa cambios en el workspace y ejecuta comandos con aprobación.",
            "implementación",
            "mainAgents/build.md",
            ["*"],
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
                allowed_mcp=[],
                settings={},
                updated_at=now,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("agent_authorization_requests") as batch_op:
        batch_op.drop_constraint(
            "fk_agent_authorization_requests_agent_run", type_="foreignkey"
        )
        batch_op.drop_column("agent_run_id")
    with op.batch_alter_table("authorization_requests") as batch_op:
        batch_op.drop_constraint(
            "fk_authorization_requests_agent_run", type_="foreignkey"
        )
        batch_op.drop_column("agent_run_id")
    op.drop_index("ix_agent_runs_parent", table_name="agent_runs")
    op.drop_index("ix_agent_runs_chat_started", table_name="agent_runs")
    op.drop_table("agent_runs")
    bind = op.get_bind()
    seeded_ids = (
        "5e8a9e3f-2e5e-4e79-a983-9c2d30a1b701",
        "5e8a9e3f-2e5e-4e79-a983-9c2d30a1b702",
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
