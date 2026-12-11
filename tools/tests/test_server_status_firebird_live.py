"""Firebird server status (DM-ADM-03): one read-only resource, values from the live engine, none invented."""
import json
from pathlib import Path

from test_ui_descriptor_operations_firebird import env, driver  # noqa: F401  (fixture; skips without a live server)

FORM = Path(__file__).resolve().parents[2] / 'web/pgadmin/cdeadmin/ui_descriptors/firebird/forms/server-status.form.json'


def status(env, route):
    rows = [row for row in env.resources(route) if row['resource_kind'] == 'server-status']
    assert len(rows) == 1
    return rows[0]


def test_status_reports_what_the_engine_reports(env):
    row = status(env, env.route(env.database('status')))
    native = row['native']
    assert native['engine_version'] and native['observed_at']
    assert native['attachments'] >= 1
    assert native['page_size'] and native['ods_major']
    assert native['uptime'] == 'not reported by Firebird'
    assert native['administration']['allowed_operations'] == ['inspect']


def test_a_second_attachment_is_counted(env):
    path = env.database('status-count')
    route = env.route(path)
    before = status(env, route)['native']['attachments']
    other = env.connect(path)
    try:
        assert status(env, route)['native']['attachments'] == before + 1
    finally:
        other.close()


def test_the_form_shows_only_fields_the_resource_carries(env):
    native = status(env, env.route(env.database('status-form')))['native']
    for field in json.loads(FORM.read_text(encoding='utf-8'))['fields']:
        assert field['readonly'] is True
        if field['initial_value_path'][0] == 'native':
            assert field['initial_value_path'][1] in native
