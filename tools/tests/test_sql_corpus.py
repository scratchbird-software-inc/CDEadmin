"""SQ-23: the acceptance corpus on the six engines of SQ-11.

Three checks per engine, none skipped silently:

* golden SQL: the statement written for every corpus query from the engine's
  own descriptor, compared with ``sql_corpus_golden/<engine>.json``
  (``UPDATE_GOLDEN=1`` rewrites them after a reviewed change), or the refusal
  the engine's declared gaps cause;
* live rows: each written statement runs on the live engine and returns the
  rows of hand-written reference SQL run on DuckDB;
* capabilities: every option runs where the descriptor says it is available
  and is refused by the engine where it says it is not.

A engine that is not running is reported as skipped with the reason; the
demo engines are ``tools/development/demo.sh engines start``.
"""
import datetime
import decimal
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / 'web', ROOT / 'tools', ROOT / 'tools/tests'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from sql_corpus import CORPUS  # noqa: E402
from sql_engine_lab import ENGINES, Lab, NotReachable  # noqa: E402
from sql_probes import run_probes  # noqa: E402
from pgadmin.cdeadmin.sdk.sql_builder import (  # noqa: E402
    SqlBuilderError, build_with_params, resolve_options)

DESCRIPTORS = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors'
GOLDEN = Path(__file__).with_name('sql_corpus_golden')


def declared(engine):
    return json.loads((DESCRIPTORS / engine / 'capabilities.json')
                      .read_text())['sql_builder']


def written(engine, lab, entry):
    """(sql, params) for a corpus entry, or the refusal text."""
    options = resolve_options(declared(engine), lab.version_for_gates())
    try:
        return build_with_params(entry['model'], lab.names, options,
                                 lab.dialect, entry.get('params'))
    except SqlBuilderError as exc:
        return str(exc), None


def normal(value):
    if isinstance(value, decimal.Decimal):
        value = float(value)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, datetime.datetime):
        return value.date().isoformat() if value.time() == \
            datetime.time() else value.isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode()
    return value


def normal_rows(rows, unordered=False):
    out = [tuple(normal(v) for v in row) for row in rows]
    return sorted(out, key=lambda r: [(v is None, str(v)) for v in r]) \
        if unordered else out


@pytest.fixture(scope='module', params=ENGINES)
def lab(request):
    instance = Lab(request.param)
    try:
        instance.open()
        instance.drop_fixture()
        instance.create_fixture()
    except NotReachable as exc:
        pytest.skip(str(exc))
    yield instance
    instance.drop_fixture()
    instance.close()


@pytest.fixture(scope='module')
def reference():
    instance = Lab('duckdb')
    instance.open()
    instance.create_fixture()
    yield instance
    instance.close()


def version_for_gates(self):
    return self.version.split()[0].split('-')[0]


Lab.version_for_gates = version_for_gates


def test_corpus_has_at_least_thirty_queries():
    assert len(CORPUS) >= 30


@pytest.mark.parametrize('engine', ENGINES)
def test_golden_sql_or_declared_refusal(engine):
    """No engine needed: the statement is a function of model, descriptor
    and dialect."""
    lab = Lab(engine)
    lab.version = {'sqlite': '3.53.0', 'duckdb': '1.5.2', 'mysql': '9.7.0',
                   'mariadb': '12.2.2', 'postgresql': '18.3',
                   'firebird': '5.0.4'}[engine]
    golden_path = GOLDEN / f'{engine}.json'
    current = {}
    for entry in CORPUS:
        sql, params = written(engine, lab, entry)
        current[entry['name']] = {'refused': params is None, 'sql': sql}
        options = resolve_options(declared(engine), lab.version)
        lacks = [n for n in entry['needs']
                 if not (options.get(n) or {}).get('available')]
        if lacks:
            assert params is None, (engine, entry['name'], lacks, 'ran')
        if params is None:
            assert lacks, (engine, entry['name'],
                           'refused without a declared gap', sql)
    if os.environ.get('UPDATE_GOLDEN'):
        GOLDEN.mkdir(exist_ok=True)
        golden_path.write_text(json.dumps(current, indent=1,
                                          ensure_ascii=False) + '\n')
    assert json.loads(golden_path.read_text()) == current


def test_live_rows_match_the_reference(lab, reference):
    ran = 0
    for entry in CORPUS:
        sql, params = written(lab.engine, lab, entry)
        if params is None:
            continue
        expected = normal_rows(reference.run(
            ' '.join(entry['reference'].split())),
            entry.get('unordered'))
        got = normal_rows(lab.run(sql, params), entry.get('unordered'))
        assert got == expected, (lab.engine, entry['name'], sql)
        ran += 1
    assert ran >= 18, f'{lab.engine} ran only {ran} corpus queries'


def test_every_option_runs_or_is_refused_as_declared(lab):
    results = run_probes(lab)
    options = declared(lab.engine)['options']
    for option, (ok, reason) in results.items():
        declared_available = options[option]['available']
        assert ok == declared_available, (lab.engine, option, reason)
