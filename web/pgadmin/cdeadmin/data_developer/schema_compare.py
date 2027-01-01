##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The host side of Schema Comparison (docs/DATA_DEVELOPER.md DD-CMP-01, 04).

The Schema Comparison screens are provider-neutral; this module turns each engine's own catalog capture into their snapshot shape and writes the
statements of a change plan *for review*. It never executes anything: a plan from a comparison is exported, not applied (DD principle 3; deploying
is DD-DEP, which is not built), and every statement Studio cannot write faithfully is a comment that says so.

* ``Capture`` obtains the engine's resources (the same capture the catalog dialogs use).
* ``snapshot`` makes the comparison objects: schema objects only, volatile facts (object numbers, row estimates) left out of what is compared,
  nothing that looks like a credential, and names relative to the database so two databases line up.
* ``render`` writes one operation's statement. ``check_target`` re-reads the target and says whether it still is what was compared.
"""

from __future__ import annotations

import hashlib
import json
import re

from . import catalog_facts

ENGINES = ('postgresql', 'mysql', 'mariadb', 'firebird', 'sqlite', 'duckdb')

# Resource kinds that are not part of a database's schema: server and runtime facts, built-in code, accounts and settings.
EXCLUDED_KINDS = frozenset({
    'database', 'server', 'attached-database', 'metric', 'service-operation', 'pragma', 'native-function', 'native-collation',
    'native-module', 'module', 'setting', 'configuration', 'variable', 'status-variable', 'system-variable', 'user', 'role', 'session', 'process',
    'plugin', 'component', 'engine', 'extension-available', 'tablespace', 'replication-slot', 'privilege',
    'monitor', 'log', 'job', 'lock', 'transaction', 'connection', 'attachment', 'server-status', 'file', 'filespace', 'host', 'account', 'grant', 'privilege',
})
# Facts that differ between two equal schemas, so they are not compared.
VOLATILE = re.compile(r'(?i)^(oid|.*_oid|resource_id|navigator_parent_resource_id|statistics|state|estimated_rows|row_count|data_type_id|'
                      r'generation|observed_at|last_.*|create_time|update_time|check_time|created|modified|auto_increment|table_rows|'
                      r'data_length|index_length|data_free|avg_row_length|max_data_length|cardinality|object_id|relation_id|owner_oid|'
                      r'page_count|logical_size_bytes|physical_file_bytes|constraint_index)$')
SECRET = re.compile(r'(?i)(password|passwd|secret|token|private.?key|credential)')
# For the embedded engines these are facts about the running library, not about the database.
EMBEDDED_ONLY_EXCLUDED = frozenset({'extension', 'compile-option'})
ALIKE = frozenset({'mysql', 'mariadb'})


class SchemaCompareRefused(ValueError):
    """A request the host will not carry out; the message says why and is safe to show."""


def _clean(value, *, volatile):
    if isinstance(value, dict):
        return {str(key): _clean(item, volatile=volatile) for key, item in value.items()
                if not SECRET.search(str(key)) and not (volatile and VOLATILE.match(str(key)))}
    if isinstance(value, (list, tuple)):
        return [_clean(item, volatile=volatile) for item in value]
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if value == value and value not in (float('inf'), float('-inf')) else str(value)
    return str(value)


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def _native(resource, engine):
    return resource.get('extensions', {}).get(engine, {}).get('native', resource.get('native', {})) or {}


def snapshot(resources, engine, *, complete=True, version=''):
    """``(value, warnings, support_state, version)`` for a capture's ``resources``."""
    kept = []
    roots = []
    for resource in resources:
        kind = str(resource.get('resource_kind') or '')
        path = [str(part) for part in (resource.get('display_path') or [])]
        native = _native(resource, engine)
        if kind in ('database', 'server', 'attached-database'):
            roots.append(path)
            version = version or str(native.get('server_version') or native.get('engine_version') or native.get('sqlite_version') or '')
            continue
        if kind in EXCLUDED_KINDS or (engine in ('sqlite', 'duckdb') and kind in EMBEDDED_ONLY_EXCLUDED) or native.get('system_object') is True:
            continue
        kept.append({'id': resource['resource_id'], 'kind': kind, 'path': path, 'native': native,
                     'parent': native.get('navigator_parent_resource_id'), 'name': str(resource.get('display_name') or '')})
    # Names are relative to the database that was captured, so one database lines up with another of a different name.
    if engine == 'postgresql':
        for item in kept:
            item['path'] = item['path'][1:] or item['path']
    elif engine == 'duckdb':
        for item in kept:
            root = max((r for r in roots if r and item['path'][:len(r)] == r and len(item['path']) > len(r)), key=len, default=[])
            item['path'] = item['path'][len(root):] if root else item['path'][1:] or item['path']
    elif engine in ALIKE and len({item['path'][0] for item in kept if item['path']}) == 1:
        # One database was captured: its name is not part of an object's name.
        for item in kept:
            item['path'] = item['path'][1:] or item['path']
    elif engine == 'sqlite':
        for item in kept:
            if len(item['path']) > 1 and item['path'][0] == 'main':
                item['path'] = item['path'][1:]
    rows = catalog_facts.facts(engine, kept)
    ids = {row['id'] for row in rows}
    objects = []
    for row in rows:
        name = '.'.join(row['path']) or row.get('name') or row['id']
        normalized = _clean(row['normalized'], volatile=True)
        normalized.pop('system_object', None)
        for column in normalized.get('columns') or []:
            if isinstance(column, dict):
                column.pop('database', None)
        native = row['native']
        objects.append({
            'id': row['id'], 'kind': row['kind'].lower().replace('_', '-').replace(' ', '-') or 'object', 'qualifiedName': name[:1000],
            'displayName': str(row['path'][-1] if row['path'] else name)[:1000], 'parentId': row.get('parent') if row.get('parent') in ids else None,
            'nativeId': None, 'normalized': normalized, 'native': {**_clean(native, volatile=False), 'path': row['path']},
            'dependencies': [], 'children': [],
            'comment': str(native.get('comment') or (native.get('catalog_metadata') or {}).get('comment') or native.get('description') or '')})
    objects.sort(key=lambda item: item['id'])
    revision = hashlib.sha256(_canonical(sorted(
        ([item['kind'], item['qualifiedName'], item['normalized']] for item in objects), key=_canonical)).encode('utf-8')).hexdigest()
    warnings = []
    state = 'supported_via_cdeadmin'
    if not complete:
        state = 'partial'
        warnings.append('The server did not show every object to this account, so differences may be missing.')
    if engine == 'firebird':
        warnings.append('Grants, collations and character sets are not compared for Firebird.')
    if not objects:
        warnings.append('No schema objects were found.')
    return {'objects': objects, 'revision': revision}, warnings, state, version or engine


class SchemaCompare:
    """``capture(side)`` returns ``(engine, resources, complete)`` after the permission checks; this class does the rest."""

    def __init__(self, capture):
        self._capture = capture

    def capture(self, side, source_ref=None):
        engine, resources, complete = self._capture(side)
        if engine not in ENGINES:
            raise SchemaCompareRefused('Schema comparison is not available for this engine yet.')
        value, warnings, state, version = snapshot(resources, engine, complete=complete)
        value.update({'schema': 'cdeadmin.schema-compare.snapshot.v1', 'schemaVersion': 1,
                      'snapshotId': 'snapshot-%s-%s' % (engine, value['revision'][:24]), 'engine': engine})
        return {'supportState': state, 'providerVersion': version, 'warnings': warnings, 'value': value,
                'evidence': {'capture': 'engine catalog', 'objects': len(value['objects'])}, 'nativeDetails': {'engine': engine}}

    def check_target(self, side, expected_revision):
        engine, resources, complete = self._capture(side)
        value, warnings, _state, version = snapshot(resources, engine, complete=complete)
        return {'unchanged': value['revision'] == expected_revision, 'revision': value['revision'], 'providerVersion': version,
                'engine': engine, 'warnings': warnings}


def quote(engine, name):
    if not isinstance(name, str) or not name or '\x00' in name or len(name) > 1024:
        raise SchemaCompareRefused('An object has a name Studio cannot write safely.')
    mark = '`' if engine in ALIKE else '"'
    return mark + name.replace(mark, mark * 2) + mark


# Kinds with a plain DROP statement that names the object alone (with its schema).
DROPPABLE = {'table': 'TABLE', 'view': 'VIEW', 'materialized-view': 'MATERIALIZED VIEW', 'sequence': 'SEQUENCE', 'domain': 'DOMAIN',
             'type': 'TYPE', 'index': 'INDEX', 'virtual-table': 'TABLE', 'fts-table': 'TABLE'}


def _qualified(engine, name_parts):
    return '.'.join(quote(engine, part) for part in name_parts)


def _commented(text):
    return '\n'.join('-- ' + line for line in str(text).splitlines() or [''])


def render(engine, operation, source=None, parent_in_target=False, source_engine=None):
    """One operation's statement: ``{nativeStatement, executable, warnings, nativeDetails}``.

    ``operation`` is the plan's ``{action, kind, qualifiedName}``; ``source`` the snapshot object it copies from (or, for a drop, the object removed).
    """
    if engine not in ENGINES:
        raise SchemaCompareRefused('Schema comparison is not available for this engine yet.')
    action = operation.get('action')
    kind = str(operation.get('kind') or '')
    name = str(operation.get('qualifiedName') or '')
    if action not in ('create', 'alter', 'drop', 'move') or not kind or not name:
        raise SchemaCompareRefused('The change operation is incomplete.')
    source = source if isinstance(source, dict) else {}
    native = source.get('native') if isinstance(source.get('native'), dict) else {}
    ddl = native.get('ddl') if isinstance(native.get('ddl'), str) and native.get('ddl').strip() else None
    # The path is the object's real one, so a name that holds a dot is still quoted as one name.
    parts = native.get('path') if isinstance(native.get('path'), list) else name.split('.')
    warnings = []

    def out(statement, executable=True):
        return {'nativeStatement': statement, 'executable': executable, 'warnings': warnings, 'nativeDetails': {'engine': engine, 'for': 'review'}}

    def unwritten(why):
        warnings.append(why)
        text = '-- Studio has no statement for this %s of the %s %s. %s' % (action, kind, name, why)
        if ddl:
            text += '\n-- Its definition in the source:\n' + _commented(ddl)
        return out(text, False)

    if action != 'drop' and source_engine and source_engine != engine and not (source_engine in ALIKE and engine in ALIKE):
        return unwritten('The source is %s and the target %s; its SQL cannot be reused. Converting between engines is not built.'
                         % (source_engine, engine))
    column_type = (native.get('catalog_metadata') or {}).get('data_type') if isinstance(native.get('catalog_metadata'), dict) else None
    if action == 'create':
        if kind == 'column':
            if not parent_in_target:
                return out('-- The column %s is created with its table.' % name, False)
            if not column_type or len(parts) < 2:
                return unwritten('The column type is not in the catalog.')
            facts = native['catalog_metadata']
            word = '' if engine == 'firebird' else 'COLUMN '
            statement = 'ALTER TABLE %s ADD %s%s %s' % (_qualified(engine, parts[:-1]), word, quote(engine, parts[-1]), column_type)
            if facts.get('default') not in (None, ''):
                statement += ' DEFAULT %s' % facts['default']
            if facts.get('nullable') is False:
                statement += ' NOT NULL'
                warnings.append('A NOT NULL column without a default is refused by a table that has rows.')
            return out(statement + ';')
        if native.get('stated_with_column') or (native.get('backs_constraint') and parent_in_target is False):
            return out('-- The %s %s comes with its %s.' % (kind, name, 'column' if native.get('stated_with_column') else 'constraint'), False)
        if native.get('stated_with_table') and parent_in_target is False:
            return out('-- The %s %s comes with its table.' % (kind, name), False)
        if ddl:
            if native.get('ddl_written'):
                warnings.append('Written from the catalog\'s column facts: check storage options, ownership and anything the columns do not state.')
            return out(ddl.strip().rstrip(';') + ';')
        return unwritten('The catalog capture holds no definition for it.')
    if action == 'drop':
        warnings.append('Dropping removes the data it holds; it cannot be recreated from the schema.')
        if kind == 'column':
            if len(parts) < 2:
                return unwritten('Its table is not known.')
            word = '' if engine == 'firebird' else 'COLUMN '
            return out('ALTER TABLE %s DROP %s%s;' % (_qualified(engine, parts[:-1]), word, quote(engine, parts[-1])))
        if native.get('backs_constraint'):
            return unwritten('The index belongs to a constraint and goes when that is dropped.')
        if kind == 'constraint' and len(parts) >= 2 and not str(parts[-1]).startswith('(') and engine in ('postgresql', 'firebird'):
            return out('ALTER TABLE %s DROP CONSTRAINT %s;' % (_qualified(engine, parts[:-1]), quote(engine, parts[-1])))
        if kind == 'trigger':
            return out('DROP TRIGGER %s;' % quote(engine, parts[-1]))
        word = DROPPABLE.get(kind)
        if word is None:
            return unwritten('This kind of object is dropped by the engine\'s own tool.')
        if kind == 'index':
            if engine in ALIKE:
                if len(parts) < 2:
                    return unwritten('Its table is not known.')
                return out('DROP INDEX %s ON %s;' % (quote(engine, parts[-1]), _qualified(engine, parts[:-1])))
            parts = parts[:-2] + parts[-1:] if len(parts) > 1 else parts
        return out('DROP %s %s;' % (word, _qualified(engine, parts)))
    return unwritten('A change to an existing object depends on its data; review it with the engine\'s own schema plan.')
