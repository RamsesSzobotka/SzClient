"""add attachments

Revision ID: d9e1f2a3b4c5
Revises: b8d4e6f2a1c3
Create Date: 2026-12-14

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d9e1f2a3b4c5"
down_revision: str | Sequence[str] | None = "b8d4e6f2a1c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("chat_id", sa.String(length=36), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("path", sa.String(length=4096), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_attachments_user_created", "attachments", ["user_id", "created_at"]
    )
    op.create_index("ix_attachments_chat", "attachments", ["chat_id"])


def downgrade() -> None:
    op.drop_index("ix_attachments_chat", table_name="attachments")
    op.drop_index("ix_attachments_user_created", table_name="attachments")
    op.drop_table("attachments")
