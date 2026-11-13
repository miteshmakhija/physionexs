"""price list, patient packages, staff clinical access

Revision ID: 7c1d4e2a9b60
Revises: 5b2e9c41d7a3
Create Date: 2026-11-13 15:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7c1d4e2a9b60'
down_revision: Union[str, Sequence[str], None] = '5b2e9c41d7a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('price_items',
    sa.Column('clinic_id', sa.UUID(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('detail', sa.String(length=200), nullable=True),
    sa.Column('rate_paise', sa.Integer(), nullable=False),
    sa.Column('sessions', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], name=op.f('fk_price_items_clinic_id_clinics'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_price_items'))
    )
    op.create_index(op.f('ix_price_items_clinic_id'), 'price_items', ['clinic_id'], unique=False)

    op.add_column('invoice_items', sa.Column('sessions', sa.Integer(), nullable=True))

    op.create_table('patient_packages',
    sa.Column('clinic_id', sa.UUID(), nullable=False),
    sa.Column('clinic_patient_id', sa.UUID(), nullable=False),
    sa.Column('invoice_id', sa.UUID(), nullable=True),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('sessions_total', sa.Integer(), nullable=False),
    sa.Column('is_void', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], name=op.f('fk_patient_packages_clinic_id_clinics'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['clinic_patient_id'], ['clinic_patients.id'], name=op.f('fk_patient_packages_clinic_patient_id_clinic_patients'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], name=op.f('fk_patient_packages_invoice_id_invoices'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_patient_packages'))
    )
    op.create_index(op.f('ix_patient_packages_clinic_id'), 'patient_packages', ['clinic_id'], unique=False)
    op.create_index(op.f('ix_patient_packages_clinic_patient_id'), 'patient_packages', ['clinic_patient_id'], unique=False)
    op.create_index(op.f('ix_patient_packages_invoice_id'), 'patient_packages', ['invoice_id'], unique=False)

    op.create_table('package_sessions',
    sa.Column('package_id', sa.UUID(), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('recorded_by', sa.UUID(), nullable=True),
    sa.Column('note', sa.String(length=200), nullable=True),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.ForeignKeyConstraint(['package_id'], ['patient_packages.id'], name=op.f('fk_package_sessions_package_id_patient_packages'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['recorded_by'], ['users.id'], name=op.f('fk_package_sessions_recorded_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_package_sessions'))
    )
    op.create_index(op.f('ix_package_sessions_package_id'), 'package_sessions', ['package_id'], unique=False)

    op.add_column('clinic_members', sa.Column('clinical_access', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    op.drop_column('clinic_members', 'clinical_access')
    op.drop_index(op.f('ix_package_sessions_package_id'), table_name='package_sessions')
    op.drop_table('package_sessions')
    op.drop_index(op.f('ix_patient_packages_invoice_id'), table_name='patient_packages')
    op.drop_index(op.f('ix_patient_packages_clinic_patient_id'), table_name='patient_packages')
    op.drop_index(op.f('ix_patient_packages_clinic_id'), table_name='patient_packages')
    op.drop_table('patient_packages')
    op.drop_column('invoice_items', 'sessions')
    op.drop_index(op.f('ix_price_items_clinic_id'), table_name='price_items')
    op.drop_table('price_items')
