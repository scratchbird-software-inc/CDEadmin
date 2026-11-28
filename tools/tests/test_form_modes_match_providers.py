"""Fields a form offers in a mode must be ones the provider takes in that mode.

DuckDB replaces a macro whole: its alter takes the complete ``source`` plus two acknowledgements and refuses
``expression``, ``parameters`` and ``table_macro`` (unknown fields), yet the form asked for ``expression`` as a required
field when altering, so no macro could be altered from the form. MariaDB roles take no host.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin import ui_descriptors  # noqa: E402


def fields(engine, kind, mode):
    bundle = ui_descriptors.UIDescriptorService().engine(engine)
    info = bundle['kinds'][kind]
    form = bundle['forms'][info['family'] if info['family'] != 'engine_object' else 'engine_object:' + kind]
    return {field['field_id']: field for tab in form['tabs'] for field in tab['fields']
            if not field.get('modes') or mode in field['modes']}


def test_a_duckdb_macro_is_altered_by_its_complete_source_only():
    alter = fields('duckdb', 'macro', 'alter')
    assert {'source', 'complete_definition_confirmed', 'metadata_reset_acknowledged'} <= set(alter)
    assert not {'expression', 'parameters', 'table_macro'} & set(alter)
    create = fields('duckdb', 'macro', 'create')
    assert {'expression', 'parameters', 'table_macro'} <= set(create) and 'source' not in create


def test_a_mariadb_role_form_has_no_host():
    host = fields('mariadb', 'role', 'create')['host']
    assert host['visible_when'] == {'field': 'variant', 'equals': 'user'}


def test_sqlite_and_duckdb_column_creation_does_not_offer_unique():
    for engine in ('sqlite', 'duckdb'):
        assert 'unique' not in fields(engine, 'column', 'create')


def test_a_firebird_package_is_altered_by_header_and_sql_security_together():
    alter = fields('firebird', 'package', 'alter')
    # sent together only when one of them changes: ALTER PACKAGE replaces the header and drops the body, so a
    # comment-only edit must not resend either
    assert alter['header']['submit_unchanged_with_siblings'] is True and alter['sql_security']['submit_unchanged_with_siblings'] is True
    assert not alter['header'].get('submit_unchanged')
    assert alter['header']['record_key'] == 'header_source'
    # the body is a separate provider operation; the comment is part of an alter but never submitted unless edited
    assert 'package_body' not in alter and 'description' in alter
    assert not alter['description'].get('submit_unchanged')
    create = fields('firebird', 'package', 'create')
    assert create['package_body']['backend_field_id'] == 'body'
    # parameters belong to procedures and functions, never to a package
    assert create['parameters']['visible_when']['in'] == ['procedure', 'function']
