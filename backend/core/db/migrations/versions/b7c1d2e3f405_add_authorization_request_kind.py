"""add kind to authorization requests

Revision ID: b7c1d2e3f405
Revises: ab41d803c2f7
Create Date: 2026-12-02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c1d2e3f405"
down_revision: Union[str, Sequence[str], None] = "ab41d803c2f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("authorization_requests") as batch_op:
        batch_op.add_column(
            sa.Column(
                "kind",
                sa.String(length=20),
                nullable=False,
                server_default="command",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("authorization_requests") as batch_op:
        batch_op.drop_column("kind")
