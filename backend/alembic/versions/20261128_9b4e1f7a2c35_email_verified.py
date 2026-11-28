"""users.email_verified (proven by Google sign-in or an emailed reset); audit_logs (ip, created_at) index for per-IP limits

Revision ID: 9b4e1f7a2c35
Revises: 3f8a2c6d1e97
Create Date: 2026-11-28 15:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '9b4e1f7a2c35'
down_revision: Union[str, Sequence[str], None] = '3f8a2c6d1e97'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('email_verified', sa.Boolean(), server_default='false', nullable=False))
    # Accounts already linked to Google have had their email verified by Google.
    op.execute("UPDATE users SET email_verified = true WHERE google_sub IS NOT NULL")
    op.create_index('ix_audit_logs_ip_created_at', 'audit_logs', ['ip', 'created_at'])


def downgrade() -> None:
    op.drop_index('ix_audit_logs_ip_created_at', table_name='audit_logs')
    op.drop_column('users', 'email_verified')
