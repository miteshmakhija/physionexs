"""users.must_change_password (temporary passwords set by a clinic owner)

Revision ID: 3f8a2c6d1e97
Revises: 7c1d4e2a9b60
Create Date: 2026-11-14 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3f8a2c6d1e97'
down_revision: Union[str, Sequence[str], None] = '7c1d4e2a9b60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('must_change_password', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    op.drop_column('users', 'must_change_password')
