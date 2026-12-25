"""NULL ordering follows the engine: an index column left at "Engine default" emits no NULLS clause.

PostgreSQL sorts NULLs last for ASC and first for DESC, so the form must not write NULLS LAST on a
DESC column unless the user chose it (owner direction 2026-12-24: follow each engine's standard).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.providers.postgresql import indexes  # noqa: E402

FORM = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors/postgresql/forms/index.form.json'


def _field():
    def walk(x):
        if isinstance(x, dict):
            if x.get('field_id') == 'nulls' and x.get('control') == 'select':
                return x
            for v in x.values():
                found = walk(v)
                if found:
                    return found
        elif isinstance(x, list):
            for v in x:
                found = walk(v)
                if found:
                    return found
    return walk(json.loads(FORM.read_text()))


def test_the_form_defaults_to_the_engine_default():
    field = _field()
    assert field['default'] == ''
    assert [o['label'] for o in field['options']] == ['Engine default', 'FIRST', 'LAST']


def test_engine_default_writes_no_nulls_clause():
    assert indexes._column({'colname': 'a', 'sort_order': True, 'nulls': ''}) == '"a" DESC'
    assert indexes._column({'colname': 'a', 'sort_order': False, 'nulls': ''}) == '"a" ASC'


def test_an_explicit_choice_is_written():
    assert indexes._column({'colname': 'a', 'sort_order': True, 'nulls': False}) == '"a" DESC NULLS LAST'
    assert indexes._column({'colname': 'a', 'sort_order': False, 'nulls': True}) == '"a" ASC NULLS FIRST'
