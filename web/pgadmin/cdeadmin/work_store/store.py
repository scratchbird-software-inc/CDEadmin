##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Project Manager's local store, ``work.fdb`` (docs/PROJECT_MANAGER.md PM-D14, section 10).

A separate local Firebird file beside the design store, so operational data (assets, and later
incidents and work items) is kept apart from designs and from the configuration database. It holds
no credentials. Git never holds it; an export is available instead.

This module owns the file, its schema and the connection plumbing. What the tables mean is in the
modules that use them (``assets.py`` for the asset registry).
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.firebird_connection import (
    Connection, open_database, table_names,
)

SCHEMA_VERSION = 11


class WorkStoreError(Exception):
    """A request the store refuses; the message says why and is safe to show."""

    code = 'work_store_refused'


class WorkStoreNotFound(WorkStoreError):
    code = 'work_store_not_found'


class WorkStoreConflict(WorkStoreError):
    """The row changed since the caller read it."""

    code = 'work_store_conflict'


def default_work_path() -> str:
    """Resolve ``work.fdb`` beside the design store."""
    explicit = os.environ.get('CDEADMIN_WORK_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('work.fdb'))


TABLES: tuple[tuple[str, str], ...] = (
    ('store_meta', """
    CREATE TABLE store_meta (
        meta_key    VARCHAR(80) NOT NULL PRIMARY KEY,
        meta_value  VARCHAR(400) NOT NULL
    )"""),
    ('asset_type', """
    CREATE TABLE asset_type (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        name         VARCHAR(80) NOT NULL,
        name_key     VARCHAR(80) NOT NULL UNIQUE,
        description  VARCHAR(400) DEFAULT '' NOT NULL,
        starter      SMALLINT DEFAULT 0 NOT NULL,
        fields_json  BLOB SUB_TYPE TEXT NOT NULL,
        created_at   VARCHAR(40) NOT NULL,
        updated_at   VARCHAR(40) NOT NULL,
        version      INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('asset', """
    CREATE TABLE asset (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        type_id      VARCHAR(36) NOT NULL REFERENCES asset_type(id),
        name         VARCHAR(200) NOT NULL,
        values_json  BLOB SUB_TYPE TEXT NOT NULL,
        version      INTEGER DEFAULT 1 NOT NULL,
        created_at   VARCHAR(40) NOT NULL,
        created_by   INTEGER NOT NULL,
        updated_at   VARCHAR(40) NOT NULL,
        updated_by   INTEGER NOT NULL,
        deleted_at   VARCHAR(40)
    )"""),
    ('asset_history', """
    CREATE TABLE asset_history (
        id             VARCHAR(36) NOT NULL PRIMARY KEY,
        asset_id       VARCHAR(36) NOT NULL REFERENCES asset(id),
        version        INTEGER NOT NULL,
        changed_at     VARCHAR(40) NOT NULL,
        changed_by     INTEGER NOT NULL,
        action         VARCHAR(20) NOT NULL,
        changes_json   BLOB SUB_TYPE TEXT NOT NULL,
        snapshot_json  BLOB SUB_TYPE TEXT NOT NULL,
        batch_id       VARCHAR(36),
        UNIQUE (asset_id, version)
    )"""),
    ('backup_record', """
    CREATE TABLE backup_record (
        id            VARCHAR(36) NOT NULL PRIMARY KEY,
        user_id       INTEGER NOT NULL,
        server_id     INTEGER NOT NULL,
        database_name VARCHAR(200) DEFAULT '' NOT NULL,
        kind          VARCHAR(20) NOT NULL,
        result        VARCHAR(10) NOT NULL,
        source        VARCHAR(10) NOT NULL,
        happened_at   VARCHAR(40) NOT NULL,
        detail        VARCHAR(400) DEFAULT '' NOT NULL
    )"""),
    ('environment_path', """
    CREATE TABLE environment_path (
        user_id   INTEGER NOT NULL,
        step_no   INTEGER NOT NULL,
        name      VARCHAR(32) NOT NULL,
        PRIMARY KEY (user_id, step_no)
    )"""),
    ('incident', """
    CREATE TABLE incident (
        id               VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id         INTEGER NOT NULL,
        title            VARCHAR(200) NOT NULL,
        severity         VARCHAR(10) NOT NULL,
        state            VARCHAR(14) NOT NULL,
        origin           VARCHAR(10) NOT NULL,
        alert_ref        VARCHAR(200) DEFAULT '' NOT NULL,
        server_id        INTEGER,
        asset            VARCHAR(200) DEFAULT '' NOT NULL,
        project          VARCHAR(80) DEFAULT '' NOT NULL,
        cause            VARCHAR(80) DEFAULT '' NOT NULL,
        started_at       VARCHAR(40) NOT NULL,
        acknowledged_at  VARCHAR(40),
        mitigated_at     VARCHAR(40),
        resolved_at      VARCHAR(40),
        created_at       VARCHAR(40) NOT NULL,
        updated_at       VARCHAR(40) NOT NULL,
        version          INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('incident_event', """
    CREATE TABLE incident_event (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        incident_id  VARCHAR(36) NOT NULL REFERENCES incident(id),
        occurred_at  VARCHAR(40) NOT NULL,
        actor_id     INTEGER NOT NULL,
        kind         VARCHAR(10) NOT NULL,
        state        VARCHAR(14) DEFAULT '' NOT NULL,
        text         VARCHAR(2000) DEFAULT '' NOT NULL
    )"""),
    ('work_item', """
    CREATE TABLE work_item (
        id            VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id      INTEGER NOT NULL,
        title         VARCHAR(200) NOT NULL,
        description   VARCHAR(2000) DEFAULT '' NOT NULL,
        kind          VARCHAR(12) NOT NULL,
        status        VARCHAR(12) NOT NULL,
        assignee      VARCHAR(80) DEFAULT '' NOT NULL,
        due_on        VARCHAR(10),
        labels        VARCHAR(200) DEFAULT '' NOT NULL,
        link_kind     VARCHAR(20) DEFAULT '' NOT NULL,
        link_id       VARCHAR(200) DEFAULT '' NOT NULL,
        created_at    VARCHAR(40) NOT NULL,
        updated_at    VARCHAR(40) NOT NULL,
        completed_at  VARCHAR(40),
        version       INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('runbook_link', """
    CREATE TABLE runbook_link (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id     INTEGER NOT NULL,
        target_kind  VARCHAR(12) NOT NULL,
        target       VARCHAR(200) NOT NULL,
        project_id   VARCHAR(80) NOT NULL,
        asset_id     VARCHAR(80) NOT NULL,
        title        VARCHAR(200) NOT NULL,
        is_default   SMALLINT DEFAULT 0 NOT NULL,
        created_at   VARCHAR(40) NOT NULL
    )"""),
    ('oncall_shift', """
    CREATE TABLE oncall_shift (
        id         VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id   INTEGER NOT NULL,
        person     VARCHAR(80) NOT NULL,
        starts_at  VARCHAR(40) NOT NULL,
        ends_at    VARCHAR(40) NOT NULL,
        note       VARCHAR(400) DEFAULT '' NOT NULL
    )"""),
    ('handover_entry', """
    CREATE TABLE handover_entry (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id     INTEGER NOT NULL,
        author       VARCHAR(80) NOT NULL,
        written_at   VARCHAR(40) NOT NULL,
        happened     VARCHAR(2000) DEFAULT '' NOT NULL,
        still_open   VARCHAR(2000) DEFAULT '' NOT NULL,
        next_person  VARCHAR(2000) DEFAULT '' NOT NULL
    )"""),
    ('people_source', """
    CREATE TABLE people_source (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        name         VARCHAR(120) NOT NULL,
        kind         VARCHAR(12) NOT NULL,
        connection_ref VARCHAR(200) DEFAULT '' NOT NULL,
        object_name  VARCHAR(300) DEFAULT '' NOT NULL,
        mapping_json BLOB SUB_TYPE TEXT,
        full_sync    SMALLINT DEFAULT 0 NOT NULL,
        last_sync_at VARCHAR(40),
        last_result  VARCHAR(400) DEFAULT '' NOT NULL,
        created_at   VARCHAR(40) NOT NULL
    )"""),
    ('person', """
    CREATE TABLE person (
        id             VARCHAR(36) NOT NULL PRIMARY KEY,
        display_name   VARCHAR(160) NOT NULL,
        name_key       VARCHAR(160) NOT NULL,
        email          VARCHAR(200) DEFAULT '' NOT NULL,
        title          VARCHAR(160) DEFAULT '' NOT NULL,
        phone          VARCHAR(60) DEFAULT '' NOT NULL,
        kind           VARCHAR(12) NOT NULL,
        status         VARCHAR(10) NOT NULL,
        robin_user_id  INTEGER,
        manager_id     VARCHAR(36),
        source_id      VARCHAR(36),
        external_id    VARCHAR(200) DEFAULT '' NOT NULL,
        capacity_hours INTEGER DEFAULT 40 NOT NULL,
        timezone       VARCHAR(60) DEFAULT '' NOT NULL,
        created_at     VARCHAR(40) NOT NULL,
        updated_at     VARCHAR(40) NOT NULL,
        version        INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('team', """
    CREATE TABLE team (
        id          VARCHAR(36) NOT NULL PRIMARY KEY,
        name        VARCHAR(120) NOT NULL,
        name_key    VARCHAR(120) NOT NULL,
        kind        VARCHAR(12) NOT NULL,
        description VARCHAR(400) DEFAULT '' NOT NULL,
        parent_id   VARCHAR(36),
        lead_id     VARCHAR(36),
        source_id   VARCHAR(36),
        created_at  VARCHAR(40) NOT NULL,
        updated_at  VARCHAR(40) NOT NULL,
        version     INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('team_member', """
    CREATE TABLE team_member (
        team_id   VARCHAR(36) NOT NULL,
        person_id VARCHAR(36) NOT NULL,
        role      VARCHAR(10) NOT NULL,
        added_at  VARCHAR(40) NOT NULL,
        PRIMARY KEY (team_id, person_id)
    )"""),
    ('tracker_link', """
    CREATE TABLE tracker_link (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id     INTEGER NOT NULL,
        tracker      VARCHAR(30) NOT NULL,
        issue_key    VARCHAR(200) NOT NULL,
        url          VARCHAR(500) NOT NULL,
        title        VARCHAR(500) DEFAULT '' NOT NULL,
        status       VARCHAR(100) DEFAULT '' NOT NULL,
        assignee     VARCHAR(200) DEFAULT '' NOT NULL,
        priority     VARCHAR(100) DEFAULT '' NOT NULL,
        remote_updated VARCHAR(40) DEFAULT '' NOT NULL,
        snapshot_at  VARCHAR(40) DEFAULT '' NOT NULL,
        last_error   VARCHAR(300) DEFAULT '' NOT NULL,
        link_kind    VARCHAR(20) DEFAULT '' NOT NULL,
        link_id      VARCHAR(200) DEFAULT '' NOT NULL,
        created_at   VARCHAR(40) NOT NULL
    )"""),
    ('runbook_doc', """
    CREATE TABLE runbook_doc (
        id          VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id    INTEGER NOT NULL,
        title       VARCHAR(200) NOT NULL,
        summary     VARCHAR(1000) DEFAULT '' NOT NULL,
        status      VARCHAR(12) NOT NULL,
        created_at  VARCHAR(40) NOT NULL,
        updated_at  VARCHAR(40) NOT NULL,
        version     INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('runbook_step', """
    CREATE TABLE runbook_step (
        id          VARCHAR(36) NOT NULL PRIMARY KEY,
        runbook_id  VARCHAR(36) NOT NULL,
        seq         INTEGER NOT NULL,
        body        VARCHAR(2000) NOT NULL,
        expect      VARCHAR(500) DEFAULT '' NOT NULL
    )"""),
    ('plan_item', """
    CREATE TABLE plan_item (
        id          VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id    INTEGER NOT NULL,
        kind        VARCHAR(12) NOT NULL,
        title       VARCHAR(200) NOT NULL,
        label       VARCHAR(60) DEFAULT '' NOT NULL,
        starts_on   VARCHAR(10) NOT NULL,
        ends_on     VARCHAR(10) NOT NULL,
        status      VARCHAR(20) NOT NULL,
        project     VARCHAR(80) DEFAULT '' NOT NULL,
        parent_id   VARCHAR(36) DEFAULT '' NOT NULL,
        progress    SMALLINT DEFAULT 0 NOT NULL,
        assignee    VARCHAR(80) DEFAULT '' NOT NULL,
        hours       NUMERIC(9, 2) DEFAULT 0 NOT NULL,
        notes       VARCHAR(1000) DEFAULT '' NOT NULL,
        created_at  VARCHAR(40) NOT NULL,
        updated_at  VARCHAR(40) NOT NULL,
        version     INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('plan_dependency', """
    CREATE TABLE plan_dependency (
        id         VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id   INTEGER NOT NULL,
        before_id  VARCHAR(36) NOT NULL,
        after_id   VARCHAR(36) NOT NULL,
        created_at VARCHAR(40) NOT NULL
    )"""),
    ('oncall_rotation', """
    CREATE TABLE oncall_rotation (
        id          VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id    INTEGER NOT NULL,
        name        VARCHAR(80) NOT NULL,
        tier        SMALLINT DEFAULT 1 NOT NULL,
        people_json BLOB SUB_TYPE TEXT NOT NULL,
        shift_hours INTEGER DEFAULT 168 NOT NULL,
        anchor_at   VARCHAR(40) NOT NULL,
        enabled     SMALLINT DEFAULT 1 NOT NULL,
        created_at  VARCHAR(40) NOT NULL,
        version     INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('oncall_override', """
    CREATE TABLE oncall_override (
        id          VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id    INTEGER NOT NULL,
        rotation_id VARCHAR(36) NOT NULL,
        person      VARCHAR(80) NOT NULL,
        starts_at   VARCHAR(40) NOT NULL,
        ends_at     VARCHAR(40) NOT NULL,
        kind        VARCHAR(10) DEFAULT 'override' NOT NULL,
        reason      VARCHAR(300) DEFAULT '' NOT NULL,
        created_by  INTEGER NOT NULL,
        created_at  VARCHAR(40) NOT NULL
    )"""),
    ('escalation_policy', """
    CREATE TABLE escalation_policy (
        id         VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id   INTEGER NOT NULL,
        name       VARCHAR(80) NOT NULL,
        steps_json BLOB SUB_TYPE TEXT NOT NULL,
        is_default SMALLINT DEFAULT 0 NOT NULL,
        created_at VARCHAR(40) NOT NULL,
        version    INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('escalation_event', """
    CREATE TABLE escalation_event (
        incident_id VARCHAR(36) NOT NULL,
        tier        SMALLINT NOT NULL,
        policy_id   VARCHAR(36) NOT NULL,
        escalated_at VARCHAR(40) NOT NULL,
        person      VARCHAR(80) DEFAULT '' NOT NULL,
        PRIMARY KEY (incident_id, tier)
    )"""),
    ('pm_schedule', """
    CREATE TABLE pm_schedule (
        id            VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id      INTEGER NOT NULL,
        job           VARCHAR(30) NOT NULL,
        target        VARCHAR(200) DEFAULT '' NOT NULL,
        every_minutes INTEGER NOT NULL,
        enabled       SMALLINT DEFAULT 1 NOT NULL,
        next_run_at   VARCHAR(40) NOT NULL,
        last_run_at   VARCHAR(40) DEFAULT '' NOT NULL,
        last_ok       SMALLINT DEFAULT 1 NOT NULL,
        last_result   VARCHAR(500) DEFAULT '' NOT NULL,
        late          SMALLINT DEFAULT 0 NOT NULL,
        created_at    VARCHAR(40) NOT NULL,
        version       INTEGER DEFAULT 1 NOT NULL
    )"""),
    ('asset_connection', """
    CREATE TABLE asset_connection (
        asset_id        VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id        INTEGER NOT NULL,
        connection_id   VARCHAR(200) NOT NULL,
        linked_at       VARCHAR(40) NOT NULL,
        checked_at      VARCHAR(40) DEFAULT '' NOT NULL,
        check_up        SMALLINT DEFAULT 0 NOT NULL,
        check_state     VARCHAR(30) DEFAULT '' NOT NULL,
        check_message   VARCHAR(500) DEFAULT '' NOT NULL
    )"""),
    ('share_grant', """
    CREATE TABLE share_grant (
        id             VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_id       INTEGER NOT NULL,
        kind           VARCHAR(20) NOT NULL,
        resource_id    VARCHAR(200) NOT NULL,
        principal_kind VARCHAR(10) NOT NULL,
        principal_id   VARCHAR(80) NOT NULL,
        level          VARCHAR(10) NOT NULL,
        created_by     INTEGER NOT NULL,
        created_at     VARCHAR(40) NOT NULL
    )"""),
    ('asset_import_batch', """
    CREATE TABLE asset_import_batch (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        type_id      VARCHAR(36) NOT NULL REFERENCES asset_type(id),
        imported_at  VARCHAR(40) NOT NULL,
        imported_by  INTEGER NOT NULL,
        key_column   VARCHAR(200),
        added        INTEGER NOT NULL,
        updated      INTEGER NOT NULL,
        skipped      INTEGER NOT NULL,
        undone_at    VARCHAR(40)
    )"""),
)

INDEXES: tuple[tuple[str, str], ...] = (
    ('idx_backup_record', 'CREATE INDEX idx_backup_record ON backup_record(user_id, server_id, happened_at)'),
    ('idx_incident_owner', 'CREATE INDEX idx_incident_owner ON incident(owner_id, started_at)'),
    ('idx_incident_event', 'CREATE INDEX idx_incident_event ON incident_event(incident_id, occurred_at)'),
    ('idx_work_item', 'CREATE INDEX idx_work_item ON work_item(owner_id, status, due_on)'),
    ('idx_work_item_link', 'CREATE INDEX idx_work_item_link ON work_item(link_kind, link_id)'),
    ('idx_runbook_target', 'CREATE INDEX idx_runbook_target ON runbook_link(owner_id, target_kind, target)'),
    ('idx_oncall', 'CREATE INDEX idx_oncall ON oncall_shift(owner_id, starts_at)'),
    ('idx_handover', 'CREATE INDEX idx_handover ON handover_entry(owner_id, written_at)'),
    ('idx_person_name', 'CREATE INDEX idx_person_name ON person(name_key)'),
    ('idx_person_manager', 'CREATE INDEX idx_person_manager ON person(manager_id)'),
    ('idx_person_source', 'CREATE INDEX idx_person_source ON person(source_id, external_id)'),
    ('idx_team_parent', 'CREATE INDEX idx_team_parent ON team(parent_id)'),
    ('idx_member_person', 'CREATE INDEX idx_member_person ON team_member(person_id)'),
    ('idx_tracker_owner', 'CREATE INDEX idx_tracker_owner ON tracker_link(owner_id, link_kind, link_id)'),
    ('idx_runbook_step', 'CREATE INDEX idx_runbook_step ON runbook_step(runbook_id, seq)'),
    ('idx_plan_owner', 'CREATE INDEX idx_plan_owner ON plan_item(owner_id, kind, starts_on)'),
    ('idx_plan_dep', 'CREATE INDEX idx_plan_dep ON plan_dependency(owner_id, before_id)'),
    ('idx_override_rotation', 'CREATE INDEX idx_override_rotation ON oncall_override(rotation_id, starts_at)'),
    ('idx_schedule_next', 'CREATE INDEX idx_schedule_next ON pm_schedule(enabled, next_run_at)'),
    ('idx_assetconn_connection', 'CREATE INDEX idx_assetconn_connection ON asset_connection(connection_id)'),
    ('idx_grant_resource', 'CREATE INDEX idx_grant_resource ON share_grant(kind, resource_id)'),
    ('idx_grant_principal', 'CREATE INDEX idx_grant_principal ON share_grant(principal_kind, principal_id)'),
    ('idx_asset_type', 'CREATE INDEX idx_asset_type ON asset(type_id, deleted_at)'),
    ('idx_asset_history_asset', 'CREATE INDEX idx_asset_history_asset ON asset_history(asset_id, version)'),
    ('idx_asset_history_batch', 'CREATE INDEX idx_asset_history_batch ON asset_history(batch_id)'),
)


def _apply_schema(conn: Connection) -> None:
    have = table_names(conn)
    for name, ddl in TABLES:
        if name not in have:
            conn.execute(ddl)
    conn.commit()
    existing = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
    for name, ddl in INDEXES:
        if name not in existing:
            conn.execute(ddl)
    conn.commit()
    conn.upsert('store_meta', {'meta_key': 'schema_version'}, {'meta_value': str(SCHEMA_VERSION)})
    conn.commit()


class WorkStore:
    """The file and its connections. One writer at a time per process."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = str(db_path) if db_path is not None else default_work_path()
        self._lock = threading.RLock()
        self._initialized = False

    def _connect(self) -> Connection:
        conn, _created = open_database(self.db_path)
        if not self._initialized:
            try:
                _apply_schema(conn)
            except Exception:
                conn.close()
                raise
            self._initialized = True
        return conn

    def run(self, work: Callable[[Connection], Any], *, write: bool = False) -> Any:
        """Run ``work`` on a connection. A write commits only if ``work`` returns; an error rolls it all back."""
        with self._lock:
            conn = self._connect()
            try:
                result = work(conn)
                if write:
                    conn.commit()
                return result
            except Exception:
                try:
                    conn.rollback()
                except Exception:  # noqa: BLE001
                    pass
                raise
            finally:
                conn.close()

    def meta(self, key: str) -> str | None:
        row = self.run(lambda c: c.execute('SELECT meta_value FROM store_meta WHERE meta_key = ?', (key,)).fetchone())
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        self.run(lambda c: c.upsert('store_meta', {'meta_key': key}, {'meta_value': value}), write=True)
