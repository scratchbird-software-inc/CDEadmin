"""System checks (PM-SYS-01): version currency of database assets against PostgreSQL's support policy or a date the person entered, never a guessed date."""

from __future__ import annotations

import sys
import types
from datetime import date

import pytest

from pgadmin.cdeadmin.providers.postgresql import support_policy
from pgadmin.cdeadmin.work_store.assets import AssetRegistry
from pgadmin.cdeadmin.work_store.store import WorkStore
from pgadmin.cdeadmin.work_store.system_checks import SystemChecks, assess

TODAY = date(2026, 12, 28)


def test_postgresql_follows_the_project_policy_and_says_where_the_date_came_from():
    # 14's final release is 2026-11-12 (past), 15's is 2027-11-11 (within a year), 16's is 2028-11-09
    old = assess({'engine': 'PostgreSQL', 'engine_version': '14.9'}, TODAY)
    assert (old['state'], old['source'], old['support_ends']) == ('unsupported', 'policy', '2026-11-12') and old['days'] < 0
    near = assess({'engine': 'postgres', 'engine_version': '15.4'}, TODAY, warn_days=365)
    assert near['state'] == 'ending_soon' and near['days'] == (support_policy.SUPPORTED_MAJORS[15][1] - TODAY).days
    assert assess({'engine': 'PostgreSQL', 'engine_version': '16.2'}, TODAY)['state'] == 'supported'
    assert assess({'engine': 'PostgreSQL', 'engine_version': '17'}, TODAY)['state'] == 'supported'        # a bare major
    a_policy_date_beats_an_entered_one = assess({'engine': 'PostgreSQL', 'engine_version': '14.9', 'support_ends': '2030-01-01'}, TODAY)
    assert a_policy_date_beats_an_entered_one['state'] == 'unsupported'


def test_other_engines_use_only_a_date_the_person_entered_and_otherwise_are_not_tracked():
    assert assess({'engine': 'MySQL', 'engine_version': '8.0.30'}, TODAY)['state'] == 'not_tracked'
    entered = assess({'engine': 'MySQL', 'engine_version': '8.0.30', 'support_ends': '2026-04-30'}, TODAY)
    assert (entered['state'], entered['source']) == ('unsupported', 'entered')
    assert assess({'engine': 'Firebird', 'support_ends': '2027-01-15'}, TODAY)['state'] == 'ending_soon'
    assert assess({'engine': 'Firebird', 'support_ends': '2030-01-01'}, TODAY)['state'] == 'supported'


def test_missing_or_unknown_is_unknown_and_never_fine():
    assert assess({}, TODAY)['state'] == 'unknown'
    assert assess({'engine': 'PostgreSQL'}, TODAY)['state'] == 'unknown'
    far = assess({'engine': 'PostgreSQL', 'engine_version': '99.1'}, TODAY)
    assert far['state'] == 'unknown' and 'support table' in far['note']
    assert assess({'engine': 'MySQL', 'support_ends': 'soon'}, TODAY)['state'] == 'not_tracked'


class Feed:
    def __init__(self):
        self.rows = {}

    def post(self, user_id, *, key, source, severity, message, subject, action):
        self.rows[key] = {'key': key, 'severity': severity, 'message': message, 'source': source}

    def items(self, user_id, limit):
        return [dict(v, cleared_at=None) for v in self.rows.values()]

    def clear(self, user_id, key, why):
        self.rows.pop(key, None)


@pytest.fixture
def registry(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return AssetRegistry(store)


def test_the_report_lists_every_database_worst_first_and_reminders_follow_it(registry):
    db = next(t for t in registry.list_types() if t['name'] == 'Database')
    registry.create_asset(7, db['id'], 'Billing', {'engine': 'PostgreSQL', 'engine_version': '14.9'})
    registry.create_asset(7, db['id'], 'Reports', {'engine': 'PostgreSQL', 'engine_version': '16.2'})
    registry.create_asset(7, db['id'], 'Legacy', {'engine': 'MySQL', 'engine_version': '5.7'})
    registry.create_asset(7, db['id'], 'Blank', {})
    checks = SystemChecks(registry, clock=lambda: TODAY)
    report = checks.version_currency()
    assert [(r['name'], r['state']) for r in report['items']] == [('Billing', 'unsupported'), ('Reports', 'supported'), ('Blank', 'unknown'), ('Legacy', 'not_tracked')]
    assert report['counts'] == {'unsupported': 1, 'ending_soon': 0, 'supported': 1, 'unknown': 1, 'not_tracked': 1}
    feed = Feed()
    assert checks.post_reminders(feed, 7) == {'posted': 1, 'cleared': 0}
    assert list(feed.rows.values())[0]['severity'] == 'critical' and 'Billing' in list(feed.rows.values())[0]['message']
    assert checks.post_reminders(feed, 7) == {'posted': 1, 'cleared': 0} and len(feed.rows) == 1          # again: still one item
    billing = next(a for a in registry.list_assets(db['id'])['assets'] if a['name'] == 'Billing')
    registry.update_asset(7, billing['id'], values={'engine_version': '17.1'})
    assert checks.post_reminders(feed, 7) == {'posted': 0, 'cleared': 1} and feed.rows == {}


def test_the_routes_and_the_scheduler_job(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    monkeypatch.setattr(flask_security, 'current_user', types.SimpleNamespace(id=7, username='d', has_permission=lambda n: True), raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda f: f
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    app = Flask('systems_checks')
    app._cdeadmin_incidents = Incidents(store)
    app._cdeadmin_asset_registry = AssetRegistry(store)
    routes.init_app(app)
    db = next(t for t in app._cdeadmin_asset_registry.list_types() if t['name'] == 'Database')
    app._cdeadmin_asset_registry.create_asset(7, db['id'], 'Billing', {'engine': 'PostgreSQL', 'engine_version': '13.2'})
    got = app.test_client().get('/cdeadmin/work/systems/version-currency').get_json()['data']
    assert [(r['name'], r['state']) for r in got['items']] == [('Billing', 'unsupported')] and got['warn_days'] == 180
    schedules = routes._schedules(app)
    assert 'version_reminders' in schedules.jobs
