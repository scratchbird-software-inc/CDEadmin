"""Applying a conversion through the real job service (docs/ANALYTICS_MODULE.md P7): query datasources are stored, round-trip, and a dry run changes nothing."""
import sys
import uuid
from pathlib import Path

import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))

import analytics_conversion_corpus as corp  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from pgadmin.model import Role, User, db  # noqa: E402
from pgadmin.cdeadmin.config_store.baseline import create_baseline  # noqa: E402
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url  # noqa: E402
from pgadmin.cdeadmin.config_store.seed import seed_baseline  # noqa: E402
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError  # noqa: E402
from pgadmin.cdeadmin.bi_jobs.service import BIJobService  # noqa: E402

CONN = {'connection_ref': '7:main', 'server_id': 7, 'database_target_id': 'tgt1', 'label': 'sqlite', 'engine': 'SQLite', 'account_name': 'x', 'database_name': 'main'}


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bilegacyapply')


@pytest.fixture()
def env(folder):
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    s = Session(eng)
    seed_baseline(s, schema_version=69, email='a@b.co', password_hash='x')
    s.commit()
    s.add(Role(name='team', description=''))
    u = User(email='owner@x.co', username='owner', password='x', active=True, auth_source='src-owner')
    s.add(u)
    s.commit()
    service = BIJobService(s)
    job = service.create(u.id, name='Converted')['job_id']
    service.set_connections(u.id, job, [CONN])
    yield service, u.id, job
    s.close()
    eng.dispose()
    import gc
    gc.collect()


def designs():
    seeded = corp.seeded_questions()
    items = [{'design_id': f'd-{q["key"]}', 'kind': 'question', 'name': q['title'], 'model': q['question']} for q in seeded[:3] + seeded[5:]]
    items += [{'design_id': f'r{i}', 'kind': 'question', 'name': label, 'model': q} for i, (label, q, _o) in enumerate(corp.corpus())]
    return items


def test_a_dry_run_returns_the_plan_and_report_and_changes_nothing(env):
    service, user, job = env
    before = service.get(user, job)
    out = service.convert_legacy(user, job, designs(), '7:main', apply=False)
    assert out['applied'] is False and out['job'] is None and out['counts']['displays'] == 11 and out['counts']['datasources'] == 10
    after = service.get(user, job)
    assert after['version'] == before['version'] and after['datasources'] == [] and after['displays'] == []


def test_applying_stores_query_datasources_that_round_trip_and_displays_over_them(env):
    service, user, job = env
    out = service.convert_legacy(user, job, designs(), '7:main', apply=True)
    stored = out['job']
    queries = [d for d in stored['datasources'] if d['object']['kind'] == 'query']
    assert len(queries) == 8 and len(stored['displays']) == 11 and len(stored['datasources']) == 10
    assert {d['datasources'][0] for d in stored['displays']} <= {d['name'] for d in stored['datasources']}                       # every display has its datasource
    for ds in stored['datasources']:
        again = service.set_datasource(user, job, ds)                                  # what was stored is valid input: saving it again is accepted and unchanged
        assert next(x for x in again['datasources'] if x['name'] == ds['name'])['object'] == ds['object']
    assert any(d['object'].get('model', {}).get('model') == 'sqlmodel@2' for d in queries)
    assert any('sql' in d['object'] for d in queries)


def test_converting_twice_adds_names_that_do_not_clash(env):
    service, user, job = env
    first = service.convert_legacy(user, job, designs()[:2], '7:main', apply=True)['job']
    second = service.convert_legacy(user, job, designs()[:2], '7:main', apply=True)['job']
    names = [d['name'] for d in second['datasources']] + [d['name'] for d in second['displays']]
    assert len(second['displays']) == 2 * len(first['displays']) and len(names) == len(set(n.lower() for n in names[:len(second['datasources'])])) + len(second['displays'])


def test_a_connection_that_is_not_the_jobs_is_refused(env):
    service, user, job = env
    with pytest.raises(BIJobError, match='one of the job'):
        service.convert_legacy(user, job, designs()[:1], '99:other', apply=True)
