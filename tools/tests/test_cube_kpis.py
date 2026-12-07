"""Cube KPIs (docs/CUBES.md CB-MOD-09): declared in the model, evaluated over numbers a cube query returns; null and zero rules never fake a status."""
import copy
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
for entry in (str(WEB), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.semantic_models import SemanticModelError, validate_model  # noqa: E402
from pgadmin.cdeadmin.semantic_models.kpis import KpiError, evaluate_kpi, evaluate_kpis, kpi_measures, validate_kpis  # noqa: E402
from test_cdeadmin_semantic_models import model  # noqa: E402

MEASURES = {'revenue', 'budget', 'cost'}


def kpi(**over):
    base = {'id': 'rev_vs_budget', 'name': 'Revenue against budget', 'value_measure': 'revenue', 'target': {'kind': 'measure', 'measure': 'budget'},
            'direction': 'higher_is_better', 'status': {'good': 1.0, 'warning': 0.9}, 'trend': {'tolerance': 0.02}, 'unit': '%'}
    base.update(over)
    return base


def test_a_good_declaration_is_normalized_and_names_the_measures_a_query_must_return():
    [k] = validate_kpis([kpi()], MEASURES)
    assert k['target'] == {'kind': 'measure', 'measure': 'budget'} and k['status'] == {'good': 1.0, 'warning': 0.9} and kpi_measures(k) == ['revenue', 'budget']
    [bare] = validate_kpis([kpi(target=None, status={'good': 100, 'warning': 50}, trend=None)], MEASURES)
    assert bare['target'] == {'kind': 'none'} and kpi_measures(bare) == ['revenue'] and validate_kpis(None, MEASURES) == []


@pytest.mark.parametrize('patch,text', [
    ({'id': '1bad'}, 'identifier'), ({'name': ''}, 'one line'), ({'value_measure': 'nope'}, 'value_measure'),
    ({'target': {'kind': 'measure', 'measure': 'nope'}}, 'target.measure'), ({'target': {'kind': 'measure', 'measure': 'revenue'}}, 'differ'),
    ({'target': {'kind': 'constant', 'value': 0}}, 'not be zero'), ({'target': {'kind': 'constant', 'value': True}}, 'finite number'),
    ({'target': {'kind': 'other'}}, 'target.kind'), ({'direction': 'sideways'}, 'direction'), ({'status': {'good': 1.0, 'warning': 1.5}}, 'bad side'),
    ({'status': {'good': 1.0}}, 'finite number'), ({'status': {'good': 1, 'warning': 0.5, 'extra': 1}}, 'thresholds'),
    ({'trend': {'tolerance': 2}}, 'fraction'), ({'trend': {'x': 1}}, 'tolerance'), ({'unit': 'x' * 40}, 'unit'),
])
def test_a_bad_declaration_is_refused_naming_what_is_wrong(patch, text):
    with pytest.raises(KpiError, match=text):
        validate_kpis([kpi(**patch)], MEASURES)


def test_a_duplicate_id_and_too_many_kpis_are_refused():
    with pytest.raises(KpiError, match='used twice'):
        validate_kpis([kpi(), kpi()], MEASURES)
    with pytest.raises(KpiError, match='at most'):
        validate_kpis([kpi(id='k%d' % i) for i in range(129)], MEASURES)
    with pytest.raises(KpiError, match='list'):
        validate_kpis('x', MEASURES)


def test_status_follows_attainment_and_the_direction_of_the_kpi():
    [k] = validate_kpis([kpi()], MEASURES)
    assert evaluate_kpi(k, {'revenue': 110, 'budget': 100})['status'] == 'good'
    assert evaluate_kpi(k, {'revenue': 95, 'budget': 100})['status'] == 'warning'
    assert evaluate_kpi(k, {'revenue': 80, 'budget': 100})['status'] == 'bad'
    assert evaluate_kpi(k, {'revenue': 90, 'budget': 100})['attainment'] == 0.9 and evaluate_kpi(k, {'revenue': 90, 'budget': 100})['status'] == 'warning'
    [cost] = validate_kpis([kpi(id='cost_kpi', value_measure='cost', target={'kind': 'constant', 'value': 200}, direction='lower_is_better', status={'good': 1.0, 'warning': 1.1})], MEASURES)
    assert [evaluate_kpi(cost, {'cost': c})['status'] for c in (150, 210, 250)] == ['good', 'warning', 'bad']
    [plain] = validate_kpis([kpi(target=None, status={'good': 10, 'warning': 5})], MEASURES)
    assert evaluate_kpi(plain, {'revenue': 7})['status'] == 'warning'


def test_missing_zero_and_non_numeric_values_give_unknown_with_a_reason_never_a_status():
    [k] = validate_kpis([kpi()], MEASURES)
    for values, reason in (({}, 'value is missing'), ({'revenue': None, 'budget': 1}, 'value is missing'), ({'revenue': 'abc', 'budget': 1}, 'value is missing'),
                           ({'revenue': 1}, 'target is missing'), ({'revenue': 1, 'budget': 0}, 'target is zero'), ({'revenue': float('inf'), 'budget': 1}, 'value is missing'),
                           ({'revenue': True, 'budget': 1}, 'value is missing')):
        out = evaluate_kpi(k, values)
        assert out['status'] == 'unknown' and reason in out['reason'] and out['attainment'] is None, values
    assert evaluate_kpi(k, {'revenue': '110', 'budget': '100'})['status'] == 'good'                 # numbers that arrive as text from a driver are numbers


def test_the_trend_compares_with_the_previous_period_within_a_tolerance():
    [k] = validate_kpis([kpi()], MEASURES)
    now = {'revenue': 110, 'budget': 100}
    assert evaluate_kpi(k, now, {'revenue': 100})['trend'] == 'up' and evaluate_kpi(k, now, {'revenue': 120})['trend'] == 'down'
    assert evaluate_kpi(k, now, {'revenue': 109})['trend'] == 'flat' and evaluate_kpi(k, now)['trend'] == 'unknown' and evaluate_kpi(k, now, {})['trend'] == 'unknown'
    assert evaluate_kpi(k, {'revenue': 5, 'budget': 1}, {'revenue': 0})['trend'] == 'up'
    [no_trend] = validate_kpis([kpi(trend=None)], MEASURES)
    assert evaluate_kpi(no_trend, now, {'revenue': 100})['trend'] == 'unknown'
    assert [r['id'] for r in evaluate_kpis([k], now)] == ['rev_vs_budget']


def test_a_model_carries_its_kpis_through_validation_and_refuses_one_naming_an_unknown_measure():
    raw = model()
    raw['kpis'] = [kpi(target={'kind': 'constant', 'value': 100000})]
    checked = validate_model(copy.deepcopy(raw))
    assert checked['kpis'][0]['id'] == 'rev_vs_budget' and checked['kpis'][0]['target'] == {'kind': 'constant', 'value': 100000.0}
    raw['kpis'] = [kpi(value_measure='ghost')]
    with pytest.raises(SemanticModelError, match='value_measure'):
        validate_model(copy.deepcopy(raw))
    assert 'kpis' not in validate_model(model())
