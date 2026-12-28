##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add scheduled, unattended runs of Data Developer pipelines.

Tables: the schedule of one pipeline, one revocable delegation per registered
server the pipeline touches (shaped like ``cde_bi_alert_delegation`` so the
report scheduler machinery serves it), delegated credential envelopes and
scheduled occurrences.  The pipeline itself lives in the local pipelines store.

Additive only; SCHEMA_VERSION is deliberately not bumped (owner-confirmed
convention for the BI tables, followed here).

Revision ID: cde_dd_etl_schedule_v1
Revises: cde_bi_jobs_v8
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_dd_etl_schedule_v1'
down_revision = 'cde_bi_jobs_v8'
branch_labels = None
depends_on = None

OCCURRENCE_STATES = (
    "state IN ('scheduled', 'claimed', 'executing', 'delivering', "
    "'delivered', 'failed', 'cancel_requested', 'cancelled', "
    "'outcome_unknown')"
)


def upgrade():
    op.create_table(
        'cde_dd_etl_schedule',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('pipeline_id', sa.String(length=36), nullable=False),
        sa.Column('pipeline_version', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('pause_reason', sa.String(length=48), nullable=True),
        sa.Column('paused_at', sa.DateTime(), nullable=True),
        sa.Column('schedule', sa.Text(), nullable=False),
        sa.Column('schedule_anchor', sa.DateTime(), nullable=False),
        sa.Column('servers', sa.Text(), nullable=False),
        sa.Column('acknowledged', sa.Text(), nullable=False),
        sa.Column('consecutive_failures', sa.Integer(), nullable=False),
        sa.Column('last_state', sa.String(length=16), nullable=True),
        sa.Column('last_run_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('active', 'paused')",
                           name='ck_cde_dd_etl_schedule_status'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'],
                                ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'pipeline_id',
                            name='uq_cde_dd_etl_schedule_pipeline'),
    )
    op.create_table(
        'cde_dd_etl_delegation',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('schedule_id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('endpoint_id', sa.String(length=36), nullable=False),
        sa.Column('is_primary', sa.Boolean(), nullable=False),
        sa.Column('writes', sa.Boolean(), nullable=False),
        sa.Column('route_id', sa.String(length=128), nullable=False),
        sa.Column('primary_secret_kind', sa.String(length=128),
                  nullable=True),
        sa.Column('endpoint_generation', sa.String(length=64),
                  nullable=False),
        sa.Column('state', sa.String(length=16), nullable=False),
        sa.Column('credential_generation', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint("state IN ('active', 'revoked', 'expired')",
                           name='ck_cde_dd_etl_delegation_state'),
        sa.ForeignKeyConstraint(['schedule_id'], ['cde_dd_etl_schedule.id'],
                                ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'],
                                ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['endpoint_id'], ['cde_endpoint.id'],
                                ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('schedule_id', 'endpoint_id',
                            name='uq_cde_dd_etl_delegation'),
    )
    op.create_table(
        'cde_dd_etl_credential',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('delegation_id', sa.String(length=36), nullable=False),
        sa.Column('secret_kind', sa.String(length=128), nullable=False),
        sa.Column('key_id', sa.String(length=64), nullable=False),
        sa.Column('encrypted_value', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['delegation_id'],
                                ['cde_dd_etl_delegation.id'],
                                ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('delegation_id', 'secret_kind',
                            name='uq_cde_dd_etl_secret_kind'),
    )
    op.create_table(
        'cde_dd_etl_occurrence',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('delegation_id', sa.String(length=36), nullable=False),
        sa.Column('scheduled_for', sa.DateTime(), nullable=False),
        sa.Column('state', sa.String(length=32), nullable=False),
        sa.Column('claim_token_digest', sa.String(length=64), nullable=True),
        sa.Column('claimed_by', sa.String(length=128), nullable=True),
        sa.Column('lease_expires_at', sa.DateTime(), nullable=True),
        sa.Column('phase', sa.String(length=32), nullable=False),
        sa.Column('progress', sa.Text(), nullable=False),
        sa.Column('run_id', sa.String(length=36), nullable=True),
        sa.Column('error_type', sa.String(length=128), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint(OCCURRENCE_STATES,
                           name='ck_cde_dd_etl_occurrence_state'),
        sa.ForeignKeyConstraint(['delegation_id'],
                                ['cde_dd_etl_delegation.id'],
                                ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('delegation_id', 'scheduled_for',
                            name='uq_cde_dd_etl_instant'),
    )


def downgrade():
    op.drop_table('cde_dd_etl_occurrence')
    op.drop_table('cde_dd_etl_credential')
    op.drop_table('cde_dd_etl_delegation')
    op.drop_table('cde_dd_etl_schedule')
