"""add deleted_at to chats

Revision ID: a3f4b5c6d7e8
Revises: f2b3c4d5e6a7
Create Date: 2026-12-09

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a3f4b5c6d7e8"
down_revision: Union[str, Sequence[str], None] = "f2b3c4d5e6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("chats") as batch_op:
        batch_op.add_column(
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("chats") as batch_op:
        batch_op.drop_column("deleted_at")
