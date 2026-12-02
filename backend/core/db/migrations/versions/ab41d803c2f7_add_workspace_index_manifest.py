"""add workspace index manifest

Revision ID: ab41d803c2f7
Revises: 7d2c1f0a9b84
Create Date: 2026-12-02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ab41d803c2f7"
down_revision: Union[str, Sequence[str], None] = "6f3a2c9d1e74"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workspace_index_files",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("file_path", sa.String(length=4096), nullable=False),
        sa.Column("embedding_model_id", sa.String(length=320), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("modified_at_ns", sa.Integer(), nullable=False),
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id", "file_path", "embedding_model_id",
            name="uq_workspace_index_file_model",
        ),
    )
    op.create_index(
        "ix_workspace_index_files_workspace_model",
        "workspace_index_files",
        ["workspace_id", "embedding_model_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_workspace_index_files_workspace_model",
        table_name="workspace_index_files",
    )
    op.drop_table("workspace_index_files")
