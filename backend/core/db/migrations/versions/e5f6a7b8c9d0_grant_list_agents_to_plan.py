"""grant list_agents to the Plan agent

Revision ID: e5f6a7b8c9d0
Revises: c1d2e3f4a506
Create Date: 2026-12-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, Sequence[str], None] = "c1d2e3f4a506"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

agents = sa.table(
    "agents",
    sa.column("id", sa.String),
    sa.column("name", sa.String),
    sa.column("prompt_path", sa.String),
)
configs = sa.table(
    "agent_configs",
    sa.column("agent_id", sa.String),
    sa.column("allowed_tools", sa.JSON),
)


def _plan_config(bind):
    return bind.execute(
        sa.select(configs.c.agent_id, configs.c.allowed_tools)
        .join(agents, agents.c.id == configs.c.agent_id)
        .where(agents.c.name == "Plan")
        .limit(1)
    ).first()


def _rewrite(bind, change) -> None:
    row = _plan_config(bind)
    if row is None:
        return
    tools = list(row.allowed_tools or [])
    updated = change(tools)
    if updated != tools:
        bind.execute(
            configs.update()
            .where(configs.c.agent_id == row.agent_id)
            .values(allowed_tools=updated)
        )


def upgrade() -> None:
    bind = op.get_bind()

    def add(tools: list[str]) -> list[str]:
        return tools if "list_agents" in tools else tools + ["list_agents"]

    _rewrite(bind, add)


def downgrade() -> None:
    bind = op.get_bind()
    _rewrite(bind, lambda tools: [name for name in tools if name != "list_agents"])
