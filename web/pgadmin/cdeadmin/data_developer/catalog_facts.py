##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What each engine's catalog capture says about a schema object, reduced to the facts that can be compared between two databases.

The captures differ in shape, so each shape has one function here:

* PostgreSQL holds the raw catalog rows (object numbers everywhere) with the columns inside the table;
* MySQL and MariaDB hold ``SHOW CREATE`` text (which names the database) with the columns inside the table;
* Firebird lists columns as objects, names constraints and key indexes automatically, and marks few system objects as such;
* SQLite and DuckDB captures are already in a comparable shape.

Every function returns ``rows``: ``{'id', 'kind', 'path', 'native', 'normalized', 'parent'}``, with ``path`` relative to the database.
Where a table has no definition text, one is written from its columns and marked ``ddl_written``, so a plan can say so.
"""

from __future__ import annotations

import re

MARKS = {'mysql': '`', 'mariadb': '`'}


def quoted(engine, name):
    mark = MARKS.get(engine, '"')
    return mark + str(name).replace(mark, mark * 2) + mark


def _table_ddl(engine, path, columns):
    """``CREATE TABLE`` from column facts, or None when any column's type is unknown. Constraints and indexes are separate objects."""
    parts = []
    for column in columns:
        facts = column['catalog_metadata']
        if not facts.get('data_type'):
            return None
        text = '%s %s' % (quoted(engine, column['name']), facts['data_type'])
        if facts.get('default') not in (None, ''):
            text += ' DEFAULT %s' % facts['default']
        if facts.get('nullable') is False:
            text += ' NOT NULL'
        parts.append(text)
    if not parts:
        return None
    return 'CREATE TABLE %s (\n  %s\n)' % ('.'.join(quoted(engine, p) for p in path), ',\n  '.join(parts))


def _column_row(table, name, facts, normalized):
    path = table['path'] + [name]
    return {'id': '%s/column/%s' % (table['id'], name), 'kind': 'column', 'path': path, 'parent': table['id'], 'normalized': normalized,
            'native': {'catalog_metadata': facts}}


# -- PostgreSQL ----------------------------------------------------------------------------------------------------------------------

PG_RELATION_FACTS = ('relkind', 'relpersistence', 'reloptions', 'relrowsecurity', 'relforcerowsecurity', 'relreplident',
                     'access_method_name', 'tablespace_name', 'partition_key_sql', 'partition_bound_sql', 'owner_name')
PG_OID_KEY = re.compile(r'(?i)^(oid|.*oid|.*namespace|.*owner|.*acl|relfilenode|reltype|reltoastrelid|relpages|reltuples|relallvisible|'
                        r'relallfrozen|relfrozenxid|relminmxid|relrewrite)$')
PG_TABLES = ('r', 'p', 'v', 'm', 'f')


def _pg_row(row):
    return {key: value for key, value in row.items()
            if not PG_OID_KEY.match(key) and not (isinstance(value, str) and value.lstrip('-').isdigit() and len(value) > 0)
            and not (isinstance(value, list) and value and all(str(item).isdigit() for item in value))}


def postgresql(items):
    rows = []
    for item in items:
        native, kind = item['native'], item['kind']
        catalog_row = native.get('catalog_row') or {}
        if kind == 'type':
            # Every table brings a row type and an array type with it; they are the table, not separate objects.
            if str(catalog_row.get('typrelid') or '0') != '0' and catalog_row.get('typtype') == 'c':
                continue
            if str(catalog_row.get('typelem') or '0') != '0' and str(catalog_row.get('typname') or '').startswith('_'):
                continue
        relation = native.get('catalog') == 'pg_class' and catalog_row.get('relkind') in PG_TABLES
        row = {key: catalog_row.get(key) for key in PG_RELATION_FACTS} if relation else _pg_row(catalog_row)
        normalized = {'definition': native.get('definition'), 'comment': native.get('comment'), 'row': row}
        if native.get('definition'):
            native = {**native, 'ddl': native['definition'] if str(native['definition']).upper().startswith('CREATE') else None}
        entry = {**item, 'native': {key: value for key, value in native.items() if key not in ('children', 'catalog_row', 'dependencies')},
                 'normalized': normalized}
        columns = []
        if relation:
            for column in sorted((native.get('children') or {}).get('pg_attribute') or [], key=lambda c: c.get('attnum') or 0):
                if column.get('attisdropped') or (column.get('attnum') or 0) < 1:
                    continue
                facts = {'data_type': column.get('formatted_type'), 'nullable': not column.get('attnotnull'),
                         'default': column.get('default_expression')}
                compared = {**facts, 'generated': column.get('generated_expression'), 'identity': column.get('attidentity') or None,
                            'comment': column.get('comment'), 'position': column.get('attnum')}
                columns.append({'name': str(column.get('attname')), 'catalog_metadata': facts, 'compared': compared})
            normalized['columns'] = [{'name': c['name'], **c['compared']} for c in columns]
            plain = (catalog_row.get('relkind') == 'r' and catalog_row.get('relpersistence') == 'p' and not catalog_row.get('reloptions')
                     and not catalog_row.get('partition_bound_sql') and not any(c['compared']['generated'] or c['compared']['identity']
                                                                               for c in columns))
            if plain:
                ddl = _table_ddl('postgresql', entry['path'], columns)
                if ddl:
                    entry['native'].update(ddl=ddl, ddl_written=True)
        elif catalog_row.get('relkind') in ('i', 'I'):
            entry['native']['backs_constraint'] = any(d.get('deptype') == 'i' and str(d.get('refclassid')) == '2606'
                                                      for d in item['native'].get('dependencies') or [])
        elif kind == 'constraint' and native.get('definition'):
            definition = str(native['definition'])
            entry['native']['ddl'] = None
            if not definition.upper().startswith('NOT NULL') and len(entry['path']) >= 2:
                entry['native']['ddl'] = 'ALTER TABLE %s ADD CONSTRAINT %s %s' % (
                    '.'.join(quoted('postgresql', p) for p in entry['path'][:-1]), quoted('postgresql', entry['path'][-1]), definition)
            else:
                entry['native']['stated_with_column'] = True
        rows.append(entry)
        rows.extend(_column_row(entry, c['name'], c['catalog_metadata'], c['compared']) for c in columns)
    return rows


# -- MySQL and MariaDB ---------------------------------------------------------------------------------------------------------------

AUTO_INCREMENT = re.compile(r'\s+AUTO_INCREMENT=\d+')
NUMERIC = re.compile(r'(?i)^(tinyint|smallint|mediumint|int|integer|bigint|decimal|numeric|float|double|real|bit|year)')


def _mysql_default(engine, column):
    """The column default as SQL. MariaDB reports SQL already; MySQL reports the bare value, which text needs quoting."""
    value = column.get('column_default')
    if value is None or engine == 'mariadb':
        return None if value == 'NULL' else value
    text = str(value)
    if NUMERIC.match(str(column.get('column_type') or '')) or text.upper().startswith('CURRENT_TIMESTAMP'):
        return text
    if 'DEFAULT_GENERATED' in str(column.get('extra') or ''):
        return '(%s)' % text
    return "'%s'" % text.replace('\\', '\\\\').replace("'", "''")


def _without_database(value, database):
    if isinstance(value, str):
        return AUTO_INCREMENT.sub('', value.replace('`%s`.' % database.replace('`', '``'), '') if database else value)
    if isinstance(value, dict):
        return {k: _without_database(v, database) for k, v in value.items()
                if not (str(k).endswith('_schema') or str(k).endswith('_catalog') or k in ('privileges', 'database', 'definition_context'))}
    if isinstance(value, list):
        return [_without_database(v, database) for v in value]
    return value


def mysql(items, engine):
    rows = []
    for item in items:
        native = item['native']
        database = str(native.get('database') or '')
        catalog_row = native.get('catalog_row') or {}
        children = native.get('children') or {}
        if item['kind'] in ('table', 'view'):
            catalog_row = {key: catalog_row.get(key) for key in ('table_type', 'engine', 'table_collation', 'create_options', 'table_comment')}
        normalized = _without_database({'definition': native.get('definition'), 'row': catalog_row,
                                        'children': {k: v for k, v in children.items() if k != 'COLUMNS'}}, database)
        for name in ('created', 'last_altered'):
            normalized['row'].pop(name, None)
        ddl = _without_database(native['definition'], database) if isinstance(native.get('definition'), str) else None
        entry = {**item, 'normalized': normalized,
                 'native': {'ddl': ddl, 'definition': ddl, 'database': database, 'comment': catalog_row.get('table_comment')}}
        columns = []
        for column in sorted(children.get('COLUMNS') or [], key=lambda c: c.get('ordinal_position') or 0):
            facts = {'data_type': column.get('column_type'), 'nullable': str(column.get('is_nullable')).upper() == 'YES',
                     'default': _mysql_default(engine, column)}
            compared = {**facts, 'extra': column.get('extra') or None, 'character_set': column.get('character_set_name'),
                        'collation': column.get('collation_name'), 'comment': column.get('column_comment') or None,
                        'generation': column.get('generation_expression') or None, 'position': column.get('ordinal_position')}
            columns.append({'name': str(column.get('column_name')), 'catalog_metadata': facts, 'compared': compared})
        if columns:
            normalized['columns'] = [{'name': c['name'], **c['compared']} for c in columns]
        rows.append(entry)
        rows.extend(_column_row(entry, c['name'], c['catalog_metadata'], c['compared']) for c in columns)
    return rows


# -- Firebird ------------------------------------------------------------------------------------------------------------------------

FB_SYSTEM = ('RDB$', 'MON$', 'SEC$')
FB_SKIPPED = frozenset({'privilege', 'collation', 'character-set', 'storage-file', 'publication'})
FB_NOT_COMPARED = frozenset({'privileges', 'security_class', 'default_security_class', 'relation_id', 'flags', 'property_sections', 'alteration',
                             'type_editor', 'owner', 'statistics', 'system_flag', 'system_object', 'generator_name'})
FB_SIMPLE = {'7': 'SMALLINT', '8': 'INTEGER', '16': 'BIGINT', '10': 'FLOAT', '27': 'DOUBLE PRECISION', '12': 'DATE', '13': 'TIME',
             '35': 'TIMESTAMP', '23': 'BOOLEAN', '26': 'INT128', '24': 'DECFLOAT(16)', '25': 'DECFLOAT(34)'}


def _fb_type(native):
    """The column's type as SQL where the catalog facts settle it exactly; None otherwise (never a guess)."""
    domain = str(native.get('domain') or '')
    if domain and not domain.startswith('RDB$'):
        return quoted('firebird', domain)
    code = str(native.get('field_type') or '')
    sub_type, scale = str(native.get('field_sub_type') or '0'), str(native.get('field_scale') or '0')
    if code in ('7', '8', '16', '26') and (sub_type in ('1', '2') or scale not in ('0', 'None')):
        precision = native.get('field_precision')
        if not precision:
            return None
        return '%s(%s,%d)' % ('DECIMAL' if sub_type == '2' else 'NUMERIC', precision, -int(scale))
    if code in ('14', '37'):
        length = native.get('character_length')
        if not length or native.get('character_set') not in (None, ''):
            return None
        return '%s(%s)' % ('CHAR' if code == '14' else 'VARCHAR', length)
    return FB_SIMPLE.get(code)


def _fb_default(source):
    if not source:
        return None
    return re.sub(r'(?i)^\s*DEFAULT\s+', '', str(source)).strip() or None


# The server's own recreation statements pin the names it once made up; the target makes its own.
FB_AUTO_NAMES = re.compile(r'CONSTRAINT "?INTEG_\d+"? |\s+USING(?: ASCENDING| DESCENDING)? INDEX "?RDB\$[^",)\s;]+"?')


def firebird(items):
    rows = []
    # Tables whose own definition already states their constraints.
    complete = {item['id'] for item in items if item['kind'] == 'table' and item['native'].get('ddl')}
    for item in items:
        native, kind, path = item['native'], item['kind'], item['path']
        if kind in FB_SKIPPED or not path:
            continue
        if any(part.startswith(FB_SYSTEM) for part in path[:-1] if kind != 'constraint') or path[0].startswith(FB_SYSTEM):
            continue
        if path[-1].startswith(FB_SYSTEM) and kind != 'index':
            continue
        normalized = {key: value for key, value in native.items() if key not in FB_NOT_COMPARED}
        if str(normalized.get('domain') or '').startswith('RDB$'):
            normalized.pop('domain')
        entry = {**item, 'normalized': normalized, 'native': dict(native)}
        for key in ('ddl', 'recreation_statements'):
            normalized.pop(key, None)
        entry['native'].pop('recreation_statements', None)
        if isinstance(entry['native'].get('ddl'), str):
            entry['native']['ddl'] = FB_AUTO_NAMES.sub('', entry['native']['ddl'])
        if kind == 'constraint' and item.get('parent') in complete:
            entry['native']['stated_with_table'] = True
        # Names the server made up differ between two databases that are the same, so they are named by what they cover.
        if kind == 'index' and path[-1].startswith('RDB$'):
            covered = ', '.join(str(s.get('field_name')) for s in native.get('segments') or [])
            entry['path'] = path[:-1] + ['(key on %s)' % covered]
            normalized.pop('segments', None)
            normalized['columns'] = covered
            entry['native']['backs_constraint'] = True
        elif kind == 'constraint':
            if path[-1].startswith('INTEG_'):
                covered = native.get('not_null_column') or native.get('index_name') or ''
                if str(covered).startswith('RDB$') or not covered:
                    covered = ''
                entry['path'] = path[:-1] + ['(%s%s)' % (str(native.get('constraint_type') or 'constraint').strip(),
                                                         ' ' + str(covered) if covered else '')]
            if str(native.get('constraint_type') or '').strip() == 'NOT NULL':
                entry['native']['stated_with_column'] = True
            normalized.pop('backing_index', None)
            if str(normalized.get('index_name') or '').startswith('RDB$'):
                normalized.pop('index_name')
        elif kind == 'column':
            entry['native'] = {**native, 'catalog_metadata': {'data_type': _fb_type(native), 'nullable': str(native.get('not_null') or '0') != '1',
                                                              'default': _fb_default(native.get('default_source'))}}
        rows.append(entry)
    for table in [row for row in rows if row['kind'] == 'table']:
        columns = sorted((row for row in rows if row['kind'] == 'column' and row.get('parent') == table['id']),
                         key=lambda row: int(row['native'].get('position') or 0))
        facts = [{'name': row['path'][-1], 'catalog_metadata': row['native']['catalog_metadata']} for row in columns]
        table['normalized']['columns'] = [{'name': row['path'][-1], **{k: v for k, v in row['normalized'].items()
                                                                       if k != 'navigator_parent_resource_id'}} for row in columns]
        ddl = _table_ddl('firebird', table['path'], facts)
        if ddl and table['native'].get('relation_type') in (0, None) and not table['native'].get('external_file'):
            table['native'].update(ddl=ddl, ddl_written=True)
    return rows


def plain(items):
    """SQLite and DuckDB: the capture is already comparable."""
    return [{**item, 'normalized': dict(item['native'])} for item in items]


def facts(engine, items):
    if engine == 'postgresql':
        return postgresql(items)
    if engine in ('mysql', 'mariadb'):
        return mysql(items, engine)
    if engine == 'firebird':
        return firebird(items)
    return plain(items)
