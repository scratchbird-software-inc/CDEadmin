"""Firebird table and column comments: create, alter, and an unrelated alter leaves them alone."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.providers.firebird import columns, tables  # noqa: E402


def test_table_create_comments_table_and_columns_with_quotes_escaped():
    out = tables.comment_statements('T', "it's", [{'name': 'A', 'description': 'x'}, {'name': 'B'}])
    assert out == ['COMMENT ON TABLE "T" IS \'it\'\'s\'', 'COMMENT ON COLUMN "T"."A" IS \'x\'']


def test_no_comment_means_no_statement():
    assert tables.comment_statements('T', '', [{'name': 'A'}]) == []


def test_alter_comment_only_when_given_and_empty_clears():
    assert tables.alterations('T', {}) == []
    assert tables.alterations('T', {'description': ''}) == ['COMMENT ON TABLE "T" IS NULL']


def test_column_comment_action_and_add_with_comment():
    assert columns.compile_column('alter', {'action': 'COMMENT', 'description': 'hi'}, ['T', 'C']) == \
        'COMMENT ON COLUMN "T"."C" IS \'hi\''
    stmts = columns.compile_create_statements({'table': 'T', 'name': 'C', 'column_mode': 'STORED',
                                               'data_type': 'INTEGER', 'description': 'hi'})
    assert len(stmts) == 2 and stmts[1].startswith('COMMENT ON COLUMN')


def test_table_alter_field_has_no_default_so_unrelated_alters_do_not_clear_it():
    made = []
    def field(fid, label, kind, required=False, help='', default=None, **kw):
        item = {'field_id': fid}
        if default is not None:
            item['default'] = default
        made.append(item); return item
    tables.fields(field, False)
    assert 'default' not in [m for m in made if m['field_id'] == 'description'][0]


def test_generic_kinds_compile_comment_on_statements_and_clear_with_empty_text():
    from pgadmin.cdeadmin.providers.firebird import comments
    assert comments.statement('view', 'V', 'x') == 'COMMENT ON VIEW "V" IS \'x\''
    assert comments.statement('trigger', 'T', '') == 'COMMENT ON TRIGGER "T" IS NULL'
    for kind in ('procedure', 'function', 'index', 'exception'):
        assert comments.statement(kind, 'N', None).startswith('COMMENT ON ' + kind.upper())


def test_other_modules_append_the_comment_after_the_object_change():
    from pgadmin.cdeadmin.providers.firebird import character_metadata, external_functions, mappings, packages
    assert character_metadata.compile_operation('character-set', 'alter', {'default_collation': 'ASCII', 'description': 'd'},
                                                {'display_name': 'ASCII'})[1] == 'COMMENT ON CHARACTER SET "ASCII" IS \'d\''
    assert external_functions.compile_operation('alter', {'alter_target': 'BOTH', 'entrypoint': 'e', 'module_name': 'm',
                                                          'description': 'd'}, {'display_name': 'F'})[-1].startswith('COMMENT ON FUNCTION')
    draft = {'using_mode': 'PLUGIN', 'plugin': 'Srp', 'from_type': 'USER', 'from_name': 'u', 'to_type': 'USER'}
    assert mappings.compile_mapping('authentication-mapping', 'alter', {**draft, 'description': 'd'},
                                    {'display_name': 'M'})[-1].startswith('COMMENT ON MAPPING')
    assert len(mappings.compile_mapping('authentication-mapping', 'alter', draft, {'display_name': 'M'})) == 1
    assert packages.compile_operation('alter', {'header': 'BEGIN END', 'description': 'd'}, {'resource_kind': 'package', 'display_name': 'P'})[-1].startswith('COMMENT ON PACKAGE')
