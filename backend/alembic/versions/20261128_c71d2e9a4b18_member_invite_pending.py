"""clinic_members.invite_pending: someone who already had an account must accept before a clinic gets them on its team

Revision ID: c71d2e9a4b18
Revises: 9b4e1f7a2c35
Create Date: 2026-11-28 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c71d2e9a4b18'
down_revision: Union[str, Sequence[str], None] = '9b4e1f7a2c35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('clinic_members', sa.Column('invite_pending', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    op.drop_column('clinic_members', 'invite_pending')
