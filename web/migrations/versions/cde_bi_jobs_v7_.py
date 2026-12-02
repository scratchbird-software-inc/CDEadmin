##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add the publication of BI job dashboards to the dashboard server, and the devices that show them.

Docs: docs/ANALYTICS_MODULE.md (AN-DASH-10, AN-DLV-12, phase 6).  A publication is created disabled; a person with manage access enables it.  A device keeps only
the hash of its token.  Bumps SCHEMA_VERSION to 68.

Revision ID: cde_bi_jobs_v7
Revises: cde_bi_jobs_v6
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v7'
down_revision = 'cde_bi_jobs_v6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_job_publication',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('publisher_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('dashboard_name', sa.String(length=256), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('disabled_reason', sa.String(length=48), nullable=True),
        sa.Column('switched_by', sa.Integer(), nullable=True),
        sa.Column('switched_at', sa.DateTime(), nullable=True),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['publisher_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('job_id', 'name', name='uq_cde_bi_job_publication_name'),
        sa.CheckConstraint("status IN ('disabled', 'enabled')", name='ck_cde_bi_job_publication_status'),
    )
    op.create_index('ix_cde_bi_job_publication_job', 'cde_bi_job_publication', ['job_id'])
    op.create_table(
        'cde_bi_job_device',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('publication_id', sa.String(length=36), nullable=False),
        sa.Column('label', sa.String(length=128), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('token_prefix', sa.String(length=12), nullable=False),
        sa.Column('filters', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(), nullable=True),
        sa.Column('views', sa.Integer(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['publication_id'], ['cde_bi_job_publication.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash', name='uq_cde_bi_job_device_token'),
    )
    op.create_index('ix_cde_bi_job_device_publication', 'cde_bi_job_device', ['publication_id'])


def downgrade():
    op.drop_index('ix_cde_bi_job_device_publication', table_name='cde_bi_job_device')
    op.drop_table('cde_bi_job_device')
    op.drop_index('ix_cde_bi_job_publication_job', table_name='cde_bi_job_publication')
    op.drop_table('cde_bi_job_publication')
