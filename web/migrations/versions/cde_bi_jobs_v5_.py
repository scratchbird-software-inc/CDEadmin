##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add the delivery of BI jobs: alerts, subscriptions, their history and in-app notifications.

Docs: docs/ANALYTICS_MODULE.md (AN-DLV-01 to AN-DLV-07, AN-DLV-13, phase 6).  A delivery belongs to a job and names one display
or dashboard of it; its outward-effect switch is off until a manager with the right switches it on.  Bumps SCHEMA_VERSION to 66.

Revision ID: cde_bi_jobs_v5
Revises: cde_bi_jobs_v4
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v5'
down_revision = 'cde_bi_jobs_v4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_job_delivery',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('endpoint_id', sa.String(length=36), nullable=True),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('target_kind', sa.String(length=16), nullable=False),
        sa.Column('target_name', sa.String(length=256), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('pause_reason', sa.String(length=48), nullable=True),
        sa.Column('paused_at', sa.DateTime(), nullable=True),
        sa.Column('muted_until', sa.DateTime(), nullable=True),
        sa.Column('breach_state', sa.String(length=16), nullable=False),
        sa.Column('pending_notify', sa.Boolean(), nullable=False),
        sa.Column('last_value', sa.Text(), nullable=True),
        sa.Column('last_evaluated_at', sa.DateTime(), nullable=True),
        sa.Column('last_fired_at', sa.DateTime(), nullable=True),
        sa.Column('consecutive_failures', sa.Integer(), nullable=False),
        sa.Column('schedule_anchor', sa.DateTime(), nullable=False),
        sa.Column('next_run_at', sa.DateTime(), nullable=True),
        sa.Column('switch_state', sa.String(length=8), nullable=False),
        sa.Column('switched_by', sa.Integer(), nullable=True),
        sa.Column('switched_at', sa.DateTime(), nullable=True),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['endpoint_id'], ['cde_endpoint.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('job_id', 'kind', 'name', name='uq_cde_bi_job_delivery_name'),
        sa.CheckConstraint("kind IN ('alert', 'subscription')", name='ck_cde_bi_job_delivery_kind'),
        sa.CheckConstraint("target_kind IN ('display', 'dashboard')", name='ck_cde_bi_job_delivery_target'),
        sa.CheckConstraint("status IN ('active', 'paused')", name='ck_cde_bi_job_delivery_status'),
        sa.CheckConstraint("breach_state IN ('unknown', 'ok', 'breach')", name='ck_cde_bi_job_delivery_breach'),
        sa.CheckConstraint("switch_state IN ('off', 'on')", name='ck_cde_bi_job_delivery_switch'),
    )
    op.create_index('ix_cde_bi_job_delivery_job', 'cde_bi_job_delivery', ['job_id'])
    op.create_index('ix_cde_bi_job_delivery_due', 'cde_bi_job_delivery', ['switch_state', 'status', 'next_run_at'])
    op.create_table(
        'cde_bi_job_delivery_event',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('delivery_id', sa.String(length=36), nullable=False),
        sa.Column('trigger', sa.String(length=16), nullable=False),
        sa.Column('outcome', sa.String(length=24), nullable=False),
        sa.Column('fired', sa.Boolean(), nullable=False),
        sa.Column('suppressed', sa.String(length=24), nullable=True),
        sa.Column('job_version', sa.Integer(), nullable=True),
        sa.Column('value', sa.Text(), nullable=True),
        sa.Column('deliveries', sa.Text(), nullable=False),
        sa.Column('error_class', sa.String(length=64), nullable=True),
        sa.Column('error_message', sa.String(length=300), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['delivery_id'], ['cde_bi_job_delivery.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_cde_bi_job_delivery_event', 'cde_bi_job_delivery_event', ['delivery_id', 'created_at'])
    op.create_table(
        'cde_bi_job_notification',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('delivery_id', sa.String(length=36), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('title', sa.String(length=256), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('data', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('read_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['delivery_id'], ['cde_bi_job_delivery.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_cde_bi_job_notification_user', 'cde_bi_job_notification', ['user_id', 'read_at'])


def downgrade():
    op.drop_index('ix_cde_bi_job_notification_user', table_name='cde_bi_job_notification')
    op.drop_table('cde_bi_job_notification')
    op.drop_index('ix_cde_bi_job_delivery_event', table_name='cde_bi_job_delivery_event')
    op.drop_table('cde_bi_job_delivery_event')
    op.drop_index('ix_cde_bi_job_delivery_due', table_name='cde_bi_job_delivery')
    op.drop_index('ix_cde_bi_job_delivery_job', table_name='cde_bi_job_delivery')
    op.drop_table('cde_bi_job_delivery')
