##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Let one schedule table serve every Data Developer unattended run.

A schedule was for a pipeline.  Change capture flows and replication
observation run unattended on the same machinery, so a schedule now has a
``kind`` (pipeline, capture or replication) and names its ``subject`` (the
pipeline, the flow or the server) and the subject's version.  Existing rows are
pipelines.  The unique rule (one schedule per user and subject) is kept: pipeline and flow ids are UUIDs and a server's id is a number, so they cannot meet. The kind is checked in code.

Revision ID: cde_dd_schedule_kinds_v1
Revises: cde_dd_etl_schedule_v1
Create Date: 2026-12-28
"""

from alembic import op
import sqlalchemy as sa


revision = 'cde_dd_schedule_kinds_v1'
down_revision = 'cde_dd_etl_schedule_v1'
branch_labels = None
depends_on = None

TABLE = 'cde_dd_etl_schedule'


def upgrade():
    # Plain statements, not a batch copy: the table is referenced by delegations and occurrences, and SQLite's copy-and-drop would delete them.
    op.execute('ALTER TABLE %s RENAME COLUMN pipeline_id TO subject_id' % TABLE)
    op.execute('ALTER TABLE %s RENAME COLUMN pipeline_version TO subject_version' % TABLE)
    op.add_column(TABLE, sa.Column('kind', sa.String(length=16), nullable=False, server_default='pipeline'))


def downgrade():
    # Schedules of captures and replication have no place in the old shape; their delegations and occurrences go with them.
    op.execute("DELETE FROM %s WHERE kind <> 'pipeline'" % TABLE)
    op.execute('ALTER TABLE %s DROP COLUMN kind' % TABLE)
    op.execute('ALTER TABLE %s RENAME COLUMN subject_version TO pipeline_version' % TABLE)
    op.execute('ALTER TABLE %s RENAME COLUMN subject_id TO pipeline_id' % TABLE)
