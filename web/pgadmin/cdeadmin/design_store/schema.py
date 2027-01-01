##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Firebird schema for the ScratchBird Studio design store (designs.fdb).

Owner decisions, 2026-11-10:
- A1: UUIDv7 identifiers for design, element, binding and resource_identity.
- A2: Separate ``designs.fdb`` in ``DATA_DIR`` (Firebird since 2026-11-29;
  it was a SQLite ``designs.db``), portable SQL schema.
- A3: Layout stays inside ``ddn_text`` (no separate layout_text column).
- A4: ``asset_blob`` table in ``designs.fdb``, content-addressed by SHA-256,
  16 MiB cap, linked via ``design_asset``.
- A5: ``binding`` table is authoritative for state (valid/suspect/unknown);
  SBN carries the target reference.
- A6: Mark bindings ``suspect`` on target rename/drop until confirmed.
- A7: Keep every saved version (no automatic draft pruning).
- A8: BI alerts and embeds remain runtime tables outside the design store.
"""

from __future__ import annotations

DESIGN_KINDS = (
    'erd',
    'cube',
    'question',
    'dashboard',
    'screen',
    'screen_flow',
    'monitoring_dashboard',
)

SAVE_POINT_STATUSES = (
    'draft',
    'in_progress',
    'in_review',
    'accepted',
)

BINDING_STATES = (
    'valid',
    'suspect',
    'unknown',
)

TARGET_KINDS = (
    'resource',
    'element',
    'question',
    'measure',
    'dashboard',
    'collector',
)

GIT_SYNC_STATES = (
    'synced',
    'modified',
    'out_of_sync',
    'conflict',
)

MAX_BLOB_BYTES = 16 * 1024 * 1024  # 16 MiB (Owner decision A4): screenshots

#: Attachments (docs/ATTACHMENTS.md AT-D5, AT-D8) have their own limit in the
#: same table; the table's own check is the larger of the two and each use
#: applies its own limit in code.  50 MiB, in the same unit as the cap above.
MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024

#: Schema version recorded in ``store_meta``; bump with each added step.
SCHEMA_VERSION = 5

#: Page size for new files.  Compound unique keys over UTF-8 text need the
#: larger index key limit this gives (4 KiB instead of 2 KiB).
PAGE_SIZE = 16384

_KINDS_SQL = ', '.join(f"'{kind}'" for kind in DESIGN_KINDS)
_STATUS_SQL = ', '.join(f"'{status}'" for status in SAVE_POINT_STATUSES)
_BINDING_STATE_SQL = ', '.join(f"'{state}'" for state in BINDING_STATES)
_TARGET_KIND_SQL = ', '.join(f"'{kind}'" for kind in TARGET_KINDS)
_SYNC_SQL = ', '.join(f"'{state}'" for state in GIT_SYNC_STATES)

#: Tables in dependency order: (name, DDL).  ``ddn_text`` and report columns
#: are text BLOBs because VARCHAR is limited to 32 KB in Firebird.  Times are
#: ISO-8601 UTC strings, as before, so stored values are portable.
TABLES: tuple[tuple[str, str], ...] = (
    ('store_meta', """
    CREATE TABLE store_meta (
        meta_key    VARCHAR(80) NOT NULL PRIMARY KEY,
        meta_value  VARCHAR(400) NOT NULL
    )"""),
    ('design', f"""
    CREATE TABLE design (
        id              VARCHAR(36) NOT NULL PRIMARY KEY,
        kind            VARCHAR(30) NOT NULL
                        CHECK (kind IN ({_KINDS_SQL})),
        project_id      VARCHAR(100) NOT NULL,
        key             VARCHAR(200) NOT NULL,
        title           VARCHAR(400) NOT NULL,
        active_version  INTEGER,
        head_version    INTEGER NOT NULL CHECK (head_version >= 1),
        created_by      INTEGER NOT NULL,
        created_at      VARCHAR(40) NOT NULL,
        updated_by      INTEGER NOT NULL,
        updated_at      VARCHAR(40) NOT NULL,
        UNIQUE (project_id, key)
    )"""),
    ('design_version', f"""
    CREATE TABLE design_version (
        design_id       VARCHAR(36) NOT NULL
                        REFERENCES design(id) ON DELETE CASCADE,
        version         INTEGER NOT NULL CHECK (version >= 1),
        base_version    INTEGER,
        status          VARCHAR(20) NOT NULL
                        CHECK (status IN ({_STATUS_SQL})),
        ddn_text        BLOB SUB_TYPE TEXT NOT NULL,
        ddn_sha256      VARCHAR(64) NOT NULL,
        dialect_version VARCHAR(40) DEFAULT 'sbnd_v1.00' NOT NULL,
        note            VARCHAR(8000) DEFAULT '' NOT NULL,
        actor_id        INTEGER NOT NULL,
        saved_at        VARCHAR(40) NOT NULL,
        origin          VARCHAR(200) DEFAULT 'local' NOT NULL,
        loss_report     BLOB SUB_TYPE TEXT,
        PRIMARY KEY (design_id, version)
    )"""),
    ('acceptance', """
    CREATE TABLE acceptance (
        design_id       VARCHAR(36) NOT NULL,
        version         INTEGER NOT NULL,
        accepted_by     INTEGER NOT NULL,
        accepted_at     VARCHAR(40) NOT NULL,
        approval_ref    VARCHAR(400),
        returned_by     INTEGER,
        returned_at     VARCHAR(40),
        return_status   VARCHAR(20)
                        CHECK (return_status IS NULL OR
                               return_status IN ('in_review', 'in_progress')),
        PRIMARY KEY (design_id, version),
        FOREIGN KEY (design_id, version)
            REFERENCES design_version(design_id, version) ON DELETE CASCADE
    )"""),
    ('element', """
    CREATE TABLE element (
        id              VARCHAR(36) NOT NULL PRIMARY KEY,
        design_id       VARCHAR(36) NOT NULL
                        REFERENCES design(id) ON DELETE CASCADE,
        role            VARCHAR(100) NOT NULL,
        name            VARCHAR(400) NOT NULL,
        first_version   INTEGER NOT NULL CHECK (first_version >= 1),
        removed_version INTEGER,
        UNIQUE (design_id, id)
    )"""),
    ('binding', f"""
    CREATE TABLE binding (
        id                        VARCHAR(36) NOT NULL PRIMARY KEY,
        design_id                 VARCHAR(36) NOT NULL
                                  REFERENCES design(id) ON DELETE CASCADE,
        element_id                VARCHAR(36) NOT NULL
                                  REFERENCES element(id) ON DELETE CASCADE,
        target_kind               VARCHAR(20) NOT NULL
                                  CHECK (target_kind IN ({_TARGET_KIND_SQL})),
        target_ref                VARCHAR(400) NOT NULL,
        target_engine             VARCHAR(60),
        target_endpoint_id        VARCHAR(100),
        target_database_target_id VARCHAR(100),
        state                     VARCHAR(10) NOT NULL
                                  CHECK (state IN ({_BINDING_STATE_SQL})),
        state_reason              VARCHAR(2000),
        confirmed_by              INTEGER,
        confirmed_at              VARCHAR(40),
        UNIQUE (design_id, element_id, target_kind, target_ref)
    )"""),
    ('catalog_binding_notice', """
    CREATE TABLE catalog_binding_notice (
        id                    VARCHAR(36) NOT NULL PRIMARY KEY,
        engine                VARCHAR(60) NOT NULL,
        endpoint_id           VARCHAR(100) NOT NULL,
        database_target_id    VARCHAR(100) NOT NULL,
        event_key             VARCHAR(400) NOT NULL,
        resource_digest       VARCHAR(64) NOT NULL,
        affected_bindings     INTEGER NOT NULL,
        created_at            VARCHAR(40) NOT NULL,
        UNIQUE (engine, endpoint_id, database_target_id, event_key)
    )"""),
    ('resource_identity', """
    CREATE TABLE resource_identity (
        id                 VARCHAR(36) NOT NULL PRIMARY KEY,
        engine             VARCHAR(60) NOT NULL,
        endpoint_id        VARCHAR(100) NOT NULL,
        database_target_id VARCHAR(100) NOT NULL,
        resource_kind      VARCHAR(100) NOT NULL,
        resource_id        VARCHAR(400) NOT NULL,
        previous_ids       BLOB SUB_TYPE TEXT,
        last_seen_at       VARCHAR(40) NOT NULL,
        UNIQUE (engine, endpoint_id, database_target_id, resource_id)
    )"""),
    ('design_dependency', """
    CREATE TABLE design_dependency (
        design_id            VARCHAR(36) NOT NULL,
        version              INTEGER NOT NULL,
        depends_on_design_id VARCHAR(36) NOT NULL
                             REFERENCES design(id),
        depends_on_version   INTEGER,
        PRIMARY KEY (design_id, version, depends_on_design_id),
        FOREIGN KEY (design_id, version)
            REFERENCES design_version(design_id, version) ON DELETE CASCADE
    )"""),
    ('target_deployment', """
    CREATE TABLE target_deployment (
        design_id          VARCHAR(36) NOT NULL
                           REFERENCES design(id) ON DELETE CASCADE,
        engine             VARCHAR(60) NOT NULL,
        endpoint_id        VARCHAR(100) NOT NULL,
        database_target_id VARCHAR(100) NOT NULL,
        deployed_version   INTEGER NOT NULL,
        plan_sha256        VARCHAR(64) NOT NULL,
        target_fingerprint VARCHAR(200) NOT NULL,
        applied_by         INTEGER NOT NULL,
        applied_at         VARCHAR(40) NOT NULL,
        PRIMARY KEY (design_id, engine, endpoint_id, database_target_id),
        FOREIGN KEY (design_id, deployed_version)
            REFERENCES design_version(design_id, version)
    )"""),
    ('git_link', f"""
    CREATE TABLE git_link (
        design_id           VARCHAR(36) NOT NULL PRIMARY KEY
                            REFERENCES design(id) ON DELETE CASCADE,
        repository          VARCHAR(1000) NOT NULL,
        path                VARCHAR(1000) NOT NULL,
        branch              VARCHAR(200) DEFAULT 'main' NOT NULL,
        last_pushed_version INTEGER,
        last_pushed_commit  VARCHAR(80),
        last_pushed_sha256  VARCHAR(64),
        last_pulled_commit  VARCHAR(80),
        last_pulled_sha256  VARCHAR(64),
        sync_state          VARCHAR(20) NOT NULL
                            CHECK (sync_state IN ({_SYNC_SQL}))
    )"""),
    ('asset_blob', f"""
    CREATE TABLE asset_blob (
        sha256      VARCHAR(64) NOT NULL PRIMARY KEY,
        media_type  VARCHAR(200) NOT NULL,
        bytes       BLOB SUB_TYPE BINARY NOT NULL,
        size        INTEGER NOT NULL,
        created_at  VARCHAR(40) NOT NULL,
        CONSTRAINT ck_asset_blob_size
            CHECK (size >= 0 AND size <= {MAX_ATTACHMENT_BYTES})
    )"""),
    ('design_asset', """
    CREATE TABLE design_asset (
        design_id   VARCHAR(36) NOT NULL,
        version     INTEGER NOT NULL,
        path        VARCHAR(400) NOT NULL,
        sha256      VARCHAR(64) NOT NULL REFERENCES asset_blob(sha256),
        PRIMARY KEY (design_id, version, path),
        FOREIGN KEY (design_id, version)
            REFERENCES design_version(design_id, version) ON DELETE CASCADE
    )"""),
    # -- BI library (schema version 2; owner decisions of 2026-11-29) ------
    ('library_collection', """
    CREATE TABLE library_collection (
        id             VARCHAR(36) NOT NULL PRIMARY KEY,
        project_id     VARCHAR(100) NOT NULL,
        parent_id      VARCHAR(36) REFERENCES library_collection(id),
        name           VARCHAR(200) NOT NULL,
        description    VARCHAR(2000) DEFAULT '' NOT NULL,
        kind           VARCHAR(10) DEFAULT 'shared' NOT NULL
                       CHECK (kind IN ('shared', 'personal')),
        owner_user_id  INTEGER,
        sort_order     INTEGER DEFAULT 0 NOT NULL,
        created_by     INTEGER NOT NULL,
        created_at     VARCHAR(40) NOT NULL,
        updated_by     INTEGER NOT NULL,
        updated_at     VARCHAR(40) NOT NULL,
        trashed_at     VARCHAR(40),
        trashed_by     INTEGER,
        trashed_with   VARCHAR(36)
    )"""),
    ('library_item', """
    CREATE TABLE library_item (
        design_id      VARCHAR(36) NOT NULL PRIMARY KEY
                       REFERENCES design(id) ON DELETE CASCADE,
        project_id     VARCHAR(100) NOT NULL,
        collection_id  VARCHAR(36) REFERENCES library_collection(id),
        sort_order     INTEGER DEFAULT 0 NOT NULL,
        pinned         SMALLINT DEFAULT 0 NOT NULL
                       CHECK (pinned IN (0, 1)),
        trashed_at     VARCHAR(40),
        trashed_by     INTEGER,
        trashed_from   VARCHAR(36),
        trashed_with   VARCHAR(36)
    )"""),
    ('library_tag', """
    CREATE TABLE library_tag (
        id             VARCHAR(36) NOT NULL PRIMARY KEY,
        project_id     VARCHAR(100) NOT NULL,
        name           VARCHAR(100) NOT NULL,
        created_by     INTEGER NOT NULL,
        created_at     VARCHAR(40) NOT NULL,
        UNIQUE (project_id, name)
    )"""),
    ('library_item_tag', """
    CREATE TABLE library_item_tag (
        design_id      VARCHAR(36) NOT NULL
                       REFERENCES design(id) ON DELETE CASCADE,
        tag_id         VARCHAR(36) NOT NULL
                       REFERENCES library_tag(id) ON DELETE CASCADE,
        PRIMARY KEY (design_id, tag_id)
    )"""),
    ('library_trash_limit', """
    CREATE TABLE library_trash_limit (
        project_id     VARCHAR(100) NOT NULL,
        user_id        INTEGER NOT NULL,
        limit_bytes    BIGINT NOT NULL,
        updated_by     INTEGER NOT NULL,
        updated_at     VARCHAR(40) NOT NULL,
        PRIMARY KEY (project_id, user_id)
    )"""),
    ('library_bookmark', """
    CREATE TABLE library_bookmark (
        design_id      VARCHAR(36) NOT NULL
                       REFERENCES design(id) ON DELETE CASCADE,
        user_id        INTEGER NOT NULL,
        created_at     VARCHAR(40) NOT NULL,
        PRIMARY KEY (design_id, user_id)
    )"""),
    # -- BI reviewed outward effects and dashboard-server devices ----------
    # Runtime tables with no design-version history (owner decision A8); they
    # were created lazily by bi_ddn and now belong to the one schema.
    ('bi_outward_effect', """
    CREATE TABLE bi_outward_effect (
        id                 VARCHAR(36) NOT NULL PRIMARY KEY,
        design_id          VARCHAR(36) NOT NULL
                           REFERENCES design(id) ON DELETE CASCADE,
        version            INTEGER NOT NULL,
        effect_kind        VARCHAR(20) NOT NULL
                           CHECK (effect_kind IN ('subscription', 'embed',
                                                  'dashboard_server')),
        enabled            SMALLINT DEFAULT 0 NOT NULL,
        publisher_user_id  INTEGER,
        reviewed_by        INTEGER NOT NULL,
        reviewed_at        VARCHAR(40) NOT NULL,
        config_json        BLOB SUB_TYPE TEXT NOT NULL,
        exposure_diff_json BLOB SUB_TYPE TEXT NOT NULL
    )"""),
    ('bi_device_token_registry', """
    CREATE TABLE bi_device_token_registry (
        token_id            VARCHAR(36) NOT NULL PRIMARY KEY,
        design_id           VARCHAR(36) NOT NULL
                            REFERENCES design(id) ON DELETE CASCADE,
        publication_id      VARCHAR(36) NOT NULL
                            REFERENCES bi_outward_effect(id) ON DELETE CASCADE,
        device_label        VARCHAR(200) NOT NULL,
        token_hash          VARCHAR(64) NOT NULL UNIQUE,
        locked_filters_json BLOB SUB_TYPE TEXT NOT NULL,
        created_by          INTEGER NOT NULL,
        created_at          VARCHAR(40) NOT NULL,
        expires_at          VARCHAR(40),
        last_used_at        VARCHAR(40),
        revoked_at          VARCHAR(40)
    )"""),
    # -- Attachments (schema version 5; docs/ATTACHMENTS.md) ---------------
    ('attachment', f"""
    CREATE TABLE attachment (
        id              VARCHAR(36) NOT NULL PRIMARY KEY,
        owner_kind      VARCHAR(60) NOT NULL,
        owner_id        VARCHAR(200) NOT NULL,
        kind            VARCHAR(10) NOT NULL
                        CHECK (kind IN ('image', 'document', 'file', 'link')),
        title           VARCHAR(300) NOT NULL,
        note            VARCHAR(2000) DEFAULT '' NOT NULL,
        file_name       VARCHAR(300),
        media_type      VARCHAR(200),
        sha256          VARCHAR(64) REFERENCES asset_blob(sha256),
        size            INTEGER,
        url             VARCHAR(2000),
        link_state      VARCHAR(20) DEFAULT 'not_checked' NOT NULL
                        CHECK (link_state IN ('not_checked', 'reachable',
                                              'moved', 'not_found')),
        link_checked_at VARCHAR(40),
        taken_at        VARCHAR(40),
        is_sensitive    SMALLINT DEFAULT 0 NOT NULL,
        added_by        INTEGER NOT NULL,
        added_at        VARCHAR(40) NOT NULL,
        replaces_id     VARCHAR(36) REFERENCES attachment(id),
        removed_at      VARCHAR(40),
        removed_by      INTEGER,
        CONSTRAINT ck_attachment_shape CHECK (
            (kind = 'link' AND url IS NOT NULL AND sha256 IS NULL)
            OR (kind <> 'link' AND sha256 IS NOT NULL AND url IS NULL))
    )"""),
    ('attachment_event', """
    CREATE TABLE attachment_event (
        id            VARCHAR(36) NOT NULL PRIMARY KEY,
        attachment_id VARCHAR(36) NOT NULL REFERENCES attachment(id),
        action        VARCHAR(20) NOT NULL
                      CHECK (action IN ('added', 'replaced', 'removed',
                                        'marked_sensitive', 'unmarked_sensitive',
                                        'link_checked')),
        occurred_at   VARCHAR(40) NOT NULL,
        by_user_id    INTEGER NOT NULL
    )"""),
)

#: Secondary indexes, created with their tables' first appearance.
INDEXES: tuple[tuple[str, str], ...] = (
    ('idx_design_project_kind', 'CREATE INDEX idx_design_project_kind ON design(project_id, kind)'),
    ('idx_element_design', 'CREATE INDEX idx_element_design ON element(design_id, role)'),
    ('idx_binding_target', 'CREATE INDEX idx_binding_target ON binding(target_kind, target_ref, state)'),
    ('idx_binding_scope', 'CREATE INDEX idx_binding_scope ON binding(target_engine, target_endpoint_id, target_database_target_id)'),
    ('idx_libcoll_parent', 'CREATE INDEX idx_libcoll_parent ON library_collection(project_id, parent_id)'),
    ('idx_libitem_collection', 'CREATE INDEX idx_libitem_collection ON library_item(collection_id, trashed_at)'),
    ('idx_libitem_project', 'CREATE INDEX idx_libitem_project ON library_item(project_id, trashed_at)'),
    ('idx_bi_effect_design', 'CREATE INDEX idx_bi_effect_design ON bi_outward_effect(design_id, effect_kind)'),
    ('idx_bi_token_design', 'CREATE INDEX idx_bi_token_design ON bi_device_token_registry(design_id, publication_id)'),
    ('idx_attachment_owner', 'CREATE INDEX idx_attachment_owner ON attachment(owner_kind, owner_id, removed_at)'),
    ('idx_attachment_sha', 'CREATE INDEX idx_attachment_sha ON attachment(sha256)'),
    ('idx_attachment_event', 'CREATE INDEX idx_attachment_event ON attachment_event(attachment_id, occurred_at)'),
    ('idx_libtag_item', 'CREATE INDEX idx_libtag_item ON library_item_tag(tag_id)'),
)

#: Saved versions are immutable; only their status may change.  Text blobs
#: are compared with IS DISTINCT FROM.
TRIGGERS: tuple[tuple[str, str], ...] = (
    ('trg_design_version_immutable', """
    CREATE TRIGGER trg_design_version_immutable
    FOR design_version
    ACTIVE BEFORE UPDATE POSITION 0
    AS
    BEGIN
        IF (old.design_id IS DISTINCT FROM new.design_id
            OR old.version IS DISTINCT FROM new.version
            OR old.base_version IS DISTINCT FROM new.base_version
            OR old.ddn_sha256 IS DISTINCT FROM new.ddn_sha256
            OR old.dialect_version IS DISTINCT FROM new.dialect_version
            OR old.note IS DISTINCT FROM new.note
            OR old.actor_id IS DISTINCT FROM new.actor_id
            OR old.saved_at IS DISTINCT FROM new.saved_at
            OR old.origin IS DISTINCT FROM new.origin
            OR old.ddn_text IS DISTINCT FROM new.ddn_text
            OR old.loss_report IS DISTINCT FROM new.loss_report) THEN
            EXCEPTION design_version_immutable;
    END"""),
)

EXCEPTIONS: tuple[tuple[str, str], ...] = (
    ('design_version_immutable',
     "CREATE EXCEPTION design_version_immutable "
     "'design_version content is immutable; save a new version'"),
)


def _existing(connection, query: str) -> set[str]:
    return {
        str(row[0]).strip().lower() for row in connection.execute(query).fetchall()
    }


def _relax_blob_check(connection) -> None:
    """Raise an older store's blob size check to the attachment ceiling.

    Stores created before schema version 5 carry an unnamed check of 16 MiB on
    ``asset_blob``.  It is replaced by the named check that allows attachments;
    screenshots keep their own 16 MiB limit in code.  Safe to run every open.
    """
    rows = connection.execute(
        "SELECT TRIM(RDB$CONSTRAINT_NAME) FROM RDB$RELATION_CONSTRAINTS "
        "WHERE TRIM(RDB$RELATION_NAME) = 'ASSET_BLOB' "
        "AND RDB$CONSTRAINT_TYPE = 'CHECK'"
    ).fetchall()
    names = {str(row[0]).strip().upper() for row in rows}
    if 'CK_ASSET_BLOB_SIZE' in names:
        return
    for name in sorted(names):
        connection.execute(f'ALTER TABLE asset_blob DROP CONSTRAINT {name}')
    connection.execute(
        'ALTER TABLE asset_blob ADD CONSTRAINT ck_asset_blob_size '
        f'CHECK (size >= 0 AND size <= {MAX_ATTACHMENT_BYTES})'
    )
    connection.commit()


def apply_schema(connection) -> list[str]:
    """Create whatever the store needs and is missing; return what was added.

    Safe to run on every open: tables, indexes, the exception and triggers are
    each checked by name, so a store created at an earlier schema version gains
    the newer tables (the BI library) without touching existing ones.
    """
    from .firebird_connection import table_names

    created: list[str] = []
    have = table_names(connection)
    for name, ddl in TABLES:
        if name not in have:
            connection.execute(ddl)
            created.append(name)
    connection.commit()  # new objects are visible to later statements only after this
    _relax_blob_check(connection)
    indexes = _existing(
        connection, 'SELECT RDB$INDEX_NAME FROM RDB$INDICES'
    )
    for name, ddl in INDEXES:
        if name not in indexes:
            connection.execute(ddl)
    exceptions = _existing(
        connection, 'SELECT RDB$EXCEPTION_NAME FROM RDB$EXCEPTIONS'
    )
    for name, ddl in EXCEPTIONS:
        if name not in exceptions:
            connection.execute(ddl)
    connection.commit()
    triggers = _existing(
        connection, 'SELECT RDB$TRIGGER_NAME FROM RDB$TRIGGERS'
    )
    for name, ddl in TRIGGERS:
        if name not in triggers:
            connection.execute(ddl)
    connection.commit()
    connection.execute(
        'UPDATE OR INSERT INTO store_meta (meta_key, meta_value) '
        "VALUES ('schema_version', ?) MATCHING (meta_key)",
        (str(SCHEMA_VERSION),),
    )
    connection.commit()
    return created
