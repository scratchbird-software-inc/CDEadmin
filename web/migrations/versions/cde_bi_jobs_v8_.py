##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add the user's own AI provider records for Analytics drafting.

Docs: docs/ANALYTICS_MODULE.md (AN-AI-01, phase 6).  A record names a provider family, a base address and models; it never holds a key.  Bumps SCHEMA_VERSION to 69.

Revision ID: cde_bi_jobs_v8
Revises: cde_bi_jobs_v7
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v8'
down_revision = 'cde_bi_jobs_v7'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_ai_provider',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('slug', sa.String(length=40), nullable=False),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'slug', name='uq_cde_bi_ai_provider'),
    )


def downgrade():
    op.drop_table('cde_bi_ai_provider')
