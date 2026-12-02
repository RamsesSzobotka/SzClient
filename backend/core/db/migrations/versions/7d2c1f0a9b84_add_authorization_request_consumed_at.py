"""add consumed_at to authorization requests

Revision ID: 7d2c1f0a9b84
Revises: 9c4b8a10de72
Create Date: 2026-12-02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7d2c1f0a9b84"
down_revision: Union[str, Sequence[str], None] = "9c4b8a10de72"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "authorization_requests",
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    with op.batch_alter_table("authorization_requests") as batch_op:
        batch_op.drop_column("consumed_at")
