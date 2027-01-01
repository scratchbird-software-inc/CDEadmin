##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

from __future__ import annotations

import os
from flask import Flask

import config as app_config_module
from pgadmin.cdeadmin.workspace.shell_authority import init_app


def _build_test_app(tmp_path):
    app = Flask(__name__)
    app.secret_key = 'test-shell-authority-secret'
    app.config['TESTING'] = True
    app.config['DATA_DIR'] = str(tmp_path)
    app_config_module.SERVER_MODE = False
    store = init_app(app, db_path=os.path.join(str(tmp_path), 'shell_settings.fdb'))
    return app, store


def test_shell_authorization_and_data_navigator_first(tmp_path):
    app, _store = _build_test_app(tmp_path)
    client = app.test_client()

    resp = client.get('/cdeadmin/api/shell/authorization')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['schema'] == 'cdeadmin.shell-authorization.v1'
    assert data['applications'][0]['id'] == 'data-navigator'
    assert data['applications'][0]['authorized'] is True

    # Disable cube-designer and set an action override; data-navigator cannot be disabled
    put_resp = client.put(
        '/cdeadmin/api/shell/authorization',
        json={
            'disabled_applications': ['cube-designer', 'data-navigator'],
            'action_overrides': {
                'erd.designer.accept': 'disabled',
                'bi.designer.outward_review': 'invisible',
            },
        },
    )
    assert put_resp.status_code == 200
    updated = put_resp.get_json()
    by_id = {item['id']: item for item in updated['applications']}
    assert by_id['data-navigator']['authorized'] is True
    assert by_id['cube-designer']['authorized'] is False
    assert by_id['cube-designer']['status'] == 'invisible'
    assert updated['action_overrides']['erd.designer.accept'] == 'disabled'
    assert updated['action_overrides']['bi.designer.outward_review'] == 'invisible'


def test_global_and_application_settings_with_drawer_reset(tmp_path):
    app, _store = _build_test_app(tmp_path)
    client = app.test_client()

    # Resize drawers & set per-application panel_gap + area_zoom for erd-designer
    put_resp = client.put(
        '/cdeadmin/api/shell/settings',
        json={
            'application_id': 'erd-designer',
            'left_drawer_width': 410,
            'right_drawer_width': 460,
            'show_tabbed_icon_bar': False,
            'panel_gap': 10,
            'area_zoom': {'area_3b': 115, 'area_3e': 125},
        },
    )
    assert put_resp.status_code == 200
    saved = put_resp.get_json()['settings']
    assert saved['left_drawer_width'] == 410
    assert saved['right_drawer_width'] == 460
    assert saved['show_tabbed_icon_bar'] is False
    assert saved['panel_gap'] == 10
    assert saved['area_zoom'] == {'area_3b': 115, 'area_3e': 125}

    # Global panel_gap & per-area zoom
    g_resp = client.put(
        '/cdeadmin/api/shell/settings',
        json={
            'global': {
                'panel_gap': 8,
                'area_zoom': {'area_1': 110, 'area_2': 120, 'area_3e': 105},
            }
        },
    )
    assert g_resp.status_code == 200
    g_saved = g_resp.get_json()['settings']
    assert g_saved['panel_gap'] == 8
    assert g_saved['area_zoom']['area_1'] == 110
    assert g_saved['area_zoom']['area_2'] == 120
    assert g_saved['area_zoom']['area_3e'] == 105
    assert g_saved['area_zoom']['area_3a'] == 100

    # Reset drawers back to default
    reset_resp = client.post('/cdeadmin/api/shell/settings/erd-designer/reset-drawers')
    assert reset_resp.status_code == 200
    reset_cfg = reset_resp.get_json()['settings']
    assert reset_cfg['left_drawer_width'] == reset_cfg['default_left_drawer_width']
    assert reset_cfg['right_drawer_width'] == reset_cfg['default_right_drawer_width']
    assert reset_cfg['drawer_reset_revision'] == 1


def test_session_lock_unlock_and_server_actions_and_reference(tmp_path):
    app, store = _build_test_app(tmp_path)
    store.register_server_action(
        'erd.test.ping',
        lambda payload, actor: {'echo': payload.get('msg'), 'actor': actor},
    )
    client = app.test_client()

    status0 = client.get('/cdeadmin/api/shell/session/status').get_json()
    assert status0['locked'] is False

    lock_resp = client.post('/cdeadmin/api/shell/session/lock')
    assert lock_resp.status_code == 200
    assert client.get('/cdeadmin/api/shell/session/status').get_json()['locked'] is True

    unlock_resp = client.post('/cdeadmin/api/shell/session/unlock', json={'password': ''})
    assert unlock_resp.status_code == 200
    assert client.get('/cdeadmin/api/shell/session/status').get_json()['locked'] is False

    # Reference endpoints
    for topic in ('sql', 'engines', 'glossary'):
        ref_resp = client.get(f'/cdeadmin/api/shell/reference/{topic}')
        assert ref_resp.status_code == 200
        assert len(ref_resp.get_json()['entries']) >= 3

    # Server action invocation & authorization enforcement
    act_resp = client.post(
        '/cdeadmin/api/shell/actions/erd.test.ping/invoke',
        json={'msg': 'hello'},
    )
    assert act_resp.status_code == 200
    assert act_resp.get_json()['result']['echo'] == 'hello'

    client.put(
        '/cdeadmin/api/shell/authorization',
        json={'action_overrides': {'erd.test.ping': 'disabled'}},
    )
    denied = client.post(
        '/cdeadmin/api/shell/actions/erd.test.ping/invoke',
        json={'msg': 'blocked'},
    )
    assert denied.status_code == 403


def test_color_schemes_typography_placements_engines_and_security(tmp_path):
    app, _store = _build_test_app(tmp_path)
    client = app.test_client()

    # 1. Save custom colour scheme, typography, and menu/iconbar placements
    custom_scheme = {
        'id': 'custom_midnight_amber',
        'label': 'Midnight Amber',
        'baseTone': 'dark',
        'backdropA': '#0b101b',
        'stripB': '#121929',
        'islandBg': '#182136',
        'drawerBg': '#141c2e',
        'fg': '#f8fafc',
        'muted': '#94a3b8',
        'border': '#334155',
        'accent': '#f59e0b',
    }
    save_resp = client.put(
        '/cdeadmin/api/shell/settings',
        json={
            'global': {
                'active_color_scheme': 'custom_midnight_amber',
                'custom_color_schemes': [custom_scheme],
                'enabled_scheme_ids': ['light', 'dark', 'nord_dark', 'custom_midnight_amber'],
                'typography': {
                    'ui_font_family': '"Atkinson Hyperlegible", sans-serif',
                    'mono_font_family': '"JetBrains Mono", monospace',
                    'diagram_font_family': '"IBM Plex Sans", sans-serif',
                    'ui_font_size': 15,
                    'mono_font_size': 13,
                    'line_height': 1.5,
                    'mono_ligatures': True,
                },
                'quick_access': ['shell.quick.new', 'shell.quick.save'],
                'menu_placements': {'window': {'visible': True, 'index': 70}},
                'icon_assignments': {'action.refresh': 'action.sync'},
            },
            'applications': {
                'sql-editor': {
                    'notebookbar_placements': {
                        'tabs': [{'id': 'sql-main', 'label': 'SQL', 'actions': ['sql.execute', 'sql.cancel']}],
                    },
                    'quick_access': ['shell.quick.new', 'sql.execute'],
                },
            },
        },
    )
    assert save_resp.status_code == 200
    payload = save_resp.get_json()
    assert payload['settings']['active_color_scheme'] == 'custom_midnight_amber'
    assert payload['settings']['typography']['ui_font_size'] == 15
    assert payload['settings']['typography']['mono_font_family'] == '"JetBrains Mono", monospace'
    assert payload['applications']['sql-editor']['quick_access'] == ['shell.quick.new', 'sql.execute']

    # 2. Database Engines registry GET & PUT
    eng_get = client.get('/cdeadmin/api/shell/engines')
    assert eng_get.status_code == 200
    engines_data = eng_get.get_json()
    assert len(engines_data['engines']) >= 10
    assert all('local_detected' in row and 'local_available' in row for row in engines_data['engines'])

    eng_put = client.put(
        '/cdeadmin/api/shell/engines',
        json={'enabled_engines': ['postgresql', 'firebird', 'duckdb']},
    )
    assert eng_put.status_code == 200
    assert eng_put.get_json()['enabled_engine_ids'] == ['duckdb', 'firebird', 'postgresql']

    # 3. Security configuration: groups, users, and application availability
    sec0 = client.get('/cdeadmin/api/shell/security').get_json()
    assert sec0['schema'] == 'cdeadmin.shell-security.v1'
    assert any(g['id'] == 'administrators' for g in sec0['groups'])

    # Create a custom group that revokes erd-designer & schema-compare
    grp_resp = client.post(
        '/cdeadmin/api/shell/security/groups',
        json={
            'id': 'readonly-viewers',
            'name': 'Read-Only Viewers',
            'description': 'May inspect catalogs and BI dashboards only.',
            'enabled_applications': ['data-navigator', 'bi-designer'],
            'disabled_applications': ['erd-designer', 'schema-compare', 'sql-editor'],
            'permissions': [],
        },
    )
    assert grp_resp.status_code == 200

    # Create a user assigned to readonly-viewers
    usr_resp = client.post(
        '/cdeadmin/api/shell/security/users',
        json={
            'username': 'alice',
            'email': 'alice@example.org',
            'active': True,
            'groups': ['readonly-viewers'],
        },
    )
    assert usr_resp.status_code == 200

    alice_authz = _store.resolve_user_authorization('alice')
    alice_apps = {a['id']: a['authorized'] for a in alice_authz['applications']}
    assert alice_apps['data-navigator'] is True
    assert alice_apps['bi-designer'] is True
    assert alice_apps['erd-designer'] is False
    assert alice_apps['schema-compare'] is False

    # System-wide disable bi-designer overrides group enablement
    client.put('/cdeadmin/api/shell/security', json={'system_disabled_applications': ['bi-designer']})
    alice_authz2 = _store.resolve_user_authorization('alice')
    alice_apps2 = {a['id']: a['authorized'] for a in alice_authz2['applications']}
    assert alice_apps2['bi-designer'] is False

    # 4. Live language switching returns merged UI translation catalog immediately
    lang_post = client.post('/cdeadmin/api/shell/language', json={'language': 'fr'})
    assert lang_post.status_code == 200
    lang_payload = lang_post.get_json()
    assert lang_payload['current'] == 'fr'
    assert isinstance(lang_payload.get('catalog'), dict)
    assert lang_payload['catalog'].get('Properties') == 'Propriétés'
    assert lang_payload['catalog'].get('Verify Endpoint') == 'Vérifier le point de terminaison'

    lang_get = client.get('/cdeadmin/api/shell/languages')
    assert lang_get.status_code == 200
    lang_get_payload = lang_get.get_json()
    assert lang_get_payload['current'] == 'fr'
    assert lang_get_payload['catalog'].get('Connectors (%s)') == 'Connecteurs (%s)'

    # 5. All 15 supported languages ship complete gettext + shell catalogs
    expected_codes = {
        'en', 'zh-Hans', 'zh-Hant', 'cs', 'fr', 'de', 'id', 'it',
        'ja', 'ko', 'pl', 'pt-BR', 'ru', 'es', 'sv',
    }
    listed_codes = {row['code'] for row in lang_get_payload['languages']}
    assert expected_codes.issubset(listed_codes)
    for code in sorted(expected_codes - {'en'}):
        sw = client.post('/cdeadmin/api/shell/language', json={'language': code})
        assert sw.status_code == 200
        sw_json = sw.get_json()
        assert sw_json['current'] == code
        assert len(sw_json['catalog']) >= 300
        assert sw_json['catalog'].get('Browse data') not in (None, '', 'Browse data')
        assert sw_json['catalog'].get('Settings') not in (None, '')


def test_user_preferences_persistence_and_command_line_tabbed_icon_bar(tmp_path):
    app, _store = _build_test_app(tmp_path)
    client = app.test_client()

    authz = client.get('/cdeadmin/api/shell/authorization').get_json()
    by_id = {item['id']: item for item in authz['applications']}
    assert by_id['command-line']['supports_tabbed_icon_bar'] is True
    assert 'user_preferences' in authz
    assert authz['user_preferences']['query_limits'] == 1000
    assert authz['user_preferences']['ddn_dialect'] == 'ddn-next-1'

    get0 = client.get('/cdeadmin/api/shell/preferences')
    assert get0.status_code == 200
    prefs0 = get0.get_json()['preferences']
    assert prefs0['query_limits'] == 1000

    put_resp = client.put(
        '/cdeadmin/api/shell/preferences',
        json={
            'preferences': {
                'query_limits': 500,
                'auto_commit': False,
                'git_review_gate': True,
                'shortcut_overrides': {'shell.command_palette': 'Ctrl+Shift+P'},
            }
        },
    )
    assert put_resp.status_code == 200
    saved = put_resp.get_json()['preferences']
    assert saved['query_limits'] == 500
    assert saved['auto_commit'] is False
    assert saved['git_review_gate'] is True
    assert saved['shortcut_overrides']['shell.command_palette'] == 'Ctrl+Shift+P'

    # Also accessible via /settings?scope=user and PUT /settings with scope='user'
    put2 = client.put(
        '/cdeadmin/api/shell/settings',
        json={
            'scope': 'user',
            'user': {'query_limits': 250},
        },
    )
    assert put2.status_code == 200
    assert put2.get_json()['preferences']['query_limits'] == 250
    assert put2.get_json()['preferences']['auto_commit'] is False

    get_scoped = client.get('/cdeadmin/api/shell/settings?scope=user').get_json()
    assert get_scoped['scope'] == 'user'
    assert get_scoped['preferences']['query_limits'] == 250


def test_global_tib_config_sections_and_action_definitions_persistence(tmp_path):
    app, _store = _build_test_app(tmp_path)
    client = app.test_client()

    put_resp = client.put(
        '/cdeadmin/api/shell/settings',
        json={
            'global': {
                'tib_config': {
                    'subtab_visibility': 'multi_only',
                    'section_height_px': 92,
                    'hero_button_px': 44,
                    'show_section_headers': True,
                },
                'tib_sections': {
                    'SEC-TX': {
                        'label': 'Transaction Controls',
                        'sectionIcon': 'tib.section_transaction',
                    },
                },
                'action_definitions': {
                    'tib.execute_statement': {
                        'text': 'Run Active SQL',
                        'icon': 'tib.execute_script',
                        'hint': 'Execute current statement via custom handler',
                        'status': 'enabled',
                        'target': {
                            'kind': 'client',
                            'handlerId': 'sql.exec_statement',
                        },
                    },
                },
            },
        },
    )
    assert put_resp.status_code == 200

    authz = client.get('/cdeadmin/api/shell/authorization').get_json()
    gcfg = authz['global_settings']
    assert gcfg['tib_config']['section_height_px'] == 92
    assert gcfg['tib_config']['subtab_visibility'] == 'multi_only'
    assert gcfg['tib_sections']['SEC-TX']['label'] == 'Transaction Controls'
    act_def = gcfg['action_definitions']['tib.execute_statement']
    assert act_def['text'] == 'Run Active SQL'
    assert act_def['icon'] == 'tib.execute_script'
    assert act_def['status'] == 'enabled'
    assert act_def['target']['handlerId'] == 'sql.exec_statement'






def test_legacy_sqlite_settings_are_imported_once_and_left_untouched(tmp_path):
    import sqlite3
    from pgadmin.cdeadmin.workspace.shell_authority import ShellAuthorityStore
    legacy = tmp_path / 'shell_settings.db'
    con = sqlite3.connect(legacy)
    con.execute('CREATE TABLE shell_kv (scope TEXT, key TEXT, value_json TEXT, updated_at TEXT, PRIMARY KEY (scope, key))')
    con.execute("INSERT INTO shell_kv VALUES ('s', 'k', '{\"a\": 1}', '2026-01-01')")
    con.commit(); con.close()
    before = legacy.read_bytes()
    store = ShellAuthorityStore(str(tmp_path / 'shell_settings.fdb'))
    assert store._get_json('s', 'k', None) == {'a': 1}
    store._put_json('s', 'k', {'a': 2})
    again = ShellAuthorityStore(str(tmp_path / 'shell_settings.fdb'))   # no second import
    assert again._get_json('s', 'k', None) == {'a': 2}
    assert legacy.read_bytes() == before


class _User:
    def __init__(self, password=None, masterpass_check=None):
        self.password, self.masterpass_check = password, masterpass_check


def _unlock(monkeypatch, *, server_mode, user, master_required, password, master_ok=lambda pw: pw == 'the-master'):
    from pgadmin.cdeadmin.workspace import shell_authority
    import pgadmin.utils.master_password as master_password
    monkeypatch.setattr(app_config_module, 'SERVER_MODE', server_mode)
    monkeypatch.setattr(app_config_module, 'MASTER_PASSWORD_REQUIRED', master_required, raising=False)
    monkeypatch.setattr(shell_authority, 'current_user', user)
    monkeypatch.setattr(master_password, 'validate_master_password', master_ok)
    import flask_security.utils as security_utils
    monkeypatch.setattr(security_utils, 'verify_password', lambda pw, hashed: pw == 'account-password')
    return shell_authority._verify_unlock_credentials(password)


def test_desktop_unlock_needs_the_master_password_when_one_is_set(monkeypatch):
    user = _User(password='random-hash', masterpass_check='check-text')
    assert _unlock(monkeypatch, server_mode=False, user=user, master_required=True, password='')[0] is False
    assert _unlock(monkeypatch, server_mode=False, user=user, master_required=True, password='wrong') == (False, 'Incorrect master password.')
    assert _unlock(monkeypatch, server_mode=False, user=user, master_required=True, password='the-master') == (True, '')
    # the account's own password is not what is asked for in desktop mode
    assert _unlock(monkeypatch, server_mode=False, user=user, master_required=True, password='account-password')[0] is False


def test_desktop_unlock_is_a_screen_lock_when_there_is_no_master_password(monkeypatch):
    # the account's password is random and unseen, so it cannot be required; with no master password nothing can be
    for user, required in ((_User(password='random-hash'), True), (_User(password='random-hash', masterpass_check='x'), False)):
        assert _unlock(monkeypatch, server_mode=False, user=user, master_required=required, password='') == (True, '')


def test_server_mode_still_needs_the_account_password_and_an_sso_user_without_one_still_unlocks(monkeypatch):
    user = _User(password='hash', masterpass_check='check-text')
    assert _unlock(monkeypatch, server_mode=True, user=user, master_required=True, password='')[0] is False
    assert _unlock(monkeypatch, server_mode=True, user=user, master_required=True, password='the-master')[0] is False
    assert _unlock(monkeypatch, server_mode=True, user=user, master_required=True, password='account-password') == (True, '')
    assert _unlock(monkeypatch, server_mode=True, user=_User(), master_required=True, password='') == (True, '')


def test_a_users_own_keys_are_kept_per_user_and_cleaned(tmp_path):
    from pgadmin.cdeadmin.workspace.shell_authority import clean_keybindings

    app, store = _build_test_app(tmp_path)
    client = app.test_client()
    # never saved: the preference is absent, which is how a browser knows to offer its own keys to the server
    assert 'keybindings' not in client.get('/cdeadmin/api/shell/preferences').get_json()['preferences']

    keys = {
        'overrides': {'grid.filter': 'Alt+Shift+G', 'shell.focus_tree': ''},   # '' = the user took the key away
        'userBindings': [{'id': 'user.a', 'commandId': 'legacy.application.mnu_about', 'scope': 'global',
                          'key': 'Alt+Shift+J', 'label': 'About ScratchBird Studio'}],
    }
    put = client.put('/cdeadmin/api/shell/preferences', json={'preferences': {'keybindings': keys}})
    assert put.status_code == 200
    assert put.get_json()['preferences']['keybindings'] == keys
    assert client.get('/cdeadmin/api/shell/preferences').get_json()['preferences']['keybindings'] == keys

    # another user has none, and changing theirs leaves the first user's alone
    assert 'keybindings' not in store.get_user_preferences('someone-else')
    store.update_user_preferences('someone-else', {'keybindings': {'overrides': {'grid.filter': 'F7'}, 'userBindings': []}})
    assert store.get_user_preferences('someone-else')['keybindings']['overrides'] == {'grid.filter': 'F7'}
    assert client.get('/cdeadmin/api/shell/preferences').get_json()['preferences']['keybindings'] == keys

    # saving other preferences keeps the keys; saving an empty choice clears them
    client.put('/cdeadmin/api/shell/preferences', json={'preferences': {'query_limits': 300}})
    assert client.get('/cdeadmin/api/shell/preferences').get_json()['preferences']['keybindings'] == keys
    client.put('/cdeadmin/api/shell/preferences', json={'preferences': {'keybindings': {'overrides': {}, 'userBindings': []}}})
    assert client.get('/cdeadmin/api/shell/preferences').get_json()['preferences']['keybindings'] == {'overrides': {}, 'userBindings': []}

    # a value that is not a mapping leaves what is stored alone
    store.update_user_preferences('someone-else', {'keybindings': 'garbage'})
    assert store.get_user_preferences('someone-else')['keybindings']['overrides'] == {'grid.filter': 'F7'}
    assert clean_keybindings(None) is None and clean_keybindings([]) is None


def test_keybinding_values_from_the_browser_are_bounded():
    from pgadmin.cdeadmin.workspace.shell_authority import (
        KEYBINDINGS_MAX_OVERRIDES, KEYBINDINGS_MAX_USER_KEYS, clean_keybindings)

    cleaned = clean_keybindings({
        'overrides': {**{f'b{i}': 'F7' for i in range(KEYBINDINGS_MAX_OVERRIDES + 50)}, 'x' * 500: 'F8', 'ok': 5, '': 'F9'},
        'userBindings': [
            {'commandId': 'a.b', 'key': 'F7', 'scope': 'nonsense', 'label': 'x' * 1000, 'extra': 'dropped'},
            {'commandId': 'a.b', 'key': ''},                                   # no key
            {'key': 'F8'},                                                     # no command and no macro
            {'macro': {'steps': []}, 'key': 'F9'},                             # a macro needs no commandId
            {'commandId': 'a.b', 'key': 'F7', 'arguments': {'blob': 'y' * 20000}},   # arguments past the cap
            'not a mapping',
        ] + [{'commandId': 'c', 'key': 'F7'}] * (KEYBINDINGS_MAX_USER_KEYS + 20),
    })
    assert len(cleaned['overrides']) == KEYBINDINGS_MAX_OVERRIDES
    assert 'ok' not in cleaned['overrides'] and '' not in cleaned['overrides'] and 'x' * 500 not in cleaned['overrides']
    assert len(cleaned['userBindings']) == KEYBINDINGS_MAX_USER_KEYS
    first, macro, big = cleaned['userBindings'][0], cleaned['userBindings'][1], cleaned['userBindings'][2]
    assert first == {'key': 'F7', 'scope': 'global', 'commandId': 'a.b'}      # bad scope -> global, long label and extra field dropped
    assert macro['macro'] == {'steps': []} and 'commandId' not in macro
    assert 'arguments' not in big
