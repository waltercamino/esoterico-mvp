"""Add user profile fields and order user context

Revision ID: f6b1c2d3e4a5
Revises: ed4eb87c22d3
Create Date: 2026-12-28 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'f6b1c2d3e4a5'
down_revision: Union[str, None] = 'ed4eb87c22d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('name', sa.String(length=255), nullable=True))
    op.add_column('users', sa.Column('avatar_url', sa.String(length=500), nullable=True))
    op.add_column('orders', sa.Column('user_context', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('orders', 'user_context')
    op.drop_column('users', 'avatar_url')
    op.drop_column('users', 'name')
