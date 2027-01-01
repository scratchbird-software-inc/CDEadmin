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


UNIQUE = 'uq_cde_dd_etl_schedule_pipeline'


def rename(*pairs):
    # Firebird, the normal configuration store, words this differently and refuses to rename a column that a unique rule uses, so the rule is
    # taken off and put back. SQLite renames the column inside the rule by itself and cannot drop a rule without copying the table.
    firebird = op.get_bind().dialect.name.startswith('firebird')
    if firebird:
        op.drop_constraint(UNIQUE, TABLE, type_='unique')
    for old, new in pairs:
        op.execute('ALTER TABLE %s %s %s TO %s' % (TABLE, 'ALTER COLUMN' if firebird else 'RENAME COLUMN', old, new))
    if firebird:
        op.create_unique_constraint(UNIQUE, TABLE, ['user_id', pairs[0][1]])


def upgrade():
    # Plain statements, not a batch copy: the table is referenced by delegations and occurrences, and SQLite's copy-and-drop would delete them.
    rename(('pipeline_id', 'subject_id'), ('pipeline_version', 'subject_version'))
    op.add_column(TABLE, sa.Column('kind', sa.String(length=16), nullable=False, server_default='pipeline'))


def downgrade():
    # Schedules of captures and replication have no place in the old shape; their delegations and occurrences go with them.
    op.execute("DELETE FROM %s WHERE kind <> 'pipeline'" % TABLE)
    op.drop_column(TABLE, 'kind')
    rename(('subject_id', 'pipeline_id'), ('subject_version', 'pipeline_version'))
