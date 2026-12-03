##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Firebird tables, views, columns and keys as the neutral catalog model.

Reads the same captured resources firebird_erd.build_diagram reads: columns,
indexes and constraints are separate child resources found by display_path
prefix.  Nothing here runs SQL.  See catalog_model.py for the contract.
"""
import re

from .firebird_catalog_export import native_metadata
from ..providers.firebird.column_type_metadata import type_editor_values
from ..providers.firebird.columns import data_type
from ..sdk.relational import RelationalClientError

DEFAULT_SCHEMA = 'main'
# Firebird records NO ACTION as RESTRICT; both mean "reject".
RULES = {'RESTRICT': 'NO ACTION', 'NO ACTION': 'NO ACTION', 'CASCADE': 'CASCADE',
         'SET NULL': 'SET NULL', 'SET DEFAULT': 'SET DEFAULT'}


def _is(value):
    return value is True or str(value) == '1'


def _path(item):
    return tuple(item.get('display_path') or [item['display_name']])


def _segments(native):
    segments = native.get('segments')
    if not isinstance(segments, list):
        return []
    try:
        return [part['field_name'] for part in sorted(segments, key=lambda part: int(part['position']))]
    except (KeyError, TypeError, ValueError):
        return []


def _default(facts):
    source = facts.get('default_source')
    if source is None or str(source).strip() == '':
        return ''
    return re.sub(r'^\s*DEFAULT\s+', '', str(source), count=1, flags=re.I).strip()


def build_tables(engine, items, provenance):
    warnings = []
    relations = [row for row in items if row['resource_kind'] in ('table', 'view')]
    columns_of, indexes_of, constraints_of = {}, {}, {}
    indexes_by_name, domains = {}, {}
    for item in items:
        kind, path = item['resource_kind'], _path(item)
        if kind == 'column':
            columns_of.setdefault(path[:-1], []).append(item)
        elif kind == 'index':
            indexes_of.setdefault(path[:-1], []).append(item)
            indexes_by_name.setdefault(item['display_name'], item)
        elif kind == 'constraint':
            constraints_of.setdefault(path[:-1], []).append(item)
        elif kind == 'domain':
            domains[item['display_name']] = native_metadata(item)

    def schema_of(row):
        path = _path(row)
        return path[-2] if len(path) > 1 else DEFAULT_SCHEMA

    def named(name):
        return sorted(({'schema': schema_of(row), 'row': row} for row in relations
                       if row['display_name'] == name), key=lambda entry: entry['schema'])

    def key_columns(table_path, facts):
        backing = facts.get('backing_index')
        if isinstance(backing, dict) and _segments(backing):
            return _segments(backing)
        for index in indexes_of.get(table_path, []):
            if index['display_name'] == facts.get('index_name'):
                return _segments(native_metadata(index))
        return []

    tables = []
    for row in sorted(relations, key=lambda r: (schema_of(r), r['display_name'], r['resource_id'])):
        name, path, schema = row['display_name'], _path(row), schema_of(row)
        is_table = row['resource_kind'] == 'table'
        constraints = sorted(constraints_of.get(path, []), key=lambda r: (r['display_name'], r['resource_id']))
        pk, unique, fks, backing_names = [], set(), [], set()
        for cons in constraints:
            facts = native_metadata(cons)
            kind = facts.get('constraint_type')
            if facts.get('index_name') and kind in ('PRIMARY KEY', 'UNIQUE', 'FOREIGN KEY'):
                backing_names.add(facts['index_name'])
            if kind == 'PRIMARY KEY':
                pk = key_columns(path, facts)
                if not pk:
                    warnings.append('Primary key columns unavailable: ' + name + '.' + cons['display_name'])
            elif kind == 'UNIQUE':
                cols = key_columns(path, facts)
                if len(cols) == 1:
                    unique.add(cols[0])
                elif not cols:
                    warnings.append('Unique key columns unavailable: ' + name + '.' + cons['display_name'])
        columns = sorted(columns_of.get(path, []), key=lambda item: (
            int(native_metadata(item).get('position') or 0), item['display_name']))
        if not columns:
            warnings.append('Column metadata unavailable: ' + name)
        fields = []
        for column in columns:
            facts = native_metadata(column)
            typed = type_editor_values(facts)
            try:
                label = data_type(typed) if typed else ''
            except RelationalClientError:
                label = ''
            dims = facts.get('array_dimensions') or domains.get(facts.get('domain'), {}).get('array_dimensions')
            array = (bool(dims) or str(facts.get('dimensions') or '0') != '0' or
                     (facts.get('alteration') or {}).get('array') is True)
            if dims:
                label = label + '[' + ','.join(
                    str(p['lower_bound']) + ':' + str(p['upper_bound']) for p in dims) + ']'
            elif array:
                label = label + ' [array bounds unavailable]'
                warnings.append('Array bounds unavailable: ' + name + '.' + column['display_name'])
            if not label:
                warnings.append('Native type unavailable: ' + name + '.' + column['display_name'])
            is_pk = is_table and column['display_name'] in pk
            fields.append({
                'name': column['display_name'], 'datatype': label,
                'nullable': not (_is(facts.get('not_null')) or _is(facts.get('domain_not_null')) or is_pk),
                'pk': is_pk,
                'unique': is_table and column['display_name'] in unique and not is_pk,
                'default': _default(facts), 'references': ''})
        if is_table:
            for cons in constraints:
                facts = native_metadata(cons)
                if facts.get('constraint_type') != 'FOREIGN KEY':
                    continue
                target_name = facts.get('referenced_relation')
                targets = named(target_name)
                if not targets:
                    warnings.append('Referenced relation outside the capture: ' + name + '.' +
                                    cons['display_name'] + ' -> ' + str(target_name))
                    continue
                same = [t for t in targets if t['schema'] == schema]
                target = (same or targets)[0]
                cols = key_columns(path, facts)
                index = indexes_by_name.get(facts.get('referenced_index'))
                ref_cols = _segments(native_metadata(index)) if index else []
                if not cols or len(cols) != len(ref_cols):
                    warnings.append('Foreign-key column tuple unavailable: ' + name + '.' + cons['display_name'])
                    continue
                actions = {}
                for out, src in (('on_delete', 'delete_rule'), ('on_update', 'update_rule')):
                    rule = RULES.get(str(facts.get(src) or '').strip().upper())
                    if rule is None:
                        warnings.append('Foreign-key ' + out.replace('_', ' ') + ' action not captured, '
                                        'NO ACTION assumed: ' + name + '.' + cons['display_name'])
                        rule = 'NO ACTION'
                    actions[out] = rule
                ref = target['row']['display_name']
                if target['schema'] != schema:
                    ref = target['schema'] + '.' + ref
                fks.append({'name': cons['display_name'], 'columns': cols, 'ref_table': ref,
                            'ref_columns': ref_cols, **actions})
        indexes = []
        if is_table:
            for index in sorted(indexes_of.get(path, []), key=lambda r: (r['display_name'], r['resource_id'])):
                if index['display_name'] in backing_names:
                    continue
                facts = native_metadata(index)
                cols = _segments(facts)
                if not cols:
                    warnings.append('Index columns unavailable (expression index?): ' +
                                    name + '.' + index['display_name'])
                    continue
                indexes.append({'name': index['display_name'], 'columns': cols,
                                'unique': _is(facts.get('unique'))})
        tables.append({'name': name, 'schema': schema, 'kind': 'table' if is_table else 'view',
                       'resource_id': row['resource_id'], 'fields': fields,
                       'foreign_keys': fks, 'indexes': indexes})
    return tables, warnings
