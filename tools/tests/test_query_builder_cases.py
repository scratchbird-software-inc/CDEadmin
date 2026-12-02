"""The query builder's draft cases (web/regression/javascript/cdeadmin/fixtures/queryExprCases.json), written by the
generator and run on the live engines: what the forms produce is what the generator accepts (SQ-15).

The same file is read by ``queryExpr.spec.js``, which checks that the form code writes exactly these models. An engine
that lacks an option the case needs must refuse it; an engine that has them all must run it. A case is a column
expression over ``sbc_sales`` or a condition in ``WHERE``/``QUALIFY``.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / 'web', ROOT / 'tools', ROOT / 'tools/tests'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from sql_engine_lab import ENGINES, Lab, NotReachable  # noqa: E402
from pgadmin.cdeadmin.sdk.sql_builder import (  # noqa: E402
    SqlBuilderError, build_with_params, resolve_options)
from test_sql_corpus import declared  # noqa: E402

CASES = json.loads((ROOT / 'web/regression/javascript/cdeadmin/fixtures/'
                    'queryExprCases.json').read_text())


def statement(kind, model):
    select = {'from': {'source': {'relation': ['sbc_sales']}}}
    if kind == 'expression':
        aggregate = 'aggregate' in model
        select['columns'] = [{'expr': model, 'alias': 'x'}]
        return {'query': {'selects': [select]}} if aggregate else \
            {'query': {'selects': [select], 'order_by': [
                {'expr': {'column': ['id']}}]}}
    if kind == 'condition':
        windowed = 'window' in json.dumps(model)
        select['columns'] = [{'expr': {'column': ['id']}}]
        select['qualify' if windowed else 'where'] = model
        return {'query': {'selects': [select], 'order_by': [
            {'expr': {'column': ['id']}}]}}


@pytest.fixture(scope='module', params=ENGINES)
def lab(request):
    try:
        with Lab(request.param) as live:
            yield live
    except NotReachable as exc:
        pytest.skip(str(exc))


def run_case(lab, kind, case):
    options = resolve_options(declared(lab.engine), lab.version_for_gates())
    missing = [need for need in case['needs'] if not options.get(need, {}).get('available')]
    model = statement(kind, case['model'])
    if missing:
        with pytest.raises(SqlBuilderError):
            build_with_params(model, lab.names, options, lab.dialect, {})
        return None
    sql, params = build_with_params(model, lab.names, options, lab.dialect, {})
    return lab.run(sql, params)


@pytest.mark.parametrize('case', CASES['expressions'], ids=lambda c: c['name'])
def test_expression_cases_run_or_are_refused(lab, case):
    run_case(lab, 'expression', case)


@pytest.mark.parametrize('case', CASES['conditions'], ids=lambda c: c['name'])
def test_condition_cases_run_or_are_refused(lab, case):
    run_case(lab, 'condition', case)


def test_the_corpus_fixture_the_form_tests_read_is_current():
    """``queryCorpus.json`` is written from the SQ-23 corpus; regenerate it when the corpus changes:
    ``python tools/tests/test_query_builder_cases.py --write``."""
    from sql_corpus import CORPUS
    path = ROOT / 'web/regression/javascript/cdeadmin/fixtures/queryCorpus.json'
    expected = [{'name': c['name'], 'model': c['model']} for c in CORPUS]
    assert json.loads(path.read_text()) == expected


if __name__ == '__main__' and '--write' in sys.argv:
    from sql_corpus import CORPUS
    (ROOT / 'web/regression/javascript/cdeadmin/fixtures/queryCorpus.json').write_text(
        json.dumps([{'name': c['name'], 'model': c['model']} for c in CORPUS], indent=1) + '\n')


def test_explain_runs_on_every_engine_that_declares_it_and_only_there(lab):
    """SQ-19: the plan statement is the dialect's own prefix over the generated SQL; Firebird declares none."""
    from sql_corpus import CORPUS
    entry = next(c for c in CORPUS if c['name'] == 'running_total')
    options = resolve_options(declared(lab.engine), lab.version_for_gates())
    sql, params = build_with_params(entry['model'], lab.names, options, lab.dialect, {})
    prefix = lab.dialect.get('explain')
    if lab.engine == 'firebird':
        assert prefix is None
        return
    assert prefix
    rows = lab.run(f'{prefix} {sql}', params)
    assert rows, f'{lab.engine} returned no plan'
