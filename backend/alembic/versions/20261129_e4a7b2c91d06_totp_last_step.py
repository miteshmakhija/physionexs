"""users.totp_last_step: an authenticator code is accepted only once

Revision ID: e4a7b2c91d06
Revises: c71d2e9a4b18
Create Date: 2026-11-29 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e4a7b2c91d06'
down_revision: Union[str, Sequence[str], None] = 'c71d2e9a4b18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('totp_last_step', sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'totp_last_step')
