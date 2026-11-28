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
