##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Neutral table model (see catalog_model.py) from a PostgreSQL catalog capture.

Reads the same native metadata as postgresql_erd.py: ``pg_class`` resources
with ``children['pg_attribute']`` / ``children['pg_index']`` and ``pg_constraint``
resources with ``catalog_row`` facts.  Nothing is guessed; missing facts stay
empty.
"""

from .firebird_catalog_export import native_metadata

TABLE_KINDS = {'table', 'partitioned-table', 'foreign-table'}
VIEW_KINDS = {'view', 'materialized-view'}
ACTIONS = {'a': 'NO ACTION', 'r': 'RESTRICT', 'c': 'CASCADE',
           'n': 'SET NULL', 'd': 'SET DEFAULT'}


def _schema(row):
    native = native_metadata(row, 'postgresql')
    if isinstance(native.get('schema'), str) and native['schema']:
        return native['schema']
    path = row.get('display_path') or []
    return path[-2] if len(path) >= 2 else 'public'


def _name(row):
    path = row.get('display_path') or []
    return path[-1] if path else row.get('display_name', '')


def _ints(values):
    return [int(v) for v in values or []]


def build_tables(engine, items, provenance):
    relations = sorted(
        (r for r in items if r.get('resource_kind') in TABLE_KINDS | VIEW_KINDS),
        key=lambda r: (_schema(r), _name(r), r['resource_id']))
    warnings = []
    by_oid, columns = {}, {}
    for row in relations:
        native = native_metadata(row, 'postgresql')
        by_oid[int(native['oid'])] = row
        attrs = sorted((a for a in native.get('children', {}).get('pg_attribute', [])
                        if int(a['attnum']) > 0),
                       key=lambda a: int(a['attnum']))
        columns[int(native['oid'])] = attrs
        if not attrs:
            warnings.append('Column metadata unavailable: ' + _schema(row) + '.' + _name(row))

    def colname(oid, number):
        for attr in columns.get(oid, []):
            if int(attr['attnum']) == number:
                return attr['attname']
        return None

    constraints = {oid: [] for oid in by_oid}
    other_indexes = {oid: [] for oid in by_oid}
    for row in items:
        native = native_metadata(row, 'postgresql')
        facts = native.get('catalog_row', {})
        if native.get('catalog') == 'pg_constraint' and facts.get('conrelid') is not None:
            if int(facts['conrelid']) in constraints:
                constraints[int(facts['conrelid'])].append((row, facts))
        elif row.get('resource_kind') == 'index':
            for info in native.get('children', {}).get('pg_index', []):
                if info.get('indrelid') is not None and int(info['indrelid']) in other_indexes:
                    other_indexes[int(info['indrelid'])].append((row, native, info))

    def target_name(target, source):
        name = _name(target)
        return name if _schema(target) == _schema(source) else _schema(target) + '.' + name

    tables = []
    for row in relations:
        native = native_metadata(row, 'postgresql')
        oid = int(native['oid'])
        pk, unique = set(), set()
        fks, indexes = [], []
        for crow, facts in sorted(constraints[oid], key=lambda c: (str(c[1].get('conname')), c[0]['resource_id'])):
            contype = facts.get('contype')
            keys = _ints(facts.get('conkey'))
            if contype == 'p':
                pk.update(keys)
            elif contype == 'u' and len(keys) == 1:
                unique.update(keys)
            elif contype == 'f':
                target = by_oid.get(int(facts['confrelid']))
                if target is None:
                    warnings.append('Foreign key target outside the capture: ' + _schema(row) + '.'
                                    + _name(row) + ' ' + str(facts.get('conname') or crow['display_name'])
                                    + ' -> OID ' + str(facts['confrelid']))
                    continue
                src = [colname(oid, n) for n in keys]
                dst = [colname(int(facts['confrelid']), n) for n in _ints(facts.get('confkey'))]
                if not src or len(src) != len(dst) or None in src + dst:
                    warnings.append('Foreign-key column tuple unavailable: '
                                    + str(facts.get('conname') or crow['display_name']))
                    continue
                fks.append({'name': facts.get('conname') or crow['display_name'], 'columns': src,
                            'ref_table': target_name(target, row), 'ref_columns': dst,
                            'on_delete': ACTIONS.get(str(facts.get('confdeltype')).strip(), 'NO ACTION'),
                            'on_update': ACTIONS.get(str(facts.get('confupdtype')).strip(), 'NO ACTION')})
        for irow, inative, info in sorted(other_indexes[oid], key=lambda i: (_name(i[0]), i[0]['resource_id'])):
            keys = _ints(info.get('indkey'))
            if info.get('indisprimary'):
                pk.update(k for k in keys if k > 0)
                continue
            names = [colname(oid, k) if k > 0 else None for k in keys]
            if not keys or None in names:
                warnings.append('Expression index not modelled: ' + _schema(row) + '.' + _name(row)
                                + ' ' + _name(irow))
                continue
            isunique = bool(info.get('indisunique'))
            if isunique and len(names) == 1 and info.get('indpred') is None:
                unique.add(keys[0])
            indexes.append({'name': _name(irow), 'columns': names, 'unique': isunique})
        single_fk = {}
        for fk in fks:
            if len(fk['columns']) == 1:
                single_fk[fk['columns'][0]] = fk['ref_table'] + '.' + fk['ref_columns'][0]
        fields = []
        for attr in columns[oid]:
            number = int(attr['attnum'])
            known = isinstance(attr.get('attnotnull'), bool)
            default = attr.get('default_expression')
            fields.append({
                'name': attr['attname'], 'datatype': attr.get('formatted_type') or '',
                'nullable': (not attr['attnotnull']) if known else True,
                'pk': number in pk, 'unique': number in unique and number not in pk,
                'default': default if isinstance(default, str) else '',
                'references': single_fk.get(attr['attname'], '')})
        tables.append({
            'name': _name(row), 'schema': _schema(row),
            'kind': 'view' if row['resource_kind'] in VIEW_KINDS else 'table',
            'resource_id': row['resource_id'], 'fields': fields,
            'foreign_keys': sorted(fks, key=lambda f: f['name']), 'indexes': indexes})
    return tables, warnings
