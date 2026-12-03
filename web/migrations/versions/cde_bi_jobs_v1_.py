##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add BI jobs, their saved connections and deprecation records.

Docs: docs/ANALYTICS_JOB_MODEL.md (approved 2026-12-01).  A job row holds the normalised job; connection rows are references
chosen from the Data Navigator's open connections; deprecation rows are the project's record of a retired approved job.
Bumps SCHEMA_VERSION to 62.

Revision ID: cde_bi_jobs_v1
Revises: cde_project_hierarchy_v1
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v1'
down_revision = 'cde_project_hierarchy_v1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_job',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('type', sa.String(length=16), nullable=False),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('revision_of_job_id', sa.String(length=36), nullable=True),
        sa.Column('revision_of_revision', sa.Integer(), nullable=True),
        sa.Column('project_ref', sa.String(length=80), nullable=True),
        sa.Column('collection', sa.String(length=512), nullable=False),
        sa.Column('language', sa.String(length=16), nullable=False),
        sa.Column('run_as_mode', sa.String(length=16), nullable=False),
        sa.Column('run_as_account_ref', sa.String(length=80), nullable=True),
        sa.Column('model_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "type IN ('private_local', 'private_common', 'private_shared', "
            "'public_common')", name='ck_cde_bi_job_type'),
        sa.CheckConstraint(
            "status IN ('WIP', 'DRAFT', 'PENDING', 'APPROVED')",
            name='ck_cde_bi_job_status'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_cde_bi_job_owner', 'cde_bi_job', ['user_id', 'type'])
    op.create_index('ix_cde_bi_job_project', 'cde_bi_job', ['project_ref'])
    op.create_table(
        'cde_bi_job_connection',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('connection_ref', sa.String(length=120), nullable=False),
        sa.Column('server_id', sa.Integer(), nullable=True),
        sa.Column('database_target_id', sa.String(length=36), nullable=True),
        sa.Column('label', sa.String(length=256), nullable=False),
        sa.Column('engine', sa.String(length=64), nullable=False),
        sa.Column('account_name', sa.String(length=128), nullable=False),
        sa.Column('database_name', sa.String(length=256), nullable=False),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'],
                                ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('job_id', 'connection_ref',
                            name='uq_cde_bi_job_connection'),
    )
    op.create_table(
        'cde_bi_job_deprecation',
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('job_revision', sa.Integer(), nullable=False),
        sa.Column('target_kind', sa.String(length=16), nullable=False),
        sa.Column('replacement_job_id', sa.String(length=36), nullable=True),
        sa.Column('replacement_revision', sa.Integer(), nullable=True),
        sa.Column('reason', sa.String(length=500), nullable=False),
        sa.Column('confirmed_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "target_kind IN ('replacement', 'archive')",
            name='ck_cde_bi_job_deprecation_kind'),
        sa.PrimaryKeyConstraint('job_id'),
    )


def downgrade():
    op.drop_table('cde_bi_job_deprecation')
    op.drop_table('cde_bi_job_connection')
    op.drop_index('ix_cde_bi_job_project', table_name='cde_bi_job')
    op.drop_index('ix_cde_bi_job_owner', table_name='cde_bi_job')
    op.drop_table('cde_bi_job')
