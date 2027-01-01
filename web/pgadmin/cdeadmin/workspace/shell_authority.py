##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Server-side authority for the ScratchBird Studio Project Shell.

Provides authenticated endpoints for:
1. Post-login user authorization (permitted applications and per-action
   ``t_actions`` status overrides configured in Settings).
2. Global Settings and per-Application Settings (templates, default SQL
   reference scripts, tabbed-icon-bar/status defaults, and drawer size reset).
3. Server-enforced Lock Screen state and password-verified Unlock.
4. UI Language listing / switching and Help Reference content (SQL Reference,
   Database Engine Reference, Glossary of Terms).
5. Server-side ``t_actions`` invocation target dispatch.
"""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from typing import Any, Callable

import config as app_config_module
from pgadmin.utils import locales
from flask import Blueprint, current_app, jsonify, make_response, request, session
from flask_login import current_user

SHELL_AUTHORITY_EXTENSION_KEY = 'cdeadmin_shell_authority'

CANONICAL_APPLICATIONS: tuple[dict[str, Any], ...] = (
    {
        'id': 'data-navigator',
        'label': 'Data Navigator',
        'icon': 'tool.module-data-engine-manager',
        'order': 10,
        'supports_left_drawer': True,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 288,
        'default_right_width': 340,
    },
    {
        'id': 'project-manager',
        'label': 'Project Manager',
        'icon': 'tool.module-project-manager',
        'order': 30,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'health-reporter',
        'label': 'Health Reporter',
        'icon': 'tool.module-health-reporter',
        'order': 40,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'reporting',
        'label': 'Reporting',
        'icon': 'tool.module-reporting',
        'order': 50,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'data-developer',
        'label': 'Data Developer',
        'icon': 'tool.module-data-developer',
        'order': 60,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'design-planning',
        'label': 'Design & Planning',
        'icon': 'tool.module-design-planning',
        'order': 70,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'sql-editor',
        'label': 'SQL Editor',
        'icon': 'tool.query',
        'order': 100,
        'supports_left_drawer': True,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 260,
        'default_right_width': 320,
    },
    {
        'id': 'erd-designer',
        'launcher': False,
        'label': 'ERD & Data Modelling',
        'icon': 'tool.erd',
        'order': 110,
        'supports_left_drawer': True,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'cube-designer',
        'launcher': False,
        'label': 'Cube Designer',
        'icon': 'tool.cube',
        'order': 120,
        'supports_left_drawer': True,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'analytics',
        'label': 'Analytics',
        'icon': 'tool.module-analytics',
        'order': 20,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'bi-designer',
        'launcher': False,
        'label': 'BI Questions & Dashboards',
        'icon': 'tool.bi',
        'order': 130,
        'supports_left_drawer': True,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'bi-library',
        'launcher': False,
        'label': 'BI Library',
        'icon': 'tool.bi',
        'order': 135,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'bi-jobs',
        'launcher': False,
        'label': 'BI Jobs',
        'icon': 'tool.bi',
        'order': 136,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'screen-mesh-designer',
        'launcher': False,
        'label': 'Screen Mesh Designer',
        'icon': 'tool.screen-mesh',
        'order': 140,
        'supports_left_drawer': True,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 340,
    },
    {
        'id': 'schema-compare',
        'launcher': False,
        'label': 'Schema Comparison',
        'icon': 'tool.schema-compare',
        'order': 150,
        'supports_left_drawer': False,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 260,
        'default_right_width': 320,
        'required_permission': 'tools_schema_diff',
    },
    {
        'id': 'project-explorer',
        'launcher': False,
        'label': 'Project Assets',
        'icon': 'tool.project-explorer',
        'order': 160,
        'supports_left_drawer': True,
        'supports_right_drawer': True,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 280,
        'default_right_width': 320,
    },
    {
        'id': 'estate',
        'launcher': False,
        'label': 'Versions and Backups',
        'icon': 'tool.module-data-engine-manager',
        'order': 165,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': False,
        'supports_status_area': True,
        'default_left_width': 240,
        'default_right_width': 280,
    },
    {
        'id': 'environments',
        'launcher': False,
        'label': 'Environments',
        'icon': 'tool.module-data-engine-manager',
        'order': 166,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': False,
        'supports_status_area': True,
        'default_left_width': 240,
        'default_right_width': 280,
    },
    {
        'id': 'command-line',
        'launcher': False,
        'label': 'Command Line',
        'icon': 'action.terminal',
        'order': 170,
        'supports_left_drawer': False,
        'supports_right_drawer': False,
        'supports_tabbed_icon_bar': True,
        'supports_status_area': True,
        'default_left_width': 240,
        'default_right_width': 280,
        'required_permission': 'tools_psql_tool',
    },
)

DEFAULT_USER_PREFERENCES: dict[str, Any] = {
    'tree_prefs': {
        'show_system_objects': False,
        'show_empty_collections': True,
        'confirm_on_refresh_close': True,
        'auto_expand_sole_children': True,
    },
    'query_limits': 1000,
    'confirm_destructive': True,
    'auto_commit': True,
    'csv_delimiter': ',',
    'ddn_dialect': 'sbnd_v1.00',
    'git_review_gate': False,
    'ai_drafting_enabled': False,
    'ai_model_endpoint': '',
    'pg_bin_path': '/usr/bin',
    'fb_bin_path': '/usr/bin',
}

VALID_ACTION_STATUSES = frozenset({'enabled', 'disabled', 'invisible'})

BUILTIN_COLOR_SCHEME_IDS: tuple[str, ...] = (
    'light',
    'dark',
    'high_contrast_light',
    'high_contrast_dark',
    'nord_light',
    'nord_dark',
    'solarized_light',
    'solarized_dark',
    'forest_dark',
    'graphite_dark',
)

ENGINE_CATEGORIES: dict[str, str] = {
    'postgresql': 'Relational SQL',
    'firebird': 'Relational SQL',
    'mysql': 'Relational SQL',
    'mariadb': 'Relational SQL',
    'scratchbird': 'Convergent (CDE)',
    'sqlite': 'Embedded & File',
    'duckdb': 'Embedded & Analytical',
    'clickhouse': 'Analytical & Columnar',
    'cockroachdb': 'Distributed SQL',
    'yugabytedb': 'Distributed SQL',
    'tidb': 'Distributed SQL',
    'vitess': 'Distributed SQL',
    'dolt': 'Versioned SQL',
    'xtdb': 'Bitemporal SQL',
    'mongodb': 'Document & Multi-Model',
    'cassandra': 'Wide-Column & KV',
    'redis': 'Wide-Column & KV',
    'foundationdb': 'Wide-Column & KV',
    'tikv': 'Wide-Column & KV',
    'apache_ignite': 'In-Memory & Grid',
    'neo4j': 'Graph & Vector',
    'milvus': 'Graph & Vector',
    'opensearch': 'Search & Time-Series',
    'influxdb': 'Search & Time-Series',
    'immudb': 'Ledger & Immutable',
}

DEFAULT_SECURITY_GROUPS: tuple[dict[str, Any], ...] = (
    {
        'id': 'administrators',
        'name': 'Administrator',
        'description': 'Full administrative access to all applications, connectors, and settings.',
        'builtin': True,
        'enabled_applications': [item['id'] for item in CANONICAL_APPLICATIONS],
        'disabled_applications': [],
        'permissions': ['object_register_server', 'tools_query_tool', 'tools_schema_diff', 'tools_psql_tool', 'project.asset.edit'],
    },
    {
        'id': 'data-architects',
        'name': 'Data Architects',
        'description': 'ERD, Cube, BI, Screen Mesh designers, Schema Comparison, and SQL Editor.',
        'builtin': False,
        'enabled_applications': [
            'data-navigator',
            'estate',
            'environments',
            'sql-editor',
            'erd-designer',
            'cube-designer',
            'analytics',
            'bi-designer',
            'bi-library',
            'bi-jobs',
            'screen-mesh-designer',
            'schema-compare',
            'project-explorer',
            'project-manager',
            'reporting',
            'data-developer',
            'design-planning',
        ],
        'disabled_applications': ['command-line'],
        'permissions': ['tools_query_tool', 'tools_schema_diff', 'project.asset.edit'],
    },
    {
        'id': 'bi-analysts',
        'name': 'BI & Reporting Analysts',
        'description': 'Read/query access to Data Navigator, SQL Editor, Cube Designer, and BI Dashboards.',
        'builtin': False,
        'enabled_applications': [
            'data-navigator',
            'estate',
            'environments',
            'sql-editor',
            'cube-designer',
            'analytics',
            'bi-designer',
            'bi-library',
            'bi-jobs',
            'project-explorer',
            'reporting',
        ],
        'disabled_applications': [
            'erd-designer',
            'screen-mesh-designer',
            'schema-compare',
            'command-line',
        ],
        'permissions': ['tools_query_tool'],
    },
)

REFERENCE_TOPICS: dict[str, dict[str, Any]] = {
    'sql': {
        'topic': 'sql',
        'title': 'Multi-Engine SQL Reference',
        'entries': [
            {
                'id': 'select-cte',
                'title': 'SELECT & Common Table Expressions (WITH)',
                'syntax': 'WITH cte_name AS (SELECT ...) SELECT columns FROM cte_name WHERE ...;',
                'notes': (
                    'Supported across PostgreSQL, Firebird 3+, MySQL 8+, MariaDB 10.2+, '
                    'SQLite 3.8.3+, DuckDB, and SBsql.'
                ),
            },
            {
                'id': 'dml-returning',
                'title': 'INSERT / UPDATE / DELETE ... RETURNING',
                'syntax': 'INSERT INTO tbl (col) VALUES (:val) RETURNING id;',
                'notes': (
                    'Supported natively in PostgreSQL, Firebird, SQLite 3.35+, DuckDB, '
                    'and MariaDB 10.5+ (INSERT/DELETE/REPLACE).'
                ),
            },
            {
                'id': 'ddl-table',
                'title': 'CREATE / ALTER TABLE & Constraints',
                'syntax': (
                    'CREATE TABLE schema_name.table_name (\n'
                    '  id BIGINT PRIMARY KEY,\n'
                    '  created_at TIMESTAMP NOT NULL\n'
                    ');'
                ),
                'notes': (
                    'Use ERD & Data Modelling or Object Editor SQL preview to generate '
                    'engine-exact DDL and alter scripts.'
                ),
            },
            {
                'id': 'transactions',
                'title': 'Transactions & Savepoints',
                'syntax': 'BEGIN; SAVEPOINT sp1; ... ROLLBACK TO SAVEPOINT sp1; COMMIT;',
                'notes': (
                    'Firebird supports SNAPSHOT / READ COMMITTED RECORD_VERSION isolation; '
                    'PostgreSQL, MySQL InnoDB, MariaDB, SQLite, and DuckDB support ACID transactions.'
                ),
            },
        ],
    },
    'engines': {
        'topic': 'engines',
        'title': 'Database Engine Reference',
        'entries': [
            {
                'id': 'postgresql',
                'title': 'PostgreSQL',
                'summary': 'Schemas, extensions, row-level security, partitioned tables, MVCC, and PL/pgSQL.',
            },
            {
                'id': 'firebird',
                'title': 'Firebird 5',
                'summary': 'Domains, generators/sequences, triggers, packages, PSQL procedures, GDS/fbclient services, and embedded/network attachments.',
            },
            {
                'id': 'mysql-mariadb',
                'title': 'MySQL & MariaDB',
                'summary': 'Storage engines (InnoDB), character sets/collations, routines, events, binary-log replication, and physical backups.',
            },
            {
                'id': 'duckdb-sqlite',
                'title': 'DuckDB & SQLite',
                'summary': 'Embedded analytical (DuckDB Parquet/Arrow/extensions) and transactional file databases (SQLite WAL, PRAGMA integrity, recovery).',
            },
            {
                'id': 'scratchbird',
                'title': 'ScratchBird Engine (SBsql)',
                'summary': 'Convergent data engine with UUID-backed canonical resource identity and multi-surface dialect access.',
            },
        ],
    },
    'glossary': {
        'topic': 'glossary',
        'title': 'ScratchBird Studio Glossary of Terms',
        'entries': [
            {
                'id': 'cde',
                'title': 'CDE (Convergent Data Engine)',
                'definition': 'A data-hypervisor architecture unifying administration, modelling, BI, and operations across multiple database engines.',
            },
            {
                'id': 't_actions',
                'title': 't_actions',
                'definition': 'Central action registry holding icon, i18n identifier (caption & hint), tri-state status (enabled/disabled/invisible), owning application, and client/server code target.',
            },
            {
                'id': 'ddn',
                'title': 'SBN (Diagram Design Notation)',
                'definition': 'Text-first versioned design notation stored in designs.fdb (Firebird) and Git powering ERD, Cube, BI, and Screen Mesh designers.',
            },
            {
                'id': 'floating-subform',
                'title': 'Floating Sub-Form',
                'definition': 'A detached application work window (with its bottom status area) movable to a secondary monitor while menus, drawers, and the tabbed-icon-bar remain on the Main Form.',
            },
            {
                'id': 'data-navigator',
                'title': 'Data Navigator',
                'definition': 'Standard ScratchBird Studio application presenting the multi-engine server/database/schema/object hierarchy in its Left Side Drawer and object inspection in its work area.',
            },
        ],
    },
}


KEYBINDING_SCOPES = frozenset({'global', 'tree', 'editor', 'grid', 'form', 'debugger'})
KEYBINDINGS_MAX_OVERRIDES = 400
KEYBINDINGS_MAX_USER_KEYS = 200


def clean_keybindings(value: Any) -> dict[str, Any] | None:
    """A user's key choices as the key editor keeps them: ``{overrides, userBindings}``.

    ``overrides`` maps a key-table binding id to a combination, or to '' when the user took the key away;
    ``userBindings`` are keys the user put on registered commands. The value arrives from the browser, so only
    the known shape is kept and every part is bounded. None (not a mapping) leaves the stored choice alone.
    """
    if not isinstance(value, dict):
        return None
    overrides: dict[str, str] = {}
    raw_overrides = value.get('overrides')
    if isinstance(raw_overrides, dict):
        for binding_id, combo in raw_overrides.items():
            if len(overrides) >= KEYBINDINGS_MAX_OVERRIDES:
                break
            if isinstance(binding_id, str) and isinstance(combo, str) and 0 < len(binding_id) <= 120 and len(combo) <= 60:
                overrides[binding_id] = combo
    user_bindings: list[dict[str, Any]] = []
    raw_bindings = value.get('userBindings')
    if isinstance(raw_bindings, list):
        for entry in raw_bindings:
            if len(user_bindings) >= KEYBINDINGS_MAX_USER_KEYS:
                break
            if not isinstance(entry, dict):
                continue
            key = entry.get('key')
            command_id = entry.get('commandId')
            macro = entry.get('macro')
            if not isinstance(key, str) or not 0 < len(key) <= 60:
                continue
            if not (isinstance(command_id, str) and 0 < len(command_id) <= 200) and not isinstance(macro, dict):
                continue
            clean: dict[str, Any] = {'key': key, 'scope': entry.get('scope') if entry.get('scope') in KEYBINDING_SCOPES else 'global'}
            for field, limit in (('id', 120), ('commandId', 200), ('label', 200)):
                if isinstance(entry.get(field), str) and len(entry[field]) <= limit:
                    clean[field] = entry[field]
            for field in ('arguments', 'macro'):
                if isinstance(entry.get(field), dict) and len(json.dumps(entry[field], default=str)) <= 8192:
                    clean[field] = entry[field]
            user_bindings.append(clean)
    return {'overrides': overrides, 'userBindings': user_bindings}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_db_path(app: Any = None) -> str:
    cfg_dir = getattr(app_config_module, 'DATA_DIR', None)
    if app is not None:
        cfg_dir = app.config.get('DATA_DIR') or cfg_dir
    if not cfg_dir:
        cfg_dir = os.path.join(tempfile.gettempdir(), 'scratchrobin-shell')
    os.makedirs(cfg_dir, exist_ok=True)
    return os.path.join(cfg_dir, 'shell_settings.fdb')


class ShellAuthorityStore:
    """Firebird-backed store (``shell_settings.fdb``) for shell authorization, global settings, and app settings."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._init_schema()
        self._server_actions: dict[str, Callable[[dict[str, Any], str], Any]] = {}
        self._register_builtin_server_actions()

    def _connect(self):
        from pgadmin.cdeadmin.design_store.firebird_connection import open_database
        connection, _created = open_database(self.db_path)
        return connection

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            from pgadmin.cdeadmin.design_store.firebird_connection import table_names
            if 'shell_kv' not in table_names(conn):
                conn.execute(
                    'CREATE TABLE shell_kv ('
                    'scope_name VARCHAR(255) NOT NULL, '
                    'item_key VARCHAR(255) NOT NULL, '
                    'value_json BLOB SUB_TYPE TEXT NOT NULL, '
                    'updated_at VARCHAR(40) NOT NULL, '
                    'PRIMARY KEY (scope_name, item_key))')
                conn.commit()   # DDL is committed before first use
            legacy = os.path.splitext(self.db_path)[0] + '.db'
            if os.path.exists(legacy):
                self._import_legacy(conn, legacy)
        finally:
            conn.close()

    @staticmethod
    def _import_legacy(conn, legacy: str) -> None:
        """Copy rows from the former SQLite file once; it is only read."""
        if conn.execute('SELECT 1 FROM shell_kv ROWS 1').fetchone():
            return
        source = sqlite3.connect(f'file:{legacy}?mode=ro', uri=True)
        try:
            try:
                rows = source.execute(
                    'SELECT scope, key, value_json, updated_at FROM shell_kv').fetchall()
            except sqlite3.Error:
                return
        finally:
            source.close()
        for scope, key, value_json, updated_at in rows:
            conn.execute(
                'INSERT INTO shell_kv (scope_name, item_key, value_json, updated_at) '
                'VALUES (?, ?, ?, ?)', (scope, key, value_json, updated_at))
        conn.commit()

    def _register_builtin_server_actions(self) -> None:
        self.register_server_action(
            'project.session.lock',
            lambda _payload, _actor: {'locked': True},
        )
        self.register_server_action(
            'settings.drawers.reset',
            lambda payload, _actor: self.reset_application_drawers(
                str(payload.get('application') or 'data-navigator')
            ),
        )

    def register_server_action(
        self, action_id: str, handler: Callable[[dict[str, Any], str], Any]
    ) -> None:
        self._server_actions[str(action_id).strip()] = handler

    def invoke_server_action(
        self, action_id: str, payload: dict[str, Any], actor: str
    ) -> dict[str, Any]:
        aid = str(action_id or '').strip()
        authz = self.resolve_user_authorization(actor)
        override = authz['action_overrides'].get(aid)
        if override in ('disabled', 'invisible'):
            raise PermissionError(f'Action {aid} is {override} for current user.')
        handler = self._server_actions.get(aid)
        if handler is None:
            raise KeyError(f'Unknown server action: {aid}')
        result = handler(dict(payload or {}), actor)
        return {'action_id': aid, 'status': 'ok', 'result': result}

    def _get_json(self, scope: str, key: str, default: Any) -> Any:
        with self._connect() as conn:
            row = conn.execute(
                'SELECT value_json FROM shell_kv WHERE scope_name = ? AND item_key = ?',
                (scope, key),
            ).fetchone()
        if not row:
            return default
        try:
            return json.loads(row['value_json'])
        except Exception:
            return default

    def _put_json(self, scope: str, key: str, value: Any) -> None:
        payload = json.dumps(value, sort_keys=True)
        with self._connect() as conn:
            conn.upsert('shell_kv', {'scope_name': scope, 'item_key': key},
                        {'value_json': payload, 'updated_at': _now_iso()})
            conn.commit()

    def get_global_settings(self) -> dict[str, Any]:
        default_zoom = {
            'area_1': 100,
            'area_2': 100,
            'area_3a': 100,
            'area_3b': 100,
            'area_3c': 100,
            'area_3d': 100,
            'area_3e': 100,
        }
        default_typography = {
            'ui_font_family': '',
            'mono_font_family': '',
            'diagram_font_family': '',
            'ui_font_size': 14,
            'mono_font_size': 13,
            'line_height': 1.45,
            'mono_ligatures': True,
        }
        defaults = {
            'default_show_tabbed_icon_bar': True,
            'default_show_status_area': True,
            'lock_screen_timeout_minutes': 15,
            'panel_gap': 6,
            'area_zoom': dict(default_zoom),
            'active_color_scheme': 'light',
            'custom_color_schemes': [],
            'enabled_scheme_ids': list(BUILTIN_COLOR_SCHEME_IDS),
            'typography': dict(default_typography),
            'menu_placements': {},
            'quick_access': [
                'shell.quick.new',
                'shell.quick.save',
                'shell.quick.undo',
                'shell.quick.redo',
            ],
            'icon_assignments': {},
            'enabled_engines': [],
            'shared_templates': [
                {
                    'id': 'select-top-100',
                    'name': 'Inspect Top 100 Rows',
                    'sql': 'SELECT * FROM {{table}} FETCH FIRST 100 ROWS ONLY;',
                },
            ],
            'default_sql_reference_script': '-- ScratchBird Studio standard session header\n',
            'disabled_applications': [],
            'action_overrides': {},
            'tib_config': {},
            'tib_sections': {},
            'action_definitions': {},
        }
        stored = self._get_json('global', 'settings', {})
        if not isinstance(stored, dict):
            return defaults
        merged = {**defaults, **stored}
        try:
            merged['panel_gap'] = max(0, min(24, int(merged.get('panel_gap', 6))))
        except Exception:
            merged['panel_gap'] = 6
        try:
            merged['lock_screen_timeout_minutes'] = max(
                0, min(480, int(merged.get('lock_screen_timeout_minutes', 15)))
            )
        except Exception:
            merged['lock_screen_timeout_minutes'] = 15
        raw_zoom = merged.get('area_zoom') if isinstance(merged.get('area_zoom'), dict) else {}
        clean_zoom = dict(default_zoom)
        for k in default_zoom:
            if k in raw_zoom:
                try:
                    clean_zoom[k] = max(70, min(160, int(raw_zoom[k])))
                except Exception:
                    pass
        merged['area_zoom'] = clean_zoom
        raw_typo = merged.get('typography') if isinstance(merged.get('typography'), dict) else {}
        clean_typo = dict(default_typography)
        for key in ('ui_font_family', 'mono_font_family', 'diagram_font_family'):
            if isinstance(raw_typo.get(key), str):
                clean_typo[key] = raw_typo[key].strip()[:240]
        for key, lo, hi, fallback in (
            ('ui_font_size', 11, 24, 14),
            ('mono_font_size', 10, 24, 13),
        ):
            try:
                clean_typo[key] = max(lo, min(hi, int(raw_typo.get(key, fallback))))
            except Exception:
                clean_typo[key] = fallback
        try:
            clean_typo['line_height'] = round(
                max(1.1, min(2.2, float(raw_typo.get('line_height', 1.45)))), 2
            )
        except Exception:
            clean_typo['line_height'] = 1.45
        clean_typo['mono_ligatures'] = bool(raw_typo.get('mono_ligatures', True))
        merged['typography'] = clean_typo
        if not isinstance(merged.get('custom_color_schemes'), list):
            merged['custom_color_schemes'] = []
        if not isinstance(merged.get('enabled_scheme_ids'), list) or not merged['enabled_scheme_ids']:
            merged['enabled_scheme_ids'] = list(BUILTIN_COLOR_SCHEME_IDS)
        merged['active_color_scheme'] = str(merged.get('active_color_scheme') or 'light').strip() or 'light'
        if not isinstance(merged.get('menu_placements'), dict):
            merged['menu_placements'] = {}
        if not isinstance(merged.get('quick_access'), list):
            merged['quick_access'] = list(defaults['quick_access'])
        if not isinstance(merged.get('icon_assignments'), dict):
            merged['icon_assignments'] = {}
        if not isinstance(merged.get('enabled_engines'), list):
            merged['enabled_engines'] = []
        merged['disabled_applications'] = [
            str(x) for x in (merged.get('disabled_applications') or [])
            if str(x) != 'data-navigator'
        ]
        clean_overrides: dict[str, str] = {}
        for k, v in (merged.get('action_overrides') or {}).items():
            if str(v) in VALID_ACTION_STATUSES:
                clean_overrides[str(k)] = str(v)
        merged['action_overrides'] = clean_overrides
        if not isinstance(merged.get('tib_config'), dict):
            merged['tib_config'] = {}
        if not isinstance(merged.get('tib_sections'), dict):
            merged['tib_sections'] = {}
        if not isinstance(merged.get('action_definitions'), dict):
            merged['action_definitions'] = {}
        return merged

    def update_global_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        current = self.get_global_settings()
        allowed = {
            'default_show_tabbed_icon_bar',
            'default_show_status_area',
            'lock_screen_timeout_minutes',
            'panel_gap',
            'area_zoom',
            'active_color_scheme',
            'custom_color_schemes',
            'enabled_scheme_ids',
            'typography',
            'menu_placements',
            'quick_access',
            'icon_assignments',
            'enabled_engines',
            'shared_templates',
            'default_sql_reference_script',
            'disabled_applications',
            'action_overrides',
            'tib_config',
            'tib_sections',
            'action_definitions',
        }
        if 'default_tabbed_icon_bar' in (patch or {}) and 'default_show_tabbed_icon_bar' not in (patch or {}):
            current['default_show_tabbed_icon_bar'] = bool(patch['default_tabbed_icon_bar'])
        for key, value in (patch or {}).items():
            if key in allowed:
                current[key] = value
        self._put_json('global', 'settings', current)
        if 'enabled_engines' in (patch or {}) and isinstance(patch.get('enabled_engines'), list):
            clean_ids = sorted({str(x).strip() for x in patch['enabled_engines'] if str(x).strip()})
            self._put_json('global', 'engines_initialized', True)
            self._sync_connector_preferences(clean_ids)
        return self.get_global_settings()

    def get_application_settings(self, application_id: str) -> dict[str, Any]:
        app_id = str(application_id or '').strip()
        catalog_entry = next(
            (item for item in CANONICAL_APPLICATIONS if item['id'] == app_id),
            None,
        )
        global_cfg = self.get_global_settings()
        defaults = {
            'application_id': app_id,
            'show_tabbed_icon_bar': bool(
                catalog_entry['supports_tabbed_icon_bar']
                if catalog_entry
                else True
            ) and bool(global_cfg.get('default_show_tabbed_icon_bar', True)),
            'show_status_area': bool(
                catalog_entry['supports_status_area']
                if catalog_entry
                else True
            ) and bool(global_cfg.get('default_show_status_area', True)),
            'left_drawer_width': int(
                catalog_entry['default_left_width'] if catalog_entry else 288
            ),
            'right_drawer_width': int(
                catalog_entry['default_right_width'] if catalog_entry else 340
            ),
            'default_left_drawer_width': int(
                catalog_entry['default_left_width'] if catalog_entry else 288
            ),
            'default_right_drawer_width': int(
                catalog_entry['default_right_width'] if catalog_entry else 340
            ),
            'default_left_drawer_open': bool(
                catalog_entry.get('supports_left_drawer', False) and app_id != 'sql-editor'
                if catalog_entry
                else False
            ),
            'default_right_drawer_open': False,
            'panel_gap': None,
            'area_zoom': {},
            'menu_placements': {},
            'notebookbar_placements': {},
            'quick_access': None,
            'default_sql_script': global_cfg.get('default_sql_reference_script', ''),
            'templates': list(global_cfg.get('shared_templates') or []),
            'drawer_reset_revision': 0,
        }
        stored = self._get_json('application', app_id, {})
        if not isinstance(stored, dict):
            return defaults
        merged = {**defaults, **stored, 'application_id': app_id}
        merged['left_drawer_width'] = max(
            180, min(640, int(merged.get('left_drawer_width') or defaults['left_drawer_width']))
        )
        merged['right_drawer_width'] = max(
            200, min(680, int(merged.get('right_drawer_width') or defaults['right_drawer_width']))
        )
        raw_gap = merged.get('panel_gap')
        if raw_gap is not None and raw_gap != '':
            try:
                merged['panel_gap'] = max(0, min(24, int(raw_gap)))
            except Exception:
                merged['panel_gap'] = None
        else:
            merged['panel_gap'] = None
        raw_zoom = merged.get('area_zoom') if isinstance(merged.get('area_zoom'), dict) else {}
        clean_app_zoom: dict[str, int] = {}
        for k, v in raw_zoom.items():
            if k in {'area_1', 'area_2', 'area_3a', 'area_3b', 'area_3c', 'area_3d', 'area_3e'} and v is not None and v != '':
                try:
                    clean_app_zoom[k] = max(70, min(160, int(v)))
                except Exception:
                    pass
        merged['area_zoom'] = clean_app_zoom
        if not isinstance(merged.get('menu_placements'), dict):
            merged['menu_placements'] = {}
        if not isinstance(merged.get('notebookbar_placements'), dict):
            merged['notebookbar_placements'] = {}
        if merged.get('quick_access') is not None and not isinstance(merged.get('quick_access'), list):
            merged['quick_access'] = None
        return merged

    def update_application_settings(
        self, application_id: str, patch: dict[str, Any]
    ) -> dict[str, Any]:
        app_id = str(application_id or '').strip()
        current = self.get_application_settings(app_id)
        allowed = {
            'show_tabbed_icon_bar',
            'show_status_area',
            'left_drawer_width',
            'right_drawer_width',
            'default_left_drawer_open',
            'default_right_drawer_open',
            'panel_gap',
            'area_zoom',
            'menu_placements',
            'notebookbar_placements',
            'quick_access',
            'default_sql_script',
            'templates',
        }
        if 'default_sql_reference_script' in (patch or {}) and 'default_sql_script' not in (patch or {}):
            current['default_sql_script'] = str(patch['default_sql_reference_script'] or '')
        for key, value in (patch or {}).items():
            if key in allowed:
                current[key] = value
        self._put_json('application', app_id, current)
        return self.get_application_settings(app_id)

    def reset_application_drawers(self, application_id: str) -> dict[str, Any]:
        app_id = str(application_id or '').strip()
        current = self.get_application_settings(app_id)
        current['left_drawer_width'] = current['default_left_drawer_width']
        current['right_drawer_width'] = current['default_right_drawer_width']
        current['drawer_reset_revision'] = int(
            current.get('drawer_reset_revision') or 0
        ) + 1
        self._put_json('application', app_id, current)
        return self.get_application_settings(app_id)

    def _list_stored_groups(self) -> list[dict[str, Any]]:
        stored = self._get_json('security', 'groups', None)
        if not isinstance(stored, list) or not stored:
            groups = [dict(g) for g in DEFAULT_SECURITY_GROUPS]
            self._put_json('security', 'groups', groups)
            return groups
        return [dict(g) for g in stored if isinstance(g, dict) and g.get('id')]

    def _list_stored_users(self) -> list[dict[str, Any]]:
        stored = self._get_json('security', 'users', None)
        if not isinstance(stored, list) or not stored:
            default_users = [
                {
                    'id': 'desktop',
                    'username': 'desktop',
                    'email': 'desktop@localhost',
                    'active': True,
                    'locked': False,
                    'auth_source': 'internal',
                    'groups': ['administrators'],
                    'enabled_applications': [],
                    'disabled_applications': [],
                }
            ]
            self._put_json('security', 'users', default_users)
            return default_users
        return [dict(u) for u in stored if isinstance(u, dict) and u.get('username')]

    def get_security_configuration(self) -> dict[str, Any]:
        global_cfg = self.get_global_settings()
        groups = self._list_stored_groups()
        users = self._list_stored_users()

        # Merge live SQLAlchemy Role / User rows when running inside full pgAdmin app
        try:
            from pgadmin.model import Role, User  # type: ignore
            db_roles = Role.query.all()
            existing_by_name = {str(g.get('name', '')).lower(): g for g in groups}
            for r in db_roles:
                rname = str(r.name or '').strip()
                if not rname:
                    continue
                key = rname.lower()
                perms = list(r.get_permissions()) if hasattr(r, 'get_permissions') else []
                if key in existing_by_name:
                    existing_by_name[key]['db_role_id'] = r.id
                    if perms:
                        existing_by_name[key]['permissions'] = perms
                else:
                    slug = key.replace(' ', '-')
                    groups.append(
                        {
                            'id': slug,
                            'db_role_id': r.id,
                            'name': rname,
                            'description': str(r.description or ''),
                            'builtin': rname == 'Administrator',
                            'enabled_applications': [a['id'] for a in CANONICAL_APPLICATIONS],
                            'disabled_applications': [],
                            'permissions': perms,
                        }
                    )

            db_users = User.query.all()
            existing_users = {str(u.get('username', '')).lower(): u for u in users}
            for u in db_users:
                uname = str(u.username or u.email or f'user-{u.id}')
                ukey = uname.lower()
                role_slugs = [
                    next(
                        (
                            g['id']
                            for g in groups
                            if str(g.get('name', '')).lower() == str(r.name or '').lower()
                        ),
                        str(r.name or '').lower().replace(' ', '-'),
                    )
                    for r in (u.roles or [])
                ]
                user_rules = self._get_json('authorization_user', uname, {})
                entry = {
                    'id': str(u.id),
                    'username': uname,
                    'email': str(u.email or ''),
                    'active': bool(u.active),
                    'locked': bool(getattr(u, 'locked', False)),
                    'auth_source': str(getattr(u, 'auth_source', 'internal') or 'internal'),
                    'groups': role_slugs or ['administrators'],
                    'enabled_applications': list(user_rules.get('enabled_applications') or []),
                    'disabled_applications': list(user_rules.get('disabled_applications') or []),
                }
                if ukey in existing_users:
                    existing_users[ukey].update(entry)
                else:
                    users.append(entry)
        except Exception:
            pass

        permission_catalog = [
            {'id': 'object_register_server', 'category': 'Catalog & Servers', 'label': 'Register & Manage Servers'},
            {'id': 'tools_query_tool', 'category': 'Query & Execution', 'label': 'Execute SQL Queries'},
            {'id': 'tools_psql_tool', 'category': 'Query & Execution', 'label': 'Open Native Command Line'},
            {'id': 'tools_schema_diff', 'category': 'Schema & Migration', 'label': 'Run Schema Comparison'},
            {'id': 'schema_compare.apply', 'category': 'Schema & Migration', 'label': 'Approve & Apply Migration Plans'},
            {'id': 'project.asset.edit', 'category': 'Designers & SBN', 'label': 'Edit Project & SBN Designs'},
            {'id': 'design.version.accept', 'category': 'Designers & SBN', 'label': 'Accept SBN Design Versions (Gate)'},
            {'id': 'design.cube.accept', 'category': 'Designers & SBN', 'label': 'Accept Cubes'},
            {'id': 'report.template.edit', 'category': 'Reporting', 'label': 'Design Report Templates'},
            {'id': 'report.template.approve', 'category': 'Reporting', 'label': 'Approve Report Templates'},
            {'id': 'report.send', 'category': 'Reporting', 'label': 'Send Reports, Manage Groups & Schedules'},
            {'id': 'report.signoff', 'category': 'Reporting', 'label': 'Sign Off Reports'},
            {'id': 'report.recipients.approve', 'category': 'Reporting', 'label': 'Approve Report Recipient Domains'},
            {'id': 'pm.people.edit', 'category': 'Project Manager', 'label': 'Edit the People Directory and Its Sources'},
            {'id': 'pm.assets.types', 'category': 'Project Manager', 'label': 'Define Project Manager Asset Types'},
            {'id': 'pm.oncall.edit', 'category': 'Project Manager', 'label': 'Keep the On-Call Rota'},
            {'id': 'pm.share', 'category': 'Project Manager', 'label': 'Share Project Manager Records with Everyone'},
            {'id': 'attachment.attach', 'category': 'Attachments', 'label': 'Attach Files and Links'},
            {'id': 'attachment.remove', 'category': 'Attachments', 'label': 'Remove Attachments'},
            {'id': 'attachment.sensitive.view', 'category': 'Attachments', 'label': 'See Sensitive Attachments'},
            {'id': 'dd.cdc.run', 'category': 'Data Developer', 'label': 'Run Change Capture'},
            {'id': 'dd.etl.run', 'category': 'Data Developer', 'label': 'Run Pipelines'},
            {'id': 'dd.etl.schedule', 'category': 'Data Developer', 'label': 'Schedule Pipelines to Run Unattended'},
            {'id': 'dd.cdc.schedule', 'category': 'Data Developer', 'label': 'Schedule Change Capture to Run Unattended'},
            {'id': 'dd.repl.schedule', 'category': 'Data Developer', 'label': 'Schedule Replication Observation to Run Unattended'},
            {'id': 'dd.move.transfer', 'category': 'Data Developer', 'label': 'Transfer Tables Between Databases'},
            {'id': 'dd.move.export', 'category': 'Data Developer', 'label': 'Export Tables to Files'},
            {'id': 'dd.move.write', 'category': 'Data Developer', 'label': 'Import Files into Tables'},
            {'id': 'dd.git.remote', 'category': 'Data Developer', 'label': 'Push and Pull Structure Repositories'},
            {'id': 'dd.deploy.production', 'category': 'Data Developer', 'label': 'Deploy to a Database'},
            {'id': 'dd.source.write', 'category': 'Data Developer', 'label': 'Export, Commit and Branch Structure Files'},
            {'id': 'hr.control.passive', 'category': 'Health Reporter', 'label': 'Submit Passive Results'},
            {'id': 'hr.control.acknowledge', 'category': 'Health Reporter', 'label': 'Acknowledge Problems & Comment'},
            {'id': 'hr.control.switches', 'category': 'Health Reporter', 'label': 'Switch Checks, Notices and Flap Detection'},
            {'id': 'hr.control.downtime', 'category': 'Health Reporter', 'label': 'Schedule Downtime'},
            {'id': 'hr.control.check_now', 'category': 'Health Reporter', 'label': 'Force a Check'},
            {'id': 'hr.config.edit', 'category': 'Health Reporter', 'label': 'Edit Monitoring Configuration'},
            {'id': 'hr.config.import', 'category': 'Health Reporter', 'label': 'Import & Export Monitoring Configuration'},
            {'id': 'bi.outward.publish', 'category': 'BI & Dashboards', 'label': 'Enable BI Alerts, Embeds & Remote Server'},
            {'id': 'ai.propose', 'category': 'AI Assistant', 'label': 'Draft Queries & BI Questions with AI'},
        ]

        return {
            'schema': 'cdeadmin.shell-security.v1',
            'system_disabled_applications': list(global_cfg.get('disabled_applications') or []),
            'applications': [
                {
                    'id': item['id'],
                    'label': item['label'],
                    'icon': item['icon'],
                    'system_enabled': item['id'] not in set(global_cfg.get('disabled_applications') or []),
                    'core': item['id'] == 'data-navigator',
                }
                for item in CANONICAL_APPLICATIONS
            ],
            'groups': groups,
            'users': users,
            'permission_catalog': permission_catalog,
        }

    def save_security_group(self, group_payload: dict[str, Any]) -> dict[str, Any]:
        groups = self._list_stored_groups()
        raw_name = str(group_payload.get('name') or '').strip()
        if not raw_name:
            raise ValueError('Group name is required.')
        gid = str(group_payload.get('id') or '').strip() or raw_name.lower().replace(' ', '-')
        enabled_apps = [str(x) for x in (group_payload.get('enabled_applications') or [])]
        if 'data-navigator' not in enabled_apps:
            enabled_apps.insert(0, 'data-navigator')
        disabled_apps = [
            str(x)
            for x in (group_payload.get('disabled_applications') or [])
            if str(x) != 'data-navigator' and str(x) not in enabled_apps
        ]
        perms = [str(x) for x in (group_payload.get('permissions') or [])]
        record = {
            'id': gid,
            'name': raw_name,
            'description': str(group_payload.get('description') or '').strip(),
            'builtin': bool(group_payload.get('builtin', gid == 'administrators')),
            'enabled_applications': enabled_apps,
            'disabled_applications': disabled_apps,
            'permissions': perms,
        }
        replaced = False
        for idx, existing in enumerate(groups):
            if existing.get('id') == gid:
                record['builtin'] = bool(existing.get('builtin', False))
                groups[idx] = record
                replaced = True
                break
        if not replaced:
            groups.append(record)
        self._put_json('security', 'groups', groups)

        # Sync to SQLAlchemy Role table when active
        try:
            from pgadmin.model import Role, db  # type: ignore
            role_row = Role.query.filter_by(name=raw_name).first()
            if role_row is None:
                role_row = Role(name=raw_name, description=record['description'])
                db.session.add(role_row)
            else:
                role_row.description = record['description']
            if hasattr(role_row, 'permissions'):
                role_row.permissions = ','.join(perms)
            db.session.commit()
        except Exception:
            pass

        return self.get_security_configuration()

    def delete_security_group(self, group_id: str) -> dict[str, Any]:
        gid = str(group_id or '').strip()
        groups = self._list_stored_groups()
        target = next((g for g in groups if g.get('id') == gid), None)
        if target and target.get('builtin'):
            raise ValueError('Built-in Administrator group cannot be deleted.')
        groups = [g for g in groups if g.get('id') != gid]
        self._put_json('security', 'groups', groups)
        return self.get_security_configuration()

    def save_security_user(self, user_payload: dict[str, Any]) -> dict[str, Any]:
        users = self._list_stored_users()
        uname = str(user_payload.get('username') or '').strip()
        if not uname:
            raise ValueError('Username is required.')
        uid = str(user_payload.get('id') or uname).strip()
        email = str(user_payload.get('email') or f'{uname}@localhost').strip()
        active = bool(user_payload.get('active', True))
        locked = bool(user_payload.get('locked', False))
        auth_source = str(user_payload.get('auth_source') or 'internal')
        raw_password = str(user_payload.get('password') or '').strip()
        groups = [str(g) for g in (user_payload.get('groups') or ['administrators']) if str(g).strip()]
        enabled_apps = [str(x) for x in (user_payload.get('enabled_applications') or [])]
        disabled_apps = [
            str(x) for x in (user_payload.get('disabled_applications') or []) if str(x) != 'data-navigator'
        ]
        record = {
            'id': uid,
            'username': uname,
            'email': email,
            'active': active,
            'locked': locked,
            'auth_source': auth_source,
            'groups': groups,
            'enabled_applications': enabled_apps,
            'disabled_applications': disabled_apps,
        }
        replaced = False
        for idx, existing in enumerate(users):
            if str(existing.get('username', '')).lower() == uname.lower() or str(existing.get('id')) == uid:
                users[idx] = record
                replaced = True
                break
        if not replaced:
            users.append(record)
        self._put_json('security', 'users', users)
        self.update_user_authorization(
            uname,
            {
                'enabled_applications': enabled_apps,
                'disabled_applications': disabled_apps,
                'action_overrides': user_payload.get('action_overrides') or {},
            },
        )

        # Best-effort sync to SQLAlchemy User / Role tables when running inside Flask app
        try:
            import uuid
            from pgadmin.model import Role, User, db

            db_user = User.query.filter_by(username=uname).first()
            is_admin = 'administrators' in {g.lower() for g in groups}
            target_role = Role.query.filter_by(
                name='Administrator' if is_admin else 'User'
            ).first()
            if db_user is None:
                pw_hash = None
                if raw_password:
                    try:
                        from flask_security.utils import hash_password
                        pw_hash = hash_password(raw_password)
                    except Exception:
                        pw_hash = raw_password
                db_user = User(
                    username=uname,
                    email=email,
                    password=pw_hash,
                    active=active,
                    auth_source=auth_source,
                    fs_uniquifier=uuid.uuid4().hex,
                    locked=locked,
                    roles=[target_role] if target_role is not None else [],
                )
                db.session.add(db_user)
            else:
                db_user.email = email
                db_user.active = active
                db_user.locked = locked
                if raw_password:
                    try:
                        from flask_security.utils import hash_password
                        db_user.password = hash_password(raw_password)
                    except Exception:
                        pass
                if target_role is not None:
                    db_user.roles = [target_role]
            db.session.commit()
        except Exception:
            pass

        return self.get_security_configuration()

    def delete_security_user(self, username_or_id: str) -> dict[str, Any]:
        key = str(username_or_id or '').strip().lower()
        if key in ('desktop', 'administrator'):
            raise ValueError('Primary desktop/administrator account cannot be removed.')
        users = [
            u
            for u in self._list_stored_users()
            if str(u.get('username', '')).lower() != key and str(u.get('id', '')).lower() != key
        ]
        self._put_json('security', 'users', users)
        try:
            from pgadmin.model import User, db

            db_user = User.query.filter(db.func.lower(User.username) == key).first()
            if db_user is not None and getattr(db_user, 'id', None) != 1:
                db.session.delete(db_user)
                db.session.commit()
        except Exception:
            pass
        return self.get_security_configuration()

    def list_database_engines(self) -> dict[str, Any]:
        global_cfg = self.get_global_settings()
        stored_enabled = set(str(x) for x in (global_cfg.get('enabled_engines') or []))
        has_stored_list = bool(self._get_json('global', 'engines_initialized', False))

        # Discover full engine catalog from browser.server_groups.engine_types when available
        catalog_rows: list[dict[str, Any]] = []
        try:
            from pgadmin.browser.server_groups.engine_types import (
                ENGINE_LABELS,
                engine_registration_profiles,
                localhost_engine_status,
                supported_engine_types,
            )
            from pgadmin.cdeadmin.endpoints import registration_profiles

            active_profiles = registration_profiles()
            supported = list(supported_engine_types(active_profiles))
            if 'scratchbird' not in {eid for eid, _ in supported} and 'scratchbird' in ENGINE_LABELS:
                supported.append(('scratchbird', ENGINE_LABELS['scratchbird']))
                supported.sort(key=lambda item: item[1])

            for engine_id, label in supported:
                pref_enabled = None
                try:
                    from pgadmin.utils.preferences import Preferences
                    pref = Preferences.module('NODE-engine_type').preference(f'show_connector_{engine_id}')
                    if pref is not None:
                        pref_val = pref.get()
                        if pref_val is not None:
                            pref_enabled = bool(pref_val)
                except Exception:
                    pref_enabled = None

                enabled = (
                    pref_enabled
                    if pref_enabled is not None
                    else (engine_id in stored_enabled if has_stored_list else engine_id in {'postgresql', 'firebird', 'sqlite', 'duckdb', 'mysql', 'mariadb', 'scratchbird'})
                )
                profiles = engine_registration_profiles(engine_id, active_profiles)
                ports = sorted(
                    {
                        int(p['default_port'])
                        for p in profiles
                        if isinstance(p.get('default_port'), int)
                    }
                )
                interfaces = [str(p.get('profile_id') or engine_id) for p in profiles]
                try:
                    local_obs = localhost_engine_status(engine_id, active_profiles)
                except Exception:
                    local_obs = {'available': False, 'observation': 'unknown'}

                is_local = bool(local_obs.get('available', False))
                catalog_rows.append(
                    {
                        'id': engine_id,
                        'label': label,
                        'category': ENGINE_CATEGORIES.get(engine_id, 'Database Engine'),
                        'icon': f'engine.{engine_id}',
                        'enabled': bool(enabled),
                        'interfaces': interfaces,
                        'default_ports': ports,
                        'local_available': is_local,
                        'local_detected': is_local,
                        'observation': str(local_obs.get('observation') or ''),
                    }
                )
        except Exception:
            for engine_id, category in sorted(ENGINE_CATEGORIES.items()):
                catalog_rows.append(
                    {
                        'id': engine_id,
                        'label': engine_id.replace('_', ' ').title(),
                        'category': category,
                        'icon': f'engine.{engine_id}',
                        'enabled': engine_id in stored_enabled if has_stored_list else engine_id in {'postgresql', 'firebird', 'sqlite', 'duckdb', 'mysql', 'mariadb'},
                        'interfaces': [engine_id],
                        'default_ports': [],
                        'local_available': False,
                        'local_detected': False,
                        'observation': '',
                    }
                )

        return {
            'schema': 'cdeadmin.shell-engines.v1',
            'engines': catalog_rows,
            'enabled_engine_ids': [row['id'] for row in catalog_rows if row['enabled']],
        }

    def _sync_connector_preferences(self, clean_ids: list[str]) -> None:
        try:
            from pgadmin.utils.preferences import Preferences

            all_engine_ids = set(ENGINE_CATEGORIES.keys())
            try:
                from pgadmin.browser.server_groups.engine_types import ENGINE_LABELS
                all_engine_ids.update(ENGINE_LABELS.keys())
            except Exception:
                pass

            uid = None
            try:
                from flask_security import current_user
                raw_uid = getattr(current_user, 'id', None)
                uid = int(raw_uid) if raw_uid is not None else 1
            except Exception:
                uid = 1

            mod = Preferences.module('NODE-engine_type', create=False)
            if mod is not None:
                for eid in sorted(all_engine_ids):
                    pref = mod.preference(f'show_connector_{eid}')
                    if pref is not None:
                        try:
                            pref.set(eid in clean_ids, user_id=uid)
                        except TypeError:
                            pref.set(eid in clean_ids)
        except Exception:
            pass

    def update_database_engines(self, enabled_engine_ids: list[str]) -> dict[str, Any]:
        clean_ids = sorted({str(x).strip() for x in (enabled_engine_ids or []) if str(x).strip()})
        self.update_global_settings({'enabled_engines': clean_ids})
        self._put_json('global', 'engines_initialized', True)
        self._sync_connector_preferences(clean_ids)
        return self.list_database_engines()

    def resolve_user_authorization(
        self, username: str, user_obj: Any = None
    ) -> dict[str, Any]:
        global_cfg = self.get_global_settings()
        user_key = str(username or 'anonymous')
        user_rules = self._get_json('authorization_user', user_key, {})

        # System-wide disabled applications cannot be launched until re-enabled in Security
        system_disabled = set(global_cfg.get('disabled_applications') or [])
        disabled = set(system_disabled)

        # Apply group-level grants/revocations for the user's assigned groups
        groups_by_id = {g['id']: g for g in self._list_stored_groups()}
        stored_users = {str(u.get('username', '')).lower(): u for u in self._list_stored_users()}
        matched_user = stored_users.get(user_key.lower())
        if matched_user and not matched_user.get('active', True):
            disabled.update(item['id'] for item in CANONICAL_APPLICATIONS if item['id'] != 'data-navigator')
        elif matched_user and matched_user.get('groups'):
            group_allowed: set[str] = set()
            group_denied: set[str] = set()
            for gid in matched_user['groups']:
                grp = groups_by_id.get(gid)
                if not grp:
                    continue
                group_allowed.update(str(x) for x in (grp.get('enabled_applications') or []))
                group_denied.update(str(x) for x in (grp.get('disabled_applications') or []))
            for denied_app in group_denied - group_allowed:
                disabled.add(denied_app)

        # Apply per-user overrides (while still respecting system_disabled if explicitly turned off globally,
        # unless enabled_applications explicitly grants back to this user when system allows it)
        if isinstance(user_rules, dict):
            disabled.update(str(x) for x in (user_rules.get('disabled_applications') or []))
            for allowed_app in (user_rules.get('enabled_applications') or []):
                if str(allowed_app) not in system_disabled:
                    disabled.discard(str(allowed_app))
        # data-navigator is the standard application and remains first when permitted
        disabled.discard('data-navigator')

        applications: list[dict[str, Any]] = []
        for entry in CANONICAL_APPLICATIONS:
            app_id = entry['id']
            perm = entry.get('required_permission')
            permitted_by_role = True
            if perm and user_obj is not None and hasattr(user_obj, 'has_permission'):
                try:
                    permitted_by_role = bool(user_obj.has_permission(perm))
                except Exception:
                    permitted_by_role = True
            if app_id == 'command-line' and not getattr(
                app_config_module, 'ENABLE_PSQL', True
            ):
                permitted_by_role = False

            authorized = permitted_by_role and (app_id not in disabled)
            app_settings = self.get_application_settings(app_id)
            applications.append(
                {
                    **entry,
                    'authorized': authorized,
                    'status': 'enabled' if authorized else 'invisible',
                    'settings': app_settings,
                }
            )

        action_overrides = dict(global_cfg.get('action_overrides') or {})
        if isinstance(user_rules, dict):
            for k, v in (user_rules.get('action_overrides') or {}).items():
                if str(v) in VALID_ACTION_STATUSES:
                    action_overrides[str(k)] = str(v)

        return {
            'schema': 'cdeadmin.shell-authorization.v1',
            'username': user_key,
            'applications': applications,
            'authorized_application_ids': [
                a['id'] for a in applications if a['authorized']
            ],
            'action_overrides': action_overrides,
            'global_settings': global_cfg,
            'user_preferences': self.get_user_preferences(user_key),
        }

    def get_user_preferences(self, username: str) -> dict[str, Any]:
        user_key = str(username or 'anonymous')
        stored = self._get_json('user_preferences', user_key, {})
        if not isinstance(stored, dict):
            stored = {}
        default_tree = dict(DEFAULT_USER_PREFERENCES['tree_prefs'])
        stored_tree = stored.get('tree_prefs')
        if isinstance(stored_tree, dict):
            for key in default_tree:
                if key in stored_tree:
                    default_tree[key] = bool(stored_tree[key])
        try:
            query_limits = max(10, min(100000, int(stored.get('query_limits', DEFAULT_USER_PREFERENCES['query_limits']))))
        except (TypeError, ValueError):
            query_limits = DEFAULT_USER_PREFERENCES['query_limits']
        csv_delim = str(stored.get('csv_delimiter', DEFAULT_USER_PREFERENCES['csv_delimiter']) or ',')
        if csv_delim not in {',', ';', '\t', '|'}:
            csv_delim = ','
        result: dict[str, Any] = {
            'tree_prefs': default_tree,
            'query_limits': query_limits,
            'confirm_destructive': bool(stored.get('confirm_destructive', DEFAULT_USER_PREFERENCES['confirm_destructive'])),
            'auto_commit': bool(stored.get('auto_commit', DEFAULT_USER_PREFERENCES['auto_commit'])),
            'csv_delimiter': csv_delim,
            'ddn_dialect': 'sbnd_v1.00',
            'git_review_gate': bool(stored.get('git_review_gate', DEFAULT_USER_PREFERENCES['git_review_gate'])),
            'ai_drafting_enabled': bool(stored.get('ai_drafting_enabled', DEFAULT_USER_PREFERENCES['ai_drafting_enabled'])),
            'ai_model_endpoint': str(stored.get('ai_model_endpoint', DEFAULT_USER_PREFERENCES['ai_model_endpoint']) or '').strip(),
            'pg_bin_path': str(stored.get('pg_bin_path', DEFAULT_USER_PREFERENCES['pg_bin_path']) or '/usr/bin').strip(),
            'fb_bin_path': str(stored.get('fb_bin_path', DEFAULT_USER_PREFERENCES['fb_bin_path']) or '/usr/bin').strip(),
        }
        # Optional personal appearance overrides
        for opt_key in ('color_scheme', 'density', 'font_scale', 'font_family_ui', 'font_family_mono', 'shortcut_overrides'):
            if opt_key in stored and stored[opt_key] is not None:
                result[opt_key] = stored[opt_key]
        # The user's own keys (Settings > Keyboard Shortcuts); absent until the user has saved any.
        kept_keys = clean_keybindings(stored.get('keybindings'))
        if kept_keys is not None:
            result['keybindings'] = kept_keys
        return result

    def update_user_preferences(
        self, username: str, patch: dict[str, Any]
    ) -> dict[str, Any]:
        user_key = str(username or 'anonymous')
        current = self.get_user_preferences(user_key)
        if not isinstance(patch, dict):
            return current
        merged = dict(current)
        if isinstance(patch.get('tree_prefs'), dict):
            next_tree = dict(merged['tree_prefs'])
            for key in next_tree:
                if key in patch['tree_prefs']:
                    next_tree[key] = bool(patch['tree_prefs'][key])
            merged['tree_prefs'] = next_tree
        if 'query_limits' in patch:
            try:
                merged['query_limits'] = max(10, min(100000, int(patch['query_limits'])))
            except (TypeError, ValueError):
                pass
        for bool_key in ('confirm_destructive', 'auto_commit', 'git_review_gate', 'ai_drafting_enabled'):
            if bool_key in patch:
                merged[bool_key] = bool(patch[bool_key])
        if 'csv_delimiter' in patch and str(patch['csv_delimiter']) in {',', ';', '\t', '|'}:
            merged['csv_delimiter'] = str(patch['csv_delimiter'])
        for str_key in ('ai_model_endpoint', 'pg_bin_path', 'fb_bin_path'):
            if str_key in patch and patch[str_key] is not None:
                merged[str_key] = str(patch[str_key]).strip()
        for opt_key in ('color_scheme', 'density', 'font_scale', 'font_family_ui', 'font_family_mono', 'shortcut_overrides'):
            if opt_key in patch:
                merged[opt_key] = patch[opt_key]
        if 'keybindings' in patch:
            cleaned_keys = clean_keybindings(patch['keybindings'])
            if cleaned_keys is not None:
                merged['keybindings'] = cleaned_keys
        merged['ddn_dialect'] = 'sbnd_v1.00'
        self._put_json('user_preferences', user_key, merged)
        return self.get_user_preferences(user_key)

    def update_user_authorization(
        self, username: str, rules: dict[str, Any]
    ) -> dict[str, Any]:
        user_key = str(username or 'anonymous')
        cleaned = {
            'disabled_applications': [
                str(x)
                for x in (rules.get('disabled_applications') or [])
                if str(x) != 'data-navigator'
            ],
            'enabled_applications': [
                str(x) for x in (rules.get('enabled_applications') or [])
            ],
            'action_overrides': {
                str(k): str(v)
                for k, v in (rules.get('action_overrides') or {}).items()
                if str(v) in VALID_ACTION_STATUSES
            },
        }
        self._put_json('authorization_user', user_key, cleaned)
        return self.resolve_user_authorization(user_key)


def _actor_username() -> str:
    if getattr(current_user, 'is_authenticated', False):
        return str(getattr(current_user, 'username', None) or getattr(current_user, 'email', None) or 'authenticated')
    return 'desktop'


def _master_password_is_set() -> bool:
    """Whether the signed-in user has a master password that can be checked."""
    return bool(getattr(app_config_module, 'MASTER_PASSWORD_REQUIRED', False)
                and getattr(current_user, 'masterpass_check', None))


def _verify_unlock_credentials(password: str) -> tuple[bool, str]:
    server_mode = bool(getattr(app_config_module, 'SERVER_MODE', True))
    user_pw_hash = getattr(current_user, 'password', None)
    if server_mode and user_pw_hash:
        if not password:
            return False, 'Password is required to unlock this session.'
        try:
            from flask_security.utils import verify_password
            if verify_password(password, user_pw_hash):
                return True, ''
            return False, 'Incorrect password.'
        except Exception:
            return False, 'Password verification failed.'
    # Desktop mode: the account's own password is a random string made at setup that nobody sees (``user_info_desktop``), so it
    # cannot be asked for. The secret the person does know is the master password, when one is set: then it is the unlock.
    if not server_mode and _master_password_is_set():
        if not password:
            return False, 'The master password is required to unlock this session.'
        from pgadmin.utils.master_password import validate_master_password
        if validate_master_password(password):
            return True, ''
        return False, 'Incorrect master password.'
    # Desktop mode with no master password, or external SSO/Kerberos without a local password hash: the lock hides the screen
    # (the operating system login is the protection); if a hash exists and a password was supplied, check it.
    if user_pw_hash and password:
        try:
            from flask_security.utils import verify_password
            if not verify_password(password, user_pw_hash):
                return False, 'Incorrect password.'
        except Exception:
            return False, 'Password verification failed.'
    return True, ''


def store_for_app(app: Any = None) -> ShellAuthorityStore:
    target_app = app or current_app
    existing = target_app.extensions.get(SHELL_AUTHORITY_EXTENSION_KEY)
    if existing is not None:
        return existing
    store = ShellAuthorityStore(_default_db_path(target_app))
    target_app.extensions[SHELL_AUTHORITY_EXTENSION_KEY] = store
    return store


def init_app(app: Any, db_path: str | None = None) -> ShellAuthorityStore:
    existing = app.extensions.get(SHELL_AUTHORITY_EXTENSION_KEY)
    if existing is not None:
        return existing

    store = ShellAuthorityStore(db_path or _default_db_path(app))
    app.extensions[SHELL_AUTHORITY_EXTENSION_KEY] = store

    try:
        from pgadmin.utils.csrf import pgCSRFProtect
        csrf_exempt = pgCSRFProtect.exempt
    except Exception:  # pragma: no cover
        def csrf_exempt(fn):
            return fn

    def _require_auth():
        if getattr(app_config_module, 'SERVER_MODE', True) and not getattr(
            current_user, 'is_authenticated', False
        ):
            return jsonify({'error': 'Authentication required', 'code': 'unauthenticated'}), 401
        return None

    bp = Blueprint('cdeadmin_shell_authority', __name__, url_prefix='/cdeadmin/api/shell')

    @bp.route('/authorization', methods=['GET'])
    @csrf_exempt
    def get_authorization_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        actor = _actor_username()
        payload = store.resolve_user_authorization(actor, current_user)
        payload['session_locked'] = bool(session.get('cdeadmin_screen_locked', False))
        return jsonify(payload)

    @bp.route('/authorization', methods=['PUT'])
    def put_authorization_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        target_user = str(body.get('username') or _actor_username())
        if target_user != _actor_username() and hasattr(current_user, 'has_role'):
            if not current_user.has_role('Administrator'):
                return jsonify({'error': 'Administrator role required', 'code': 'forbidden'}), 403
        if 'global' in body and isinstance(body['global'], dict):
            store.update_global_settings(body['global'])
        updated = store.update_user_authorization(target_user, body)
        return jsonify(updated)

    @bp.route('/preferences', methods=['GET'])
    @csrf_exempt
    def get_preferences_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        actor = _actor_username()
        return jsonify({
            'scope': 'user',
            'username': actor,
            'preferences': store.get_user_preferences(actor),
        })

    @bp.route('/preferences', methods=['PUT'])
    def put_preferences_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        actor = _actor_username()
        body = request.get_json(silent=True) or {}
        patch = body.get('preferences') if isinstance(body.get('preferences'), dict) else body
        return jsonify({
            'scope': 'user',
            'username': actor,
            'preferences': store.update_user_preferences(actor, patch),
        })

    @bp.route('/settings', methods=['GET'])
    @csrf_exempt
    def get_settings_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        if request.args.get('scope') == 'user':
            actor = _actor_username()
            return jsonify({
                'scope': 'user',
                'username': actor,
                'preferences': store.get_user_preferences(actor),
            })
        app_id = request.args.get('application')
        if app_id:
            return jsonify({
                'scope': 'application',
                'settings': store.get_application_settings(app_id),
            })
        return jsonify({
            'scope': 'global',
            'settings': store.get_global_settings(),
            'user_preferences': store.get_user_preferences(_actor_username()),
            'applications': {
                item['id']: store.get_application_settings(item['id'])
                for item in CANONICAL_APPLICATIONS
            },
        })

    @bp.route('/settings', methods=['PUT'])
    def put_settings_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        if body.get('scope') == 'user' or (isinstance(body.get('user'), dict) and not body.get('global') and not body.get('applications')):
            actor = _actor_username()
            user_patch = body.get('user') if isinstance(body.get('user'), dict) else body
            return jsonify({
                'scope': 'user',
                'username': actor,
                'preferences': store.update_user_preferences(actor, user_patch),
            })
        app_id = body.get('application_id') or request.args.get('application')
        if app_id:
            patch = body.get('applications', {}).get(str(app_id)) if isinstance(body.get('applications'), dict) else None
            return jsonify({
                'scope': 'application',
                'settings': store.update_application_settings(
                    str(app_id), patch if isinstance(patch, dict) else body
                ),
            })
        updated_apps = {}
        if isinstance(body.get('applications'), dict):
            for target_app, app_patch in body['applications'].items():
                if isinstance(app_patch, dict):
                    updated_apps[str(target_app)] = store.update_application_settings(
                        str(target_app), app_patch
                    )
            if not body.get('global'):
                return jsonify({'scope': 'application', 'applications': updated_apps})
        global_patch = body['global'] if isinstance(body.get('global'), dict) else body
        return jsonify({
            'scope': 'global',
            'settings': store.update_global_settings(global_patch),
            'applications': updated_apps or {
                item['id']: store.get_application_settings(item['id'])
                for item in CANONICAL_APPLICATIONS
            },
        })

    @bp.route('/settings/<application_id>/reset-drawers', methods=['POST'])
    def reset_drawers_route(application_id: str):
        denied = _require_auth()
        if denied is not None:
            return denied
        return jsonify({
            'scope': 'application',
            'settings': store.reset_application_drawers(application_id),
        })

    @bp.route('/session/status', methods=['GET'])
    @csrf_exempt
    def session_status_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        return jsonify({
            'locked': bool(session.get('cdeadmin_screen_locked', False)),
            'username': _actor_username(),
            'server_mode': bool(getattr(app_config_module, 'SERVER_MODE', True)),
        })

    @bp.route('/session/lock', methods=['POST'])
    def session_lock_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        session['cdeadmin_screen_locked'] = True
        session.modified = True
        return jsonify({'locked': True, 'username': _actor_username()})

    @bp.route('/session/unlock', methods=['POST'])
    def session_unlock_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        password = str(body.get('password') or '')
        ok, err = _verify_unlock_credentials(password)
        if not ok:
            return jsonify({'locked': True, 'error': err, 'code': 'invalid_credentials'}), 403
        session['cdeadmin_screen_locked'] = False
        session.modified = True
        return jsonify({'locked': False, 'username': _actor_username()})

    @bp.route('/languages', methods=['GET'])
    @csrf_exempt
    def list_languages_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        langs = getattr(app_config_module, 'LANGUAGES', {'en': 'English'}) or {'en': 'English'}
        current_lang = request.cookies.get('PGADMIN_LANGUAGE') or session.get('PGADMIN_LANGUAGE') or 'en'
        try:
            from pgadmin.utils.preferences import Preferences
            pref = Preferences.module('misc').preference('user_language')
            if pref:
                current_lang = pref.get() or current_lang
        except Exception:
            pass
        return jsonify({
            'current': locales.normalize(current_lang, 'en'),
            'languages': [
                {'code': str(row['code']), 'label': str(row['name']), 'native': str(row['native']), 'dir': str(row['dir']), 'review': str(row['review']),
                 'ddn': str(row['ddn'])}
                for row in locales.languages() if row['code'] in langs
            ],
            'catalog': _load_locale_catalog(current_lang),
        })

    @bp.route('/language', methods=['POST'])
    def set_language_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        langs = getattr(app_config_module, 'LANGUAGES', {'en': 'English'}) or {'en': 'English'}
        requested = locales.normalize(str(body.get('language') or 'en'))
        if requested not in langs:
            return jsonify({'error': f"Unsupported language: {body.get('language')}", 'code': 'invalid_language'}), 400
        try:
            from pgadmin.utils.preferences import Preferences
            pref = Preferences.module('misc').preference('user_language')
            if pref:
                pref.set(requested)
        except Exception:
            pass
        session['PGADMIN_LANGUAGE'] = requested
        setattr(session, 'PGADMIN_LANGUAGE', requested)
        session.modified = True
        catalog = _load_locale_catalog(requested)
        resp = make_response(jsonify({
            'current': requested,
            'label': str(langs[requested]),
            'catalog': catalog,
        }))
        resp.set_cookie(
            'PGADMIN_LANGUAGE',
            value=requested,
            path=getattr(app_config_module, 'SESSION_COOKIE_PATH', '/'),
            secure=bool(getattr(app_config_module, 'SESSION_COOKIE_SECURE', False)),
            httponly=bool(getattr(app_config_module, 'SESSION_COOKIE_HTTPONLY', True)),
            samesite=getattr(app_config_module, 'SESSION_COOKIE_SAMESITE', 'Lax'),
        )
        return resp

    @bp.route('/reference/<topic>', methods=['GET'])
    @csrf_exempt
    def get_reference_topic_route(topic: str):
        denied = _require_auth()
        if denied is not None:
            return denied
        data = REFERENCE_TOPICS.get(str(topic or '').strip().lower())
        if data is None:
            return jsonify({'error': f'Unknown reference topic: {topic}', 'code': 'not_found'}), 404
        return jsonify(data)

    @bp.route('/actions/<path:action_id>/invoke', methods=['POST'])
    def invoke_action_route(action_id: str):
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        try:
            outcome = store.invoke_server_action(action_id, body, _actor_username())
            return jsonify(outcome)
        except PermissionError as exc:
            return jsonify({'error': str(exc), 'code': 'forbidden'}), 403
        except KeyError as exc:
            return jsonify({'error': str(exc), 'code': 'not_found'}), 404

    @bp.route('/engines', methods=['GET'])
    @csrf_exempt
    def get_engines_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        return jsonify(store.list_database_engines())

    @bp.route('/engines', methods=['PUT'])
    def put_engines_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        if 'engine_id' in body and 'enabled' in body:
            current_ids = set(store.list_database_engines()['enabled_engine_ids'])
            eid = str(body['engine_id']).strip()
            if body['enabled']:
                current_ids.add(eid)
            else:
                current_ids.discard(eid)
            return jsonify(store.update_database_engines(sorted(current_ids)))
        return jsonify(store.update_database_engines(body.get('enabled_engines') or []))

    @bp.route('/security', methods=['GET'])
    @csrf_exempt
    def get_security_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        return jsonify(store.get_security_configuration())

    @bp.route('/security', methods=['PUT'])
    def put_security_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        if 'system_disabled_applications' in body:
            store.update_global_settings(
                {'disabled_applications': list(body.get('system_disabled_applications') or [])}
            )
        return jsonify(store.get_security_configuration())

    @bp.route('/security/groups', methods=['POST'])
    def save_security_group_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        try:
            return jsonify(store.save_security_group(body))
        except ValueError as exc:
            return jsonify({'error': str(exc), 'code': 'invalid_group'}), 400

    @bp.route('/security/groups/<group_id>', methods=['DELETE'])
    def delete_security_group_route(group_id: str):
        denied = _require_auth()
        if denied is not None:
            return denied
        try:
            return jsonify(store.delete_security_group(group_id))
        except ValueError as exc:
            return jsonify({'error': str(exc), 'code': 'invalid_group'}), 400

    @bp.route('/security/users', methods=['POST'])
    def save_security_user_route():
        denied = _require_auth()
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        try:
            return jsonify(store.save_security_user(body))
        except ValueError as exc:
            return jsonify({'error': str(exc), 'code': 'invalid_user'}), 400

    @bp.route('/security/users/<username>', methods=['DELETE'])
    def delete_security_user_route(username: str):
        denied = _require_auth()
        if denied is not None:
            return denied
        try:
            return jsonify(store.delete_security_user(username))
        except ValueError as exc:
            return jsonify({'error': str(exc), 'code': 'invalid_user'}), 400

    if 'cdeadmin_shell_authority' not in app.blueprints:
        app.register_blueprint(bp)
    return store


_LOCALE_CATALOG_CACHE: dict[str, dict[str, str]] = {}

SCRATCHROBIN_UI_TRANSLATIONS: dict[str, dict[str, str]] = {
    'fr': {
        'Data Navigator': 'Navigateur de données',
        'Navigator': 'Navigateur',
        'Connectors': 'Connecteurs',
        'Connectors (%s)': 'Connecteurs (%s)',
        'Enabled Database Connectors (%s)': 'Connecteurs de bases de données activés (%s)',
        'Click any enabled engine below or expand Connectors in the Left Side Drawer to inspect local endpoints and register servers.': 'Cliquez sur un moteur activé ci-dessous ou développez Connecteurs dans le panneau gauche pour inspecter les points locaux et enregistrer des serveurs.',
        'Database Engines (On / Off)': 'Moteurs de base de données (Marche / Arrêt)',
        'Database Engines (On / Off)…': 'Moteurs de base de données (Marche / Arrêt)…',
        'Configure Database Engines…': 'Configurer les moteurs de base de données…',
        'Open Catalog Tree Drawer': 'Ouvrir le panneau du catalogue',
        'Local listener detected': 'Écoute locale détectée',
        'Enabled': 'Activé',
        'Register…': 'Enregistrer…',
        'Register Server…': 'Enregistrer un serveur…',
        'Register Server': 'Enregistrer un serveur',
        'Register Existing Database': 'Enregistrer une base existante',
        'Register Database…': 'Enregistrer une base…',
        'Create Database…': 'Créer une base de données…',
        'Create Database': 'Créer une base de données',
        'Verify / Connect…': 'Vérifier / Connecter…',
        'Re-verify / Connect…': 'Revérifier / Connecter…',
        'Verify Endpoint': 'Vérifier le point de terminaison',
        'Verify Endpoint...': 'Vérifier le point de terminaison…',
        'Open in Separate Tab…': 'Ouvrir dans un onglet séparé…',
        'Remove Server…': 'Supprimer le serveur…',
        'Remove Database…': 'Retirer la base de données…',
        'Drop Database…': 'Supprimer définitivement la base…',
        'Remove…': 'Supprimer…',
        'Properties': 'Propriétés',
        'Properties…': 'Propriétés…',
        'Server Properties…': 'Propriétés du serveur…',
        'Statistics': 'Statistiques',
        'Dependencies': 'Dépendances',
        'Dependents': 'Dépendants',
        'Connection': 'Connexion',
        'Authentication': 'Authentification',
        'Advanced': 'Avancé',
        'Tags': 'Étiquettes',
        'Apply Changes': 'Appliquer les modifications',
        'Save Settings': 'Enregistrer les paramètres',
        'ScratchBird Studio Preferences & Workspace Settings': 'Préférences et paramètres ScratchBird Studio',
        'Search preferences': 'Rechercher dans les préférences',
        'Selected Object': 'Objet sélectionné',
        'Catalog': 'Catalogue',
        'Refresh Catalog': 'Actualiser le catalogue',
        'Filter Objects': 'Filtrer les objets',
        'Browse data': 'Parcourir les données',
        'Not yet verified': 'Non encore vérifié',
        'Verified / Ready': 'Vérifié / Prêt',
        'Connected / Active': 'Connecté / Actif',
        'Registered': 'Enregistré',
        'User or principal': 'Utilisateur ou principal',
        'Save Password': 'Enregistrer le mot de passe',
        'Hide password': 'Masquer le mot de passe',
        'Show password': 'Afficher le mot de passe',
        'Cancel': 'Annuler',
        'Close': 'Fermer',
        'Apply': 'Appliquer',
        'Help': 'Aide',
        'Settings': 'Paramètres',
        'Engines': 'Moteurs',
        'New': 'Nouveau',
        'Save': 'Enregistrer',
        'Undo': 'Annuler',
        'Redo': 'Rétablir',
    },
    'de': {
        'Data Navigator': 'Daten-Navigator',
        'Navigator': 'Navigator',
        'Connectors': 'Konnektoren',
        'Connectors (%s)': 'Konnektoren (%s)',
        'Enabled Database Connectors (%s)': 'Aktivierte Datenbank-Konnektoren (%s)',
        'Database Engines (On / Off)': 'Datenbank-Engines (Ein / Aus)',
        'Database Engines (On / Off)…': 'Datenbank-Engines (Ein / Aus)…',
        'Configure Database Engines…': 'Datenbank-Engines konfigurieren…',
        'Local listener detected': 'Lokaler Dienst erkannt',
        'Enabled': 'Aktiviert',
        'Register…': 'Registrieren…',
        'Register Server…': 'Server registrieren…',
        'Register Server': 'Server registrieren',
        'Register Existing Database': 'Vorhandene Datenbank registrieren',
        'Register Database…': 'Datenbank registrieren…',
        'Create Database…': 'Datenbank erstellen…',
        'Create Database': 'Datenbank erstellen',
        'Verify / Connect…': 'Prüfen / Verbinden…',
        'Re-verify / Connect…': 'Erneut prüfen / Verbinden…',
        'Verify Endpoint': 'Endpunkt überprüfen',
        'Open in Separate Tab…': 'In separatem Tab öffnen…',
        'Remove Server…': 'Server entfernen…',
        'Remove Database…': 'Datenbank entfernen…',
        'Drop Database…': 'Datenbank löschen…',
        'Remove…': 'Entfernen…',
        'Properties': 'Eigenschaften',
        'Properties…': 'Eigenschaften…',
        'Server Properties…': 'Server-Eigenschaften…',
        'Statistics': 'Statistiken',
        'Dependencies': 'Abhängigkeiten',
        'Dependents': 'Abhängige Objekte',
        'Connection': 'Verbindung',
        'Authentication': 'Authentifizierung',
        'Advanced': 'Erweitert',
        'Tags': 'Schlagwörter',
        'Apply Changes': 'Änderungen anwenden',
        'Save Settings': 'Einstellungen speichern',
        'ScratchBird Studio Preferences & Workspace Settings': 'ScratchBird Studio-Einstellungen & Arbeitsbereich',
        'Search preferences': 'Einstellungen durchsuchen',
        'Selected Object': 'Ausgewähltes Objekt',
        'Catalog': 'Katalog',
        'Refresh Catalog': 'Katalog aktualisieren',
        'Filter Objects': 'Objekte filtern',
        'Browse data': 'Daten durchsuchen',
        'Not yet verified': 'Noch nicht überprüft',
        'Verified / Ready': 'Überprüft / Bereit',
        'Connected / Active': 'Verbunden / Aktiv',
        'Registered': 'Registriert',
        'User or principal': 'Benutzer oder Prinzipal',
        'Save Password': 'Passwort speichern',
        'Hide password': 'Passwort ausblenden',
        'Show password': 'Passwort anzeigen',
        'Cancel': 'Abbrechen',
        'Close': 'Schließen',
        'Apply': 'Anwenden',
        'Help': 'Hilfe',
        'Settings': 'Einstellungen',
        'Engines': 'Engines',
        'New': 'Neu',
        'Save': 'Speichern',
        'Undo': 'Rückgängig',
        'Redo': 'Wiederholen',
    },
    'es': {
        'Data Navigator': 'Navegador de datos',
        'Navigator': 'Navegador',
        'Connectors': 'Conectores',
        'Connectors (%s)': 'Conectores (%s)',
        'Enabled Database Connectors (%s)': 'Conectores de bases de datos habilitados (%s)',
        'Database Engines (On / Off)': 'Motores de base de datos (Activar / Desactivar)',
        'Database Engines (On / Off)…': 'Motores de base de datos (Activar / Desactivar)…',
        'Configure Database Engines…': 'Configurar motores de base de datos…',
        'Local listener detected': 'Servicio local detectado',
        'Enabled': 'Habilitado',
        'Register…': 'Registrar…',
        'Register Server…': 'Registrar servidor…',
        'Register Server': 'Registrar servidor',
        'Register Existing Database': 'Registrar base de datos existente',
        'Register Database…': 'Registrar base de datos…',
        'Create Database…': 'Crear base de datos…',
        'Create Database': 'Crear base de datos',
        'Verify / Connect…': 'Verificar / Conectar…',
        'Re-verify / Connect…': 'Reverificar / Conectar…',
        'Verify Endpoint': 'Verificar punto de conexión',
        'Open in Separate Tab…': 'Abrir en pestaña separada…',
        'Remove Server…': 'Quitar servidor…',
        'Remove Database…': 'Quitar base de datos…',
        'Drop Database…': 'Eliminar base de datos…',
        'Remove…': 'Quitar…',
        'Properties': 'Propiedades',
        'Properties…': 'Propiedades…',
        'Server Properties…': 'Propiedades del servidor…',
        'Statistics': 'Estadísticas',
        'Dependencies': 'Dependencias',
        'Dependents': 'Dependientes',
        'Connection': 'Conexión',
        'Authentication': 'Autenticación',
        'Advanced': 'Avanzado',
        'Tags': 'Etiquetas',
        'Apply Changes': 'Aplicar cambios',
        'Save Settings': 'Guardar configuración',
        'ScratchBird Studio Preferences & Workspace Settings': 'Preferencias y configuración de ScratchBird Studio',
        'Search preferences': 'Buscar preferencias',
        'Selected Object': 'Objeto seleccionado',
        'Catalog': 'Catálogo',
        'Refresh Catalog': 'Actualizar catálogo',
        'Filter Objects': 'Filtrar objetos',
        'Browse data': 'Explorar datos',
        'Not yet verified': 'Aún no verificado',
        'Verified / Ready': 'Verificado / Listo',
        'Connected / Active': 'Conectado / Activo',
        'Registered': 'Registrado',
        'User or principal': 'Usuario o principal',
        'Save Password': 'Guardar contraseña',
        'Hide password': 'Ocultar contraseña',
        'Show password': 'Mostrar contraseña',
        'Cancel': 'Cancelar',
        'Close': 'Cerrar',
        'Apply': 'Aplicar',
        'Help': 'Ayuda',
        'Settings': 'Configuración',
        'Engines': 'Motores',
        'New': 'Nuevo',
        'Save': 'Guardar',
        'Undo': 'Deshacer',
        'Redo': 'Rehacer',
    },
    'it': {
        'Data Navigator': 'Navigatore dati',
        'Navigator': 'Navigatore',
        'Connectors': 'Connettori',
        'Connectors (%s)': 'Connettori (%s)',
        'Enabled Database Connectors (%s)': 'Connettori database abilitati (%s)',
        'Database Engines (On / Off)…': 'Motori database (On / Off)…',
        'Local listener detected': 'Servizio locale rilevato',
        'Register…': 'Registra…',
        'Register Server…': 'Registra server…',
        'Verify / Connect…': 'Verifica / Connetti…',
        'Verify Endpoint': 'Verifica endpoint',
        'Create Database…': 'Crea database…',
        'Register Database…': 'Registra database…',
        'Open in Separate Tab…': 'Apri in scheda separata…',
        'Remove Server…': 'Rimuovi server…',
        'Properties': 'Proprietà',
        'Statistics': 'Statistiche',
        'Apply Changes': 'Applica modifiche',
        'Save Settings': 'Salva impostazioni',
        'Cancel': 'Annulla',
        'Close': 'Chiudi',
        'Apply': 'Applica',
        'Help': 'Aiuto',
        'Settings': 'Impostazioni',
    },
    'pt-BR': {
        'Data Navigator': 'Navegador de Dados',
        'Navigator': 'Navegador',
        'Connectors': 'Conectores',
        'Connectors (%s)': 'Conectores (%s)',
        'Enabled Database Connectors (%s)': 'Conectores de banco de dados ativados (%s)',
        'Database Engines (On / Off)…': 'Motores de banco de dados (Ativar / Desativar)…',
        'Local listener detected': 'Serviço local detectado',
        'Register…': 'Registrar…',
        'Register Server…': 'Registrar servidor…',
        'Verify / Connect…': 'Verificar / Conectar…',
        'Verify Endpoint': 'Verificar endpoint',
        'Create Database…': 'Criar banco de dados…',
        'Register Database…': 'Registrar banco de dados…',
        'Open in Separate Tab…': 'Abrir em aba separada…',
        'Remove Server…': 'Remover servidor…',
        'Properties': 'Propriedades',
        'Statistics': 'Estatísticas',
        'Apply Changes': 'Aplicar alterações',
        'Save Settings': 'Salvar configurações',
        'Cancel': 'Cancelar',
        'Close': 'Fechar',
        'Apply': 'Aplicar',
        'Help': 'Ajuda',
        'Settings': 'Configurações',
    },
    'ja': {
        'Data Navigator': 'データナビゲーター',
        'Navigator': 'ナビゲーター',
        'Connectors': 'コネクター',
        'Connectors (%s)': 'コネクター (%s)',
        'Enabled Database Connectors (%s)': '有効なデータベースコネクター (%s)',
        'Database Engines (On / Off)…': 'データベースエンジン (オン / オフ)…',
        'Local listener detected': 'ローカルリスナー検出済み',
        'Register…': '登録…',
        'Register Server…': 'サーバーを登録…',
        'Verify / Connect…': '検証 / 接続…',
        'Verify Endpoint': 'エンドポイントの検証',
        'Create Database…': 'データベースを作成…',
        'Register Database…': 'データベースを登録…',
        'Open in Separate Tab…': '別のタブで開く…',
        'Remove Server…': 'サーバーを削除…',
        'Properties': 'プロパティ',
        'Statistics': '統計情報',
        'Apply Changes': '変更を適用',
        'Save Settings': '設定を保存',
        'Cancel': 'キャンセル',
        'Close': '閉じる',
        'Apply': '適用',
        'Help': 'ヘルプ',
        'Settings': '設定',
    },
    'ko': {
        'Data Navigator': '데이터 탐색기',
        'Navigator': '탐색기',
        'Connectors': '커넥터',
        'Connectors (%s)': '커넥터 (%s)',
        'Enabled Database Connectors (%s)': '활성 데이터베이스 커넥터 (%s)',
        'Database Engines (On / Off)…': '데이터베이스 엔진 (켜기 / 끄기)…',
        'Local listener detected': '로컬 리스너 감지됨',
        'Register…': '등록…',
        'Verify / Connect…': '검증 / 연결…',
        'Verify Endpoint': '엔드포인트 검증',
        'Create Database…': '데이터베이스 생성…',
        'Register Database…': '데이터베이스 등록…',
        'Remove Server…': '서버 제거…',
        'Properties': '속성',
        'Statistics': '통계',
        'Apply Changes': '변경사항 적용',
        'Save Settings': '설정 저장',
        'Cancel': '취소',
        'Close': '닫기',
        'Apply': '적용',
        'Help': '도움말',
        'Settings': '설정',
    },
    'zh-Hans': {
        'Data Navigator': '数据导航器',
        'Navigator': '导航器',
        'Connectors': '连接器',
        'Connectors (%s)': '连接器 (%s)',
        'Enabled Database Connectors (%s)': '已启用的数据库连接器 (%s)',
        'Database Engines (On / Off)…': '数据库引擎 (开启 / 关闭)…',
        'Local listener detected': '已检测到本地监听',
        'Register…': '注册…',
        'Verify / Connect…': '验证 / 连接…',
        'Verify Endpoint': '验证端点',
        'Create Database…': '创建数据库…',
        'Register Database…': '注册数据库…',
        'Open in Separate Tab…': '在独立标签页中打开…',
        'Remove Server…': '移除服务器…',
        'Properties': '属性',
        'Statistics': '统计信息',
        'Apply Changes': '应用更改',
        'Save Settings': '保存设置',
        'Cancel': '取消',
        'Close': '关闭',
        'Apply': '应用',
        'Help': '帮助',
        'Settings': '设置',
    },
    'zh-Hant': {
        'Data Navigator': '資料導覽器',
        'Navigator': '導覽器',
        'Connectors': '連接器',
        'Connectors (%s)': '連接器 (%s)',
        'Enabled Database Connectors (%s)': '已啟用的資料庫連接器 (%s)',
        'Database Engines (On / Off)…': '資料庫引擎 (開啟 / 關閉)…',
        'Local listener detected': '已偵測到本機監聽',
        'Register…': '註冊…',
        'Verify / Connect…': '驗證 / 連線…',
        'Verify Endpoint': '驗證端點',
        'Create Database…': '建立資料庫…',
        'Register Database…': '註冊資料庫…',
        'Open in Separate Tab…': '在獨立分頁中開啟…',
        'Remove Server…': '移除伺服器…',
        'Properties': '屬性',
        'Statistics': '統計資訊',
        'Apply Changes': '套用變更',
        'Save Settings': '儲存設定',
        'Cancel': '取消',
        'Close': '關閉',
        'Apply': '套用',
        'Help': '說明',
        'Settings': '設定',
    },
    'ru': {
        'Data Navigator': 'Навигатор данных',
        'Navigator': 'Навигатор',
        'Connectors': 'Коннекторы',
        'Connectors (%s)': 'Коннекторы (%s)',
        'Enabled Database Connectors (%s)': 'Активные коннекторы БД (%s)',
        'Database Engines (On / Off)…': 'СУБД (Вкл / Выкл)…',
        'Local listener detected': 'Обнаружен локальный сервис',
        'Register…': 'Регистрация…',
        'Verify / Connect…': 'Проверить / Подключить…',
        'Verify Endpoint': 'Проверка подключения',
        'Create Database…': 'Создать базу данных…',
        'Register Database…': 'Зарегистрировать базу…',
        'Remove Server…': 'Удалить сервер…',
        'Properties': 'Свойства',
        'Statistics': 'Статистика',
        'Apply Changes': 'Применить изменения',
        'Save Settings': 'Сохранить настройки',
        'Cancel': 'Отмена',
        'Close': 'Закрыть',
        'Apply': 'Применить',
        'Help': 'Справка',
        'Settings': 'Настройки',
    },
    'pl': {
        'Data Navigator': 'Nawigator danych',
        'Navigator': 'Nawigator',
        'Connectors': 'Konektory',
        'Connectors (%s)': 'Konektory (%s)',
        'Properties': 'Właściwości',
        'Statistics': 'Statystyki',
        'Apply Changes': 'Zastosuj zmiany',
        'Save Settings': 'Zapisz ustawienia',
        'Cancel': 'Anuluj',
        'Close': 'Zamknij',
        'Apply': 'Zastosuj',
        'Help': 'Pomoc',
        'Settings': 'Ustawienia',
    },
    'cs': {
        'Data Navigator': 'Navigátor dat',
        'Navigator': 'Navigátor',
        'Connectors': 'Konektory',
        'Connectors (%s)': 'Konektory (%s)',
        'Properties': 'Vlastnosti',
        'Statistics': 'Statistiky',
        'Apply Changes': 'Použít změny',
        'Save Settings': 'Uložit nastavení',
        'Cancel': 'Zrušit',
        'Close': 'Zavřít',
        'Apply': 'Použít',
        'Help': 'Nápověda',
        'Settings': 'Nastavení',
    },
    'sv': {
        'Data Navigator': 'Datanavigator',
        'Navigator': 'Navigator',
        'Connectors': 'Anslutningar',
        'Connectors (%s)': 'Anslutningar (%s)',
        'Properties': 'Egenskaper',
        'Statistics': 'Statistik',
        'Apply Changes': 'Verkställ ändringar',
        'Save Settings': 'Spara inställningar',
        'Cancel': 'Avbryt',
        'Close': 'Stäng',
        'Apply': 'Verkställ',
        'Help': 'Hjälp',
        'Settings': 'Inställningar',
    },
    'id': {
        'Data Navigator': 'Navigator Data',
        'Navigator': 'Navigator',
        'Connectors': 'Konektor',
        'Connectors (%s)': 'Konektor (%s)',
        'Properties': 'Properti',
        'Statistics': 'Statistik',
        'Apply Changes': 'Terapkan Perubahan',
        'Save Settings': 'Simpan Pengaturan',
        'Cancel': 'Batal',
        'Close': 'Tutup',
        'Apply': 'Terapkan',
        'Help': 'Bantuan',
        'Settings': 'Pengaturan',
    },
}


def _load_shared_ui_catalogs() -> dict[str, dict[str, str]]:
    catalog_path = os.path.abspath(
        os.path.join(
            os.path.dirname(__file__),
            '..',
            '..',
            'static',
            'js',
            'cdeadmin_ui',
            'i18n',
            'ui_catalogs.json',
        )
    )
    try:
        with open(catalog_path, encoding='utf-8') as fh:
            payload = json.load(fh)
        gt = payload.get('gettext')
        if isinstance(gt, dict):
            return {
                str(loc): {str(k): str(v) for k, v in table.items() if isinstance(v, str)}
                for loc, table in gt.items()
                if isinstance(table, dict)
            }
    except Exception:
        pass
    return {}


def _load_locale_catalog(locale_code: str) -> dict[str, str]:
    code = locales.normalize(str(locale_code or 'en'), 'en')
    if code == 'en':
        return {}
    cached = _LOCALE_CATALOG_CACHE.get(code)
    if cached is not None:
        return cached
    merged: dict[str, str] = {}
    try:
        from babel.support import Translations
        translations_dir = os.path.join(current_app.root_path, 'translations')
        trans = Translations.load(translations_dir, [locales.gettext_name(code)])
        raw_catalog = getattr(trans, '_catalog', None) or {}
        for key, val in raw_catalog.items():
            if not isinstance(val, str) or not val:
                continue
            if isinstance(key, str) and key:
                merged[key] = val
            elif (
                isinstance(key, tuple)
                and len(key) == 2
                and key[1] == 0
                and isinstance(key[0], str)
                and key[0]
            ):
                merged.setdefault(key[0], val)
    except Exception:
        pass
    overlay = SCRATCHROBIN_UI_TRANSLATIONS.get(code) or SCRATCHROBIN_UI_TRANSLATIONS.get(code.split('-')[0]) or {}
    merged.update(overlay)
    shared = _load_shared_ui_catalogs()
    shared_overlay = shared.get(code) or shared.get(code.split('-')[0]) or {}
    merged.update(shared_overlay)
    if merged:
        _LOCALE_CATALOG_CACHE[code] = merged
    return merged
