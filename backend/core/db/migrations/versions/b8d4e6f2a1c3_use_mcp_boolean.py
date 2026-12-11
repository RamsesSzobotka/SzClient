"""replace allowed_mcp with a use_mcp boolean

Revision ID: b8d4e6f2a1c3
Revises: a3f4b5c6d7e8
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8d4e6f2a1c3"
down_revision: Union[str, Sequence[str], None] = "a3f4b5c6d7e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

agents = sa.table(
    "agents",
    sa.column("id", sa.String),
    sa.column("agent_type", sa.String),
)
configs = sa.table(
    "agent_configs",
    sa.column("agent_id", sa.String),
    sa.column("allowed_tools", sa.JSON),
    sa.column("allowed_mcp", sa.JSON),
    sa.column("use_mcp", sa.Boolean),
)


def _rows(bind):
    return bind.execute(
        sa.select(
            configs.c.agent_id,
            configs.c.allowed_tools,
            configs.c.allowed_mcp,
            agents.c.agent_type,
        ).join(agents, agents.c.id == configs.c.agent_id)
    ).all()


def _set_use_mcp(bind, agent_id: str, value: bool) -> None:
    bind.execute(
        configs.update()
        .where(configs.c.agent_id == agent_id)
        .values(use_mcp=value)
    )


def upgrade() -> None:
    with op.batch_alter_table("agent_configs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "use_mcp", sa.Boolean(), nullable=False, server_default=sa.text("0")
            )
        )
    bind = op.get_bind()
    for row in _rows(bind):
        tools = list(row.allowed_tools or [])
        use_mcp = bool(row.allowed_mcp) or (
            row.agent_type == "main" and "*" in tools
        )
        if use_mcp:
            _set_use_mcp(bind, row.agent_id, True)
    with op.batch_alter_table("agent_configs") as batch_op:
        batch_op.drop_column("allowed_mcp")


def downgrade() -> None:
    with op.batch_alter_table("agent_configs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "allowed_mcp",
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'[]'"),
            )
        )
    bind = op.get_bind()
    rows = bind.execute(
        sa.select(configs.c.agent_id, configs.c.use_mcp)
    ).all()
    for row in rows:
        bind.execute(
            configs.update()
            .where(configs.c.agent_id == row.agent_id)
            .values(allowed_mcp=["*"] if row.use_mcp else [])
        )
    with op.batch_alter_table("agent_configs") as batch_op:
        batch_op.drop_column("use_mcp")
