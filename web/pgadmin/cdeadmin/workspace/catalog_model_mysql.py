##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Neutral catalog model (see catalog_model.py) for MySQL and MariaDB.

Reads the INFORMATION_SCHEMA rows the catalog capture keeps under a relation's
native ``children``: COLUMNS, STATISTICS, KEY_COLUMN_USAGE and
REFERENTIAL_CONSTRAINTS (keys are the lower-cased column names).  Nothing here
runs SQL.
"""
from .firebird_catalog_export import native_metadata

RELATION_KINDS = {'table': 'table', 'view': 'view', 'materialized-view': 'view'}


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _default(engine, column):
    value = column.get('column_default')
    if value is None:
        return ''
    value = str(value)
    # MariaDB reports a literal NULL default as the text NULL.
    if engine == 'mariadb' and value.upper() == 'NULL':
        return ''
    return value


def build_tables(engine, items, provenance):
    if engine not in ('mysql', 'mariadb'):
        raise ValueError('Unsupported catalog model engine')
    relations = []
    for row in items:
        if row.get('resource_kind') in RELATION_KINDS:
            native = native_metadata(row, engine)
            schema = native.get('database') or (row.get('display_path') or [''])[0]
            relations.append((schema, row['display_name'], row, native))
    relations.sort(key=lambda entry: (entry[0], entry[1], entry[2]['resource_id']))
    known = {(schema, name) for schema, name, _, _ in relations}
    tables, warnings = [], []
    actions_missing = False
    for schema, name, row, native in relations:
        children = native.get('children', {})
        label = schema + '.' + name
        # Primary key: KEY_COLUMN_USAGE 'PRIMARY', else STATISTICS 'PRIMARY'.
        pk = {c['column_name'] for c in children.get('KEY_COLUMN_USAGE', [])
              if c.get('constraint_name') == 'PRIMARY' and c.get('column_name')}
        if not pk:
            pk = {c['column_name'] for c in children.get('STATISTICS', [])
                  if c.get('index_name') == 'PRIMARY' and c.get('column_name')}
        # Indexes from STATISTICS, grouped by name in key order.
        grouped = {}
        for stat in children.get('STATISTICS', []):
            if stat.get('index_name') == 'PRIMARY':
                continue
            grouped.setdefault(stat['index_name'], []).append(stat)
        indexes, unique_single = [], set()
        for index_name in sorted(grouped):
            parts = sorted(grouped[index_name], key=lambda s: _int(s.get('seq_in_index')))
            columns = [p['column_name'] for p in parts if p.get('column_name')]
            if len(columns) != len(parts):
                warnings.append('Expression key parts omitted from index %s on %s' % (index_name, label))
            if not columns:
                continue
            unique = _int(parts[0].get('non_unique'), 1) == 0
            indexes.append({'name': index_name, 'columns': columns, 'unique': unique})
            if unique and len(columns) == 1 and len(parts) == 1:
                unique_single.add(columns[0])
        # Foreign keys.
        by_name = {}
        for usage in children.get('KEY_COLUMN_USAGE', []):
            if usage.get('referenced_table_name') is not None:
                by_name.setdefault(usage['constraint_name'], []).append(usage)
        rules = {(r.get('constraint_schema', schema), r.get('constraint_name')): r
                 for r in children.get('REFERENTIAL_CONSTRAINTS', []) if r.get('table_name') in (None, name)}
        foreign_keys, reference = [], {}
        for fk_name in sorted(by_name):
            usages = sorted(by_name[fk_name], key=lambda u: _int(u.get('ordinal_position')))
            target_schema = usages[0].get('referenced_table_schema') or schema
            target = usages[0]['referenced_table_name']
            if (target_schema, target) not in known:
                warnings.append('Foreign key %s on %s references %s.%s outside the capture'
                                % (fk_name, label, target_schema, target))
                continue
            ref_table = target if target_schema == schema else target_schema + '.' + target
            rule = next((r for (s, n), r in rules.items() if n == fk_name), None)
            if rule is None:
                actions_missing = True
            columns = [u['column_name'] for u in usages]
            ref_columns = [u['referenced_column_name'] for u in usages]
            foreign_keys.append({
                'name': fk_name, 'columns': columns, 'ref_table': ref_table,
                'ref_columns': ref_columns,
                'on_delete': str((rule or {}).get('delete_rule') or 'NO ACTION').upper(),
                'on_update': str((rule or {}).get('update_rule') or 'NO ACTION').upper()})
            if len(columns) == 1:
                reference.setdefault(columns[0], ref_table + '.' + ref_columns[0])
        fields = []
        for column in sorted(children.get('COLUMNS', []), key=lambda c: _int(c.get('ordinal_position'))):
            cname = column['column_name']
            fields.append({
                'name': cname, 'datatype': str(column.get('column_type') or ''),
                'nullable': column.get('is_nullable') != 'NO',
                'pk': cname in pk, 'unique': cname in unique_single,
                'default': _default(engine, column), 'references': reference.get(cname, '')})
        if not fields:
            warnings.append('No column metadata captured for ' + label)
        tables.append({
            'name': name, 'schema': schema, 'kind': RELATION_KINDS[row['resource_kind']],
            'resource_id': row['resource_id'], 'fields': fields,
            'foreign_keys': foreign_keys, 'indexes': indexes})
    if actions_missing:
        warnings.append('Referential actions were not captured for some foreign keys; NO ACTION assumed')
    return tables, warnings
