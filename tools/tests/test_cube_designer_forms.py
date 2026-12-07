"""What the cube designer's new forms store (docs/CUBES.md CB-MOD-08, 09, 11; DP-D13): KPIs and many-to-many bridges survive the DDN round trip, the bridge is validated, a query by a
many-to-many dimension says what it cannot promise, and an accept is blocked until the database changes were reviewed."""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import test_cube_ddn as base  # noqa: E402
from pgadmin.cdeadmin.design_store.cube_ddn import ddn_to_semantic_model, semantic_model_to_ddn  # noqa: E402
from pgadmin.cdeadmin.semantic_models import SemanticModelError, public_model, validate_model  # noqa: E402
from pgadmin.cdeadmin.semantic_models.compiler import compile_sql  # noqa: E402


def cube():
    return copy.deepcopy(base._sample_phase1_cube())


def with_kpi(raw):
    first = raw['measures'][0]['id']
    raw['kpis'] = [{'id': 'rev_kpi', 'name': 'Revenue health', 'value_measure': first, 'target': {'kind': 'constant', 'value': 1000.0}, 'direction': 'higher_is_better',
                    'status': {'good': 1.0, 'warning': 0.9}, 'trend': {'tolerance': 0.02}, 'unit': 'EUR'}]
    return raw


def test_a_kpi_survives_the_ddn_round_trip_and_the_ddn_verifier_accepts_it():
    model = public_model(validate_model(with_kpi(cube())))
    text, _ids = semantic_model_to_ddn(model)
    assert 'Revenue health' in text and 'kpi_json' in text
    back = ddn_to_semantic_model(text)['model']
    assert back['kpis'] == model['kpis']
    verified = base._verify_ddn_documents({'kpi': text})
    assert verified['kpi']['outcome'] == 'valid', verified['kpi']['diagnostics']
    plain_text, _ = semantic_model_to_ddn(public_model(validate_model(cube())))
    assert 'kpis' not in ddn_to_semantic_model(plain_text)['model']                     # a cube without KPIs gains none


def with_bridge(raw, **bridge):
    group = raw['measure_groups'][0]
    usage = group['dimension_usage'][0]
    usage['relationship_kind'] = 'many_to_many'
    source = raw['sources'][0]['id']
    usage['bridge'] = dict({'source_id': source, 'fact_key': {'source_id': source, 'field': 'order_id'}, 'dimension_key': {'source_id': source, 'field': 'region_id'},
                            'allocation': 'flag_double_count'}, **bridge)
    return raw, usage['dimension_id']


def test_a_bridge_is_validated_and_survives_the_round_trip():
    raw, _dim = with_bridge(cube())
    model = public_model(validate_model(raw))
    assert model['measure_groups'][0]['dimension_usage'][0]['bridge']['allocation'] == 'flag_double_count'
    text, _ = semantic_model_to_ddn(model)
    assert ddn_to_semantic_model(text)['model']['measure_groups'][0]['dimension_usage'][0]['bridge'] == model['measure_groups'][0]['dimension_usage'][0]['bridge']
    for patch, message in (({'allocation': 'sideways'}, 'allocation'), ({'allocation': 'weighted_by_measure'}, 'weight'), ({'source_id': 'ghost'}, 'unknown source'),
                           ({'extra': 1}, 'unknown fields'), ({'fact_key': {'source_id': 'ghost', 'field': 'x'}}, '')):
        bad, _ = with_bridge(cube(), **patch)
        with pytest.raises(SemanticModelError, match=message):
            validate_model(bad)
    plain = cube()
    plain['measure_groups'][0]['dimension_usage'][0]['bridge'] = {'source_id': plain['sources'][0]['id']}
    with pytest.raises(SemanticModelError, match='only for a many-to-many'):
        validate_model(plain)


def test_a_query_by_a_many_to_many_dimension_is_compiled_with_a_double_count_warning_and_other_allocations_are_refused():
    import test_cdeadmin_semantic_models as sem
    from pgadmin.cdeadmin.semantic_models import validate_query

    def run(raw):
        model = validate_model(raw)
        query = validate_query(model, {'axes': {'rows': [dim], 'columns': [], 'pages': []}, 'measures': [model['measures'][0]['id']], 'filters': [], 'totals': False, 'limit': 50})
        return compile_sql(model, query, sem.exact_dialect())
    raw, dim = with_bridge(cube())
    assert any('can count a measure more than once' in w for w in run(raw)['warnings'])
    split, _ = with_bridge(cube(), allocation='split_equally')
    with pytest.raises(SemanticModelError, match='not available in compiled queries yet'):
        run(split)
    ordinary = cube()
    ordinary['measure_groups'][0]['dimension_usage'][0]['relationship_kind'] = 'regular'
    assert not any('many-to-many' in w for w in run(ordinary)['warnings'])


def test_the_accept_routes_preview_the_database_changes_block_an_unreviewed_accept_and_ask_for_the_permission(tmp_path, monkeypatch):
    import types
    import test_cube_designer as designer
    from flask import Flask
    from pgadmin.cdeadmin.design_store import init_routes_app
    from pgadmin.cdeadmin.design_store.routes import SEMANTIC_SERVICE_EXTENSION_KEY
    from pgadmin.cdeadmin.semantic_models import SemanticModelService
    app = Flask(__name__)
    app.secret_key = 'k'
    app.config.update(TESTING=True, LOGIN_DISABLED=True, CDEADMIN_DESIGN_STORE_PATH=str(tmp_path / 'designs.fdb'))
    app.extensions[SEMANTIC_SERVICE_EXTENSION_KEY] = SemanticModelService(repository=designer._MemorySemanticRepo())
    init_routes_app(app)
    client = app.test_client()
    made = client.post('/cdeadmin/api/projects/p1/designs', json={'mode': 'create_cube', 'key': 'sales', 'title': 'Sales', 'model': designer._sample_c3_cube(), 'endpoint_id': 'ep'})
    design_id = made.get_json()['data']['id']
    import config
    monkeypatch.setattr(config, 'SERVER_MODE', False, raising=False)          # desktop mode: the one user administers
    root = '/cdeadmin/api/projects/p1/designs/%s/versions/1/' % design_id
    preview = client.post(root + 'accept-preview', json={'target_engine': 'duckdb'}).get_json()['data']
    assert preview['review_required'] is True and preview['plan']['has_database_changes'] and preview['may_accept'] is True and preview['applied_immediately'] is False
    blocked = client.post(root + 'accept', json={'target_engine': 'duckdb', 'endpoint_id': 'ep'})
    assert blocked.status_code == 409 and 'Review the plan' in blocked.get_json()['errormsg']
    monkeypatch.setattr(config, 'SERVER_MODE', True, raising=False)           # server mode: not an administrator and not granted
    refused = client.post(root + 'accept', json={'target_engine': 'duckdb', 'endpoint_id': 'ep', 'materialization_reviewed': True})
    assert refused.status_code == 403 and 'design.cube.accept' in refused.get_json()['errormsg']
    monkeypatch.setattr(config, 'SERVER_MODE', False, raising=False)
    accepted = client.post(root + 'accept', json={'target_engine': 'duckdb', 'endpoint_id': 'ep', 'materialization_reviewed': True})
    assert accepted.status_code == 200 and accepted.get_json()['data']['materialization_review_plan']['has_database_changes'] is True
