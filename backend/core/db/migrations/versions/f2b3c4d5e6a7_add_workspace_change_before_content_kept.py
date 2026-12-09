"""add before_content and kept to workspace changes

Revision ID: f2b3c4d5e6a7
Revises: e5f6a7b8c9d0
Create Date: 2026-12-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f2b3c4d5e6a7"
down_revision: Union[str, Sequence[str], None] = "e5f6a7b8c9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("workspace_changes") as batch_op:
        batch_op.add_column(sa.Column("before_content", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "kept", sa.Boolean(), nullable=False, server_default=sa.text("0")
            )
        )
    # Rows created before this migration have no pre-image, so they cannot be
    # reverted safely: treat them as already kept.
    op.execute("UPDATE workspace_changes SET kept = 1")


def downgrade() -> None:
    with op.batch_alter_table("workspace_changes") as batch_op:
        batch_op.drop_column("kept")
        batch_op.drop_column("before_content")
