##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The data dictionary of a model (docs/DESIGN_PLANNING.md DP-DOC-01, 02, 06, DP-D5).

The dictionary is **generated from the model**: every table and column of the physical level and every entity and attribute of the logical level, with
the type, keys and references the model holds. What the model cannot already say (a description, an owner, a sensitivity label) is kept **in the model**
under ``extensions.dictionary``, keyed by the element's stable id, so it is saved, versioned and carried with the design (a rename keeps its description).
A description given in the model's own logical attribute is shown as that element's description until a dictionary entry replaces it.

A **catalogue snapshot** (the live tables the person read) is compared with the model: differences are shown, never applied. A description that differs
from the database's own comment is shown side by side; **nothing is overwritten in either direction**. Writing descriptions back to the database as native
comments is a **plan**: statements per engine, sent to the native-operation review, never executed here. Where an engine cannot take the comment, the
plan says so with the reason instead of leaving it out.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from .erd_extensions import (
    ERD_ALTER_REVIEW_ADAPTER_ID,
    _ensure_erd_review_adapter,
    _get_operation_bus,
    inspect_erd_elements,
    mutate_erd_elements,
)
from .identifiers import uuid7
from .service import DesignStore, DesignStoreError

DICTIONARY_KEY = 'dictionary'
SENSITIVITY = ('', 'public', 'internal', 'confidential', 'restricted', 'personal')
MAX_DESCRIPTION = 2000
MAX_OWNER = 120
MAX_ENTRIES = 5000

# What each engine can take as a native comment (DP-DOC-02). The reason is shown whenever a comment cannot be written.
COMMENT_SUPPORT = {
    'postgresql': {'table': True, 'column': True},
    'firebird': {'table': True, 'column': True},
    'duckdb': {'table': True, 'column': True},
    'mysql': {'table': True, 'column': 'a MySQL column comment is part of the column\'s whole definition (type, nullability, default); Studio does not restate a live column from the model'},
    'mariadb': {'table': True, 'column': 'a MariaDB column comment is part of the column\'s whole definition (type, nullability, default); Studio does not restate a live column from the model'},
    'sqlite': {'table': 'SQLite has no comments on tables', 'column': 'SQLite has no comments on columns'},
}


class DictionaryError(DesignStoreError):
    """A refusal written to be shown."""


# -- the dictionary -------------------------------------------------------------------------------------------------------------------------------------------
def _entries(extensions: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    stored = extensions.get(DICTIONARY_KEY) if isinstance(extensions, Mapping) else None
    out: dict[str, dict[str, str]] = {}
    if isinstance(stored, Mapping):
        for element_id, entry in stored.items():
            if isinstance(entry, Mapping):
                out[str(element_id)] = {'description': str(entry.get('description') or ''), 'owner': str(entry.get('owner') or ''),
                                        'sensitivity': str(entry.get('sensitivity') or '')}
    return out


def _row(level: str, kind: str, table: Mapping, field: Mapping | None, entries: Mapping[str, Mapping[str, str]]) -> dict[str, Any]:
    element = field if field is not None else table
    entry = entries.get(str(element['id']), {})
    own = str(element.get('description') or element.get('note') or '') if field is not None or level == 'logical' else ''
    return {
        'level': level, 'kind': kind, 'element_id': element['id'], 'table_id': table['id'], 'table': table['name'], 'name': element['name'],
        'schema': str(table.get('schema') or ''), 'datatype': str(element.get('datatype') or '') if field is not None else '',
        'nullable': bool(element.get('nullable', True)) if field is not None else None, 'pk': bool(element.get('pk', False)) if field is not None else None,
        'unique': bool(element.get('unique', False)) if field is not None else None, 'references': str(element.get('references') or '') if field is not None else '',
        'description': entry.get('description') or own, 'owner': entry.get('owner', ''), 'sensitivity': entry.get('sensitivity', ''),
        'described_in_model': bool(entry.get('description')) or bool(own),
    }


def build_rows(state: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The dictionary of one model state: physical tables and columns first, then logical entities and attributes, each table before its columns."""
    entries = _entries(state.get('extensions') or {})
    rows: list[dict[str, Any]] = []
    for level, key in (('physical', 'physical_tables'), ('logical', 'logical_entities')):
        for table in state.get(key) or []:
            rows.append(_row(level, 'table', table, None, entries))
            for field in table.get('fields') or []:
                rows.append(_row(level, 'column', table, field, entries))
    return rows


def read_dictionary(store: DesignStore, *, design_id: str, version: int | None = None) -> dict[str, Any]:
    state = inspect_erd_elements(store, design_id=design_id, version=version)
    rows = build_rows(state)
    described = sum(1 for r in rows if r['description'])
    return {'design_id': design_id, 'title': state['title'], 'version': state['version'], 'head_version': state['head_version'], 'status': state['status'], 'rows': rows,
            'counts': {'tables': sum(1 for r in rows if r['kind'] == 'table'), 'columns': sum(1 for r in rows if r['kind'] == 'column'), 'described': described,
                       'undescribed': len(rows) - described, 'owned': sum(1 for r in rows if r['owner']),
                       'labelled': sum(1 for r in rows if r['sensitivity'])},
            'sensitivity_labels': [s for s in SENSITIVITY if s]}


def _clean(element_id: str, entry: Any) -> dict[str, str]:
    if not isinstance(entry, Mapping):
        raise DictionaryError('Each dictionary entry must give a description, an owner and a sensitivity.')
    unknown = set(entry) - {'description', 'owner', 'sensitivity'}
    if unknown:
        raise DictionaryError('A dictionary entry holds a description, an owner and a sensitivity only (not %s).' % ', '.join(sorted(unknown)))
    description, owner, sensitivity = str(entry.get('description') or '').strip(), str(entry.get('owner') or '').strip(), str(entry.get('sensitivity') or '').strip().lower()
    if len(description) > MAX_DESCRIPTION:
        raise DictionaryError('A description is at most %d characters.' % MAX_DESCRIPTION)
    if len(owner) > MAX_OWNER or '\n' in owner:
        raise DictionaryError('An owner is one line of at most %d characters.' % MAX_OWNER)
    if '\x00' in description or '\x00' in owner:
        raise DictionaryError('A description or an owner cannot hold a null character.')
    if sensitivity not in SENSITIVITY:
        raise DictionaryError('The sensitivity label must be one of: %s.' % ', '.join(s for s in SENSITIVITY if s))
    return {'description': description, 'owner': owner, 'sensitivity': sensitivity}


def save_entries(store: DesignStore, proc: Any, *, design_id: str, actor_id: int, entries: Any, expected_head_version: int | None = None,
                 note: str | None = None) -> dict[str, Any]:
    """Set or clear the dictionary entries of elements of the model's head version, as one new save point. An entry with nothing in it is removed.

    The element must exist in the model (a stale id is refused); a stale ``expected_head_version`` is refused by the store, as for every other edit."""
    if not isinstance(entries, Mapping) or not entries:
        raise DictionaryError('Give at least one element and its entry.')
    state = inspect_erd_elements(store, design_id=design_id)
    known = {str(r['element_id']) for r in build_rows(state)}
    merged = _entries(state.get('extensions') or {})
    for element_id, entry in entries.items():
        if str(element_id) not in known:
            raise DictionaryError('Element %s is not in this model; read the dictionary again.' % str(element_id)[:40])
        cleaned = _clean(str(element_id), entry)
        if any(cleaned.values()):
            merged[str(element_id)] = cleaned
        else:
            merged.pop(str(element_id), None)
    merged = {k: v for k, v in merged.items() if k in known}                                   # entries of elements the model no longer has go with them
    if len(merged) > MAX_ENTRIES:
        raise DictionaryError('A model holds at most %d dictionary entries.' % MAX_ENTRIES)
    extensions = dict(state.get('extensions') or {})
    extensions[DICTIONARY_KEY] = merged
    result = mutate_erd_elements(store, proc, design_id=design_id, actor_id=actor_id, payload={
        'extensions': extensions, 'expected_head_version': expected_head_version, 'note': note or 'Data dictionary: %d element%s described' % (len(entries), '' if len(entries) == 1 else 's')})
    return {'design': result['design'], 'rows': build_rows(result['elements']), 'saved': len(entries)}


def history(store: DesignStore, *, design_id: str, element_id: str, limit: int = 50) -> dict[str, Any]:
    """Who changed an element's description, owner or sensitivity, and when (DP-DOC-06): read from the design's own versions, newest first."""
    versions = sorted(store.list_versions(design_id), key=lambda v: v['version'])[-max(2, min(int(limit), 200)):]
    changes: list[dict[str, Any]] = []
    before: dict[str, str] | None = None
    for item in versions:
        state = inspect_erd_elements(store, design_id=design_id, version=item['version'])
        row = next((r for r in build_rows(state) if str(r['element_id']) == str(element_id)), None)
        now = {k: row[k] for k in ('description', 'owner', 'sensitivity')} if row else None
        if before is not None and now is not None and now != before:
            changes.append({'version': item['version'], 'saved_at': item.get('saved_at'), 'actor_id': item.get('actor_id'), 'note': item.get('note'),
                            'before': before, 'after': now})
        before = now if now is not None else before
    return {'design_id': design_id, 'element_id': element_id, 'changes': list(reversed(changes))}


# -- the differences with the database ------------------------------------------------------------------------------------------------------------------------
def _norm(name: Any) -> str:
    return str(name or '').strip().lower()


def compare(rows: list[Mapping[str, Any]], catalog_tables: Any) -> dict[str, Any]:
    """Physical tables and columns against a catalogue snapshot (``tables`` with ``columns`` and optional ``comment`` on each). Differences only:
    in the model and not the database, in the database and not the model, a different type or nullability, and a description that differs from the database's
    own comment (both shown). A snapshot that carries no comments says so; it is never read as 'the database has no comment'."""
    if not isinstance(catalog_tables, list):
        raise DictionaryError('Give the live tables as a list.')
    live = {_norm(t.get('name')): t for t in catalog_tables if isinstance(t, Mapping)}
    carries_comments = any('comment' in t or any('comment' in c for c in (t.get('columns') or t.get('fields') or []) if isinstance(c, Mapping)) for t in live.values())
    differences: list[dict[str, Any]] = []
    seen_tables = set()
    for table in (r for r in rows if r['level'] == 'physical' and r['kind'] == 'table'):
        seen_tables.add(_norm(table['name']))
        found = live.get(_norm(table['name']))
        if found is None:
            differences.append({'kind': 'missing_in_database', 'element_id': table['element_id'], 'table': table['name'], 'column': '', 'message': 'The table is in the model and not in the database.'})
            continue
        if carries_comments and (table['description'] or found.get('comment')) and str(found.get('comment') or '').strip() != table['description']:
            differences.append({'kind': 'description_differs', 'element_id': table['element_id'], 'table': table['name'], 'column': '', 'model': table['description'],
                                'database': str(found.get('comment') or ''), 'message': 'The model and the database describe the table differently.'})
        live_columns = {_norm(c.get('name')): c for c in (found.get('columns') or found.get('fields') or []) if isinstance(c, Mapping)}
        model_columns = [r for r in rows if r['level'] == 'physical' and r['kind'] == 'column' and r['table_id'] == table['table_id']]
        for column in model_columns:
            other = live_columns.pop(_norm(column['name']), None)
            if other is None:
                differences.append({'kind': 'missing_in_database', 'element_id': column['element_id'], 'table': table['name'], 'column': column['name'],
                                    'message': 'The column is in the model and not in the database.'})
                continue
            live_type = str(other.get('datatype') or other.get('type') or '')
            if live_type and column['datatype'] and _norm(live_type) != _norm(column['datatype']):
                differences.append({'kind': 'type_differs', 'element_id': column['element_id'], 'table': table['name'], 'column': column['name'], 'model': column['datatype'],
                                    'database': live_type, 'message': 'The type differs.'})
            if 'nullable' in other and bool(other['nullable']) != bool(column['nullable']):
                differences.append({'kind': 'nullability_differs', 'element_id': column['element_id'], 'table': table['name'], 'column': column['name'],
                                    'model': 'null allowed' if column['nullable'] else 'not null', 'database': 'null allowed' if other['nullable'] else 'not null',
                                    'message': 'Whether the column accepts null differs.'})
            if carries_comments and (column['description'] or other.get('comment')) and str(other.get('comment') or '').strip() != column['description']:
                differences.append({'kind': 'description_differs', 'element_id': column['element_id'], 'table': table['name'], 'column': column['name'],
                                    'model': column['description'], 'database': str(other.get('comment') or ''), 'message': 'The model and the database describe the column differently.'})
        for leftover in live_columns.values():
            differences.append({'kind': 'missing_in_model', 'element_id': None, 'table': table['name'], 'column': str(leftover.get('name') or ''),
                                'message': 'The column is in the database and not in the model.'})
    for name, found in live.items():
        if name not in seen_tables:
            differences.append({'kind': 'missing_in_model', 'element_id': None, 'table': str(found.get('name') or ''), 'column': '',
                                'message': 'The table is in the database and not in the model.'})
    return {'differences': differences, 'snapshot_has_comments': carries_comments,
            'note': None if carries_comments else 'The snapshot carries no comments, so descriptions were not compared.'}


# -- writing descriptions back, as a plan ---------------------------------------------------------------------------------------------------------------------
def _quote(name: str, engine: str) -> str:
    if engine in ('mysql', 'mariadb'):
        return '`%s`' % name.replace('`', '``')
    return '"%s"' % name.replace('"', '""')


def _literal(text: str, engine: str) -> str:
    out = text.replace("'", "''")
    if engine in ('mysql', 'mariadb'):                                                          # backslash is an escape in the default sql_mode
        out = out.replace('\\', '\\\\')
    return "'%s'" % out


def comment_plan(rows: list[Mapping[str, Any]], engine: str, catalog_tables: Any = None, *, only_ids: Any = None) -> dict[str, Any]:
    """Statements that give the database the model's descriptions as native comments. Only physical elements with a description; with a snapshot that carries
    comments, only those that differ; ``only_ids`` narrows to chosen elements. What the engine cannot take is listed with its reason, never dropped."""
    engine = str(engine or '').lower()
    support = COMMENT_SUPPORT.get(engine)
    if support is None:
        raise DictionaryError('Native comments are planned for %s; %s is not one of them.' % (', '.join(sorted(COMMENT_SUPPORT)), engine or 'no engine'))
    live: dict[str, Mapping] = {}
    carries = False
    if isinstance(catalog_tables, list):
        live = {_norm(t.get('name')): t for t in catalog_tables if isinstance(t, Mapping)}
        carries = any('comment' in t or any('comment' in c for c in (t.get('columns') or t.get('fields') or []) if isinstance(c, Mapping)) for t in live.values())
    wanted = {str(i) for i in only_ids} if only_ids else None
    statements: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    for row in rows:
        if row['level'] != 'physical' or not row['description'] or (wanted is not None and str(row['element_id']) not in wanted):
            continue
        found = live.get(_norm(row['table']))
        if live and found is None:
            continue                                                                            # not in the database: the table has to be created first
        if carries and found is not None:
            comment = found.get('comment') if row['kind'] == 'table' else next(
                (c.get('comment') for c in (found.get('columns') or found.get('fields') or []) if isinstance(c, Mapping) and _norm(c.get('name')) == _norm(row['name'])), None)
            if str(comment or '').strip() == row['description']:
                continue
        can = support[row['kind']]
        if can is not True:
            refused.append({'element_id': row['element_id'], 'table': row['table'], 'column': row['name'] if row['kind'] == 'column' else '', 'reason': can})
            continue
        table_sql = '%s.%s' % (_quote(row['schema'], engine), _quote(row['table'], engine)) if row['schema'] and engine in ('postgresql', 'duckdb') and row['schema'] != 'public' \
            else _quote(row['table'], engine)
        text = _literal(row['description'], engine)
        if engine in ('mysql', 'mariadb'):
            sql = 'ALTER TABLE %s COMMENT = %s;' % (table_sql, text)
        elif row['kind'] == 'table':
            sql = 'COMMENT ON TABLE %s IS %s;' % (table_sql, text)
        else:
            sql = 'COMMENT ON COLUMN %s.%s IS %s;' % (table_sql, _quote(row['name'], engine), text)
        statements.append({'element_id': row['element_id'], 'table': row['table'], 'column': row['name'] if row['kind'] == 'column' else '', 'statement': sql})
    return {'engine': engine, 'statements': statements, 'refused': refused, 'executed': False,
            'migration_sql': '\n'.join(s['statement'] for s in statements),
            'note': 'A comment changes metadata only; no data is touched. Review the statements; Studio runs nothing until the review approves it.'}


def submit_comment_plan(plan: Mapping[str, Any], *, design_id: str, design_key: str, version: int, actor_id: int, endpoint_id: str, app: Any = None,
                        bus: Any = None, approvers: Any = (), idempotency_key: str | None = None) -> dict[str, Any]:
    """Queue the plan on the native-operation review (``awaiting_approval``); nothing is executed."""
    from pgadmin.cdeadmin.operations import OperationRequest
    if not plan.get('statements'):
        raise DictionaryError('There is nothing to write: every description is already in the database, or none was chosen.')
    bus = _get_operation_bus(app, bus)
    _ensure_erd_review_adapter(bus)
    request = OperationRequest(
        operation_kind='erd.dictionary_comments', capability_id='erd.deploy.alter_plan', risk_class='write', adapter_id=ERD_ALTER_REVIEW_ADAPTER_ID,
        target_resource_id='endpoint:%s:design:%s@v%s' % (endpoint_id, design_id, version),
        payload={'design_id': design_id, 'design_key': design_key, 'desired_version': version, 'endpoint_id': endpoint_id, 'target_engine': plan['engine'],
                 'migration_format': 'plain_sql', 'migration_sql': plan['migration_sql'], 'statements': [s['statement'] for s in plan['statements']],
                 'risk_summary': {'metadata_only': len(plan['statements'])},
                 'destructive_warning': 'Native comments are metadata; no data is changed and each comment can be set again.'},
        approval_required=True)
    approvers = tuple(str(a) for a in (approvers or ()) if str(a).strip())
    submitted = bus.submit(request, principal='user:%d' % int(actor_id), idempotency_key=str(idempotency_key or uuid7()), readers=approvers, approvers=approvers)
    op_id = submitted['operation_id']
    bus.validate(op_id, 'user:%d' % int(actor_id))
    previewed = bus.preview(op_id, 'user:%d' % int(actor_id))
    return {'operation_id': op_id, 'stage': previewed['stage'], 'statement_count': len(plan['statements']), 'refused': plan['refused'], 'applied_immediately': False,
            'submitted_at': datetime.now(timezone.utc).isoformat(), 'operation': previewed}
