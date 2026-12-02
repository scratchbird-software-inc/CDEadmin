##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add the library organisation and sharing of BI jobs.

Docs: docs/ANALYTICS_MODULE.md (AN-LIB, AN-SHR, decisions AD-2 and AD-3).  Job collections, the placement of a job in one,
tags, per-user pins and bookmarks, the trash with its allowance, and grants and inheritance overrides on jobs and job
collections.  Organisation lives beside the job row, never on it, so filing a job does not change its revision.
Bumps SCHEMA_VERSION to 65.

Revision ID: cde_bi_jobs_v4
Revises: cde_bi_jobs_v3
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v4'
down_revision = 'cde_bi_jobs_v3'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_job_collection',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('parent_id', sa.String(length=36), nullable=True),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['parent_id'], ['cde_bi_job_collection.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_cde_bi_job_collection_parent', 'cde_bi_job_collection', ['user_id', 'parent_id'])
    op.create_table(
        'cde_bi_job_placement',
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('collection_id', sa.String(length=36), nullable=True),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['collection_id'], ['cde_bi_job_collection.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('job_id'),
    )
    op.create_table(
        'cde_bi_job_tag',
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('tag', sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('job_id', 'tag'),
    )
    op.create_table(
        'cde_bi_job_user_state',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('pinned', sa.Boolean(), nullable=False),
        sa.Column('bookmarked', sa.Boolean(), nullable=False),
        sa.Column('last_opened_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'job_id'),
    )
    op.create_table(
        'cde_bi_job_trash',
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('trashed_by', sa.Integer(), nullable=True),
        sa.Column('trashed_at', sa.DateTime(), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('job_id'),
    )
    op.create_table(
        'cde_bi_job_limit',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('trash_bytes', sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id'),
    )
    op.create_table(
        'cde_bi_job_grant',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('resource_type', sa.String(length=16), nullable=False),
        sa.Column('resource_id', sa.String(length=36), nullable=False),
        sa.Column('principal_user_id', sa.Integer(), nullable=True),
        sa.Column('principal_role_id', sa.Integer(), nullable=True),
        sa.Column('level', sa.String(length=8), nullable=False),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("resource_type IN ('job', 'collection')", name='ck_cde_bi_job_grant_resource'),
        sa.CheckConstraint("level IN ('view', 'edit', 'manage')", name='ck_cde_bi_job_grant_level'),
        sa.CheckConstraint('(principal_user_id IS NOT NULL AND principal_role_id IS NULL)'
                           ' OR (principal_user_id IS NULL AND principal_role_id IS NOT NULL)',
                           name='ck_cde_bi_job_grant_principal'),
        sa.ForeignKeyConstraint(['principal_user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['principal_role_id'], ['role.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['user.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_cde_bi_job_grant_resource', 'cde_bi_job_grant', ['resource_type', 'resource_id'])
    op.create_index('ix_cde_bi_job_grant_user', 'cde_bi_job_grant', ['principal_user_id'])
    op.create_index('ix_cde_bi_job_grant_role', 'cde_bi_job_grant', ['principal_role_id'])
    op.create_table(
        'cde_bi_job_access_override',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('resource_type', sa.String(length=16), nullable=False),
        sa.Column('resource_id', sa.String(length=36), nullable=False),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("resource_type IN ('job', 'collection')", name='ck_cde_bi_job_override_resource'),
        sa.ForeignKeyConstraint(['created_by'], ['user.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('resource_type', 'resource_id', name='uq_cde_bi_job_override'),
    )


def downgrade():
    for table in ('cde_bi_job_access_override', 'cde_bi_job_grant', 'cde_bi_job_limit', 'cde_bi_job_trash',
                  'cde_bi_job_user_state', 'cde_bi_job_tag', 'cde_bi_job_placement', 'cde_bi_job_collection'):
        op.drop_table(table)
