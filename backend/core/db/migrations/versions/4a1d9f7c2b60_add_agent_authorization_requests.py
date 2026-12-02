"""add agent authorization requests

Revision ID: 4a1d9f7c2b60
Revises: 7d2c1f0a9b84
Create Date: 2026-12-02 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4a1d9f7c2b60'
down_revision: Union[str, Sequence[str], None] = '7d2c1f0a9b84'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'agent_authorization_requests',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('chat_id', sa.String(length=36), nullable=False),
        sa.Column('tool_call_id', sa.String(length=160), nullable=False),
        sa.Column('action', sa.String(length=20), nullable=False),
        sa.Column('target_agent_id', sa.String(length=36), nullable=True),
        sa.Column('payload', sa.JSON(), nullable=True),
        sa.Column('request_hash', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('denial_reason', sa.Text(), nullable=True),
        sa.Column('decided_by_user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "action IN ('create', 'update', 'delete')",
            name='ck_agent_authorizations_action',
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'denied')",
            name='ck_agent_authorizations_status',
        ),
        sa.ForeignKeyConstraint(['chat_id'], ['chats.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['decided_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['target_agent_id'], ['agents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'chat_id', 'tool_call_id', name='uq_agent_authorization_chat_tool_call'
        ),
    )
    op.create_index(
        'ix_agent_authorizations_chat_status',
        'agent_authorization_requests',
        ['chat_id', 'status'],
        unique=False,
    )
    op.create_index(
        'ix_agent_authorizations_chat_hash',
        'agent_authorization_requests',
        ['chat_id', 'request_hash'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        'ix_agent_authorizations_chat_hash',
        table_name='agent_authorization_requests',
    )
    op.drop_index(
        'ix_agent_authorizations_chat_status',
        table_name='agent_authorization_requests',
    )
    op.drop_table('agent_authorization_requests')
