##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add signed embeds of BI jobs: the embed, its signing keys, its one-time token ids and its daily counts.

Docs: docs/ANALYTICS_MODULE.md (AN-DLV-08 to AN-DLV-10, AD-5, phase 6).  An embed is created disabled; a person with manage access enables it.
Bumps SCHEMA_VERSION to 67.

Revision ID: cde_bi_jobs_v6
Revises: cde_bi_jobs_v5
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v6'
down_revision = 'cde_bi_jobs_v5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_job_embed',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('job_id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=256), nullable=False),
        sa.Column('target_kind', sa.String(length=16), nullable=False),
        sa.Column('target_name', sa.String(length=256), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('disabled_reason', sa.String(length=48), nullable=True),
        sa.Column('switched_by', sa.Integer(), nullable=True),
        sa.Column('switched_at', sa.DateTime(), nullable=True),
        sa.Column('expires_at', sa.DateTime(), nullable=True),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['job_id'], ['cde_bi_job.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('job_id', 'name', name='uq_cde_bi_job_embed_name'),
        sa.CheckConstraint("target_kind IN ('display', 'dashboard')", name='ck_cde_bi_job_embed_target'),
        sa.CheckConstraint("status IN ('disabled', 'enabled', 'revoked')", name='ck_cde_bi_job_embed_status'),
    )
    op.create_index('ix_cde_bi_job_embed_job', 'cde_bi_job_embed', ['job_id'])
    op.create_table(
        'cde_bi_job_embed_key',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('embed_id', sa.String(length=36), nullable=False),
        sa.Column('kid', sa.String(length=32), nullable=False),
        sa.Column('slot', sa.String(length=16), nullable=False),
        sa.Column('key_id', sa.String(length=64), nullable=False),
        sa.Column('encrypted_value', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['embed_id'], ['cde_bi_job_embed.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('embed_id', 'kid', name='uq_cde_bi_job_embed_key'),
        sa.CheckConstraint("slot IN ('current', 'previous')", name='ck_cde_bi_job_embed_key_slot'),
    )
    op.create_table(
        'cde_bi_job_embed_jti',
        sa.Column('embed_id', sa.String(length=36), nullable=False),
        sa.Column('jti', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['embed_id'], ['cde_bi_job_embed.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('embed_id', 'jti'),
    )
    op.create_table(
        'cde_bi_job_embed_day',
        sa.Column('embed_id', sa.String(length=36), nullable=False),
        sa.Column('day', sa.String(length=10), nullable=False),
        sa.Column('views', sa.Integer(), nullable=False),
        sa.Column('runs', sa.Integer(), nullable=False),
        sa.Column('errors', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['embed_id'], ['cde_bi_job_embed.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('embed_id', 'day'),
    )


def downgrade():
    op.drop_table('cde_bi_job_embed_day')
    op.drop_table('cde_bi_job_embed_jti')
    op.drop_table('cde_bi_job_embed_key')
    op.drop_index('ix_cde_bi_job_embed_job', table_name='cde_bi_job_embed')
    op.drop_table('cde_bi_job_embed')
