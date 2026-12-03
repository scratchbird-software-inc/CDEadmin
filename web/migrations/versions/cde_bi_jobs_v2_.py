##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Add the Git settings of BI jobs (application default, project setting, project override).

Docs: docs/ANALYTICS_JOB_MODEL.md (section 8).  One row holds the settings of one scope; the most specific scope wins per key.
Bumps SCHEMA_VERSION to 63.

Revision ID: cde_bi_jobs_v2
Revises: cde_bi_jobs_v1
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_bi_jobs_v2'
down_revision = 'cde_bi_jobs_v1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cde_bi_git_setting',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('scope', sa.String(length=16), nullable=False),
        sa.Column('scope_ref', sa.String(length=80), nullable=False),
        sa.Column('settings_json', sa.Text(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "scope IN ('application', 'project', 'project_override')",
            name='ck_cde_bi_git_setting_scope'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('scope', 'scope_ref', name='uq_cde_bi_git_setting'),
    )


def downgrade():
    op.drop_table('cde_bi_git_setting')
