##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add the per-user Git credentials of BI jobs.

Docs: docs/ANALYTICS_JOB_MODEL.md (section 8).  A credential belongs to one user and one Git host; its secret is stored encrypted with the key
derived from the user's configuration vault and is never returned by any API.  Bumps SCHEMA_VERSION to 64.

Revision ID: cde_bi_jobs_v3
Revises: cde_bi_jobs_v2
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v3'
down_revision = 'cde_bi_jobs_v2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_git_credential',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('host', sa.String(length=255), nullable=False),
        sa.Column('username', sa.String(length=256), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('secret', sa.String(), nullable=False),            # the model stores it encrypted (PgAdminDbBinaryString)
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("kind IN ('token', 'password')", name='ck_cde_bi_git_credential_kind'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'host', name='uq_cde_bi_git_credential'),
    )


def downgrade():
    op.drop_table('cde_bi_git_credential')
