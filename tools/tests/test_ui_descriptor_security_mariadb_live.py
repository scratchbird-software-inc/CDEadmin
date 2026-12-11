"""MariaDB accounts, roles, membership and grants, read live (Decision 21; DM-SEC-02).

The declared ``mariadb/security.json`` is checked against what the provider
returns from the demo MariaDB container: every field it names is a field the
rows carry, its listing rules find every scope the server reports, and the
privileges it declares are privileges the server accepts. Skipped when the
container is not running. Every account, role, table and routine this creates is
dropped afterwards.

The descriptor is complete (grant and revoke are covered by test_mariadb_privilege_operations_live.py);
these tests change the server with plain statements and read the effect back
through the provider.
"""
import json
import subprocess
import sys
import uuid
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT), str(ROOT / 'web'), str(ROOT / 'tools'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(ROOT / 'web/pgadmin')]
    sys.modules['pgadmin'] = package

CONTAINER, PORT, SCHEMA = 'cdeadmin-demo-mariadb', 53307, 'cdeadmin_demo'
DESCRIPTORS = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors/mariadb'


def _security():
    return json.loads((DESCRIPTORS / 'security.json').read_text(encoding='utf-8'))


def _dialect():
    return json.loads((DESCRIPTORS / 'options.json').read_text(encoding='utf-8'))['dialect']


def _root_password():
    try:
        env = subprocess.check_output(
            ['docker', 'inspect', CONTAINER, '--format', '{{range .Config.Env}}{{println .}}{{end}}'],
            text=True, timeout=20)
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'{CONTAINER} is not available: {error}')
    for line in env.splitlines():
        if line.startswith('MARIADB_ROOT_PASSWORD='):
            return line.split('=', 1)[1]
    pytest.skip('the demo container does not expose a root password')


@pytest.fixture
def env():
    import mysql.connector
    from pgadmin.cdeadmin.providers.mysql_family.provider import MARIADB_PROFILE, _create_client
    from tools.mysql_driver_gate_support import provider_access
    password = _root_password()
    settings = {'host': '127.0.0.1', 'port': PORT, 'user': 'root', 'database': SCHEMA}
    try:
        server = mysql.connector.connect(**settings, password=password, autocommit=True)
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'MariaDB demo is not reachable: {error}')
    tag = uuid.uuid4().hex[:8]
    names = SimpleNamespace(role=f'sr_role_{tag}', member=f'sr_user_{tag}', table=f'sr_t_{tag}',
                            view=f'sr_v_{tag}', routine=f'sr_p_{tag}')
    cursor = server.cursor()
    for statement in (
            f'CREATE ROLE `{names.role}`',
            f"CREATE USER `{names.member}`@`%` IDENTIFIED BY '{uuid.uuid4().hex}Aa1'",
            f'CREATE TABLE `{SCHEMA}`.`{names.table}` (id INT PRIMARY KEY, a INT, b INT)',
            f'CREATE VIEW `{SCHEMA}`.`{names.view}` AS SELECT id, a, b FROM `{SCHEMA}`.`{names.table}`'):
        cursor.execute(statement)
    route, permissions = provider_access({**settings, 'ssl': False}, password=password)
    client = _create_client(MARIADB_PROFILE, permissions, SimpleNamespace(pool_namespace='sec-' + tag))

    def listed(kind):
        return [r for r in client.list_resources({'route': dict(route)}) if r['resource_kind'] == kind]

    def one(sql, params=()):
        cursor.execute(sql, params)
        return cursor.fetchall()

    try:
        yield SimpleNamespace(names=names, listed=listed, one=one, exec=lambda sql: cursor.execute(sql), tag=tag)
    finally:
        client.close()
        for statement in (f'DROP PROCEDURE IF EXISTS `{SCHEMA}`.`{names.routine}`',
                          f'DROP VIEW IF EXISTS `{SCHEMA}`.`{names.view}`',
                          f'DROP TABLE IF EXISTS `{SCHEMA}`.`{names.table}`',
                          f'DROP USER IF EXISTS `{names.member}`@`%`', f'DROP ROLE IF EXISTS `{names.role}`'):
            cursor.execute(statement)
        cursor.close()
        server.close()


def _by_id(env, kind, resource_id):
    matches = [r for r in env.listed(kind) if r['resource_id'] == resource_id]
    assert matches, f'the provider does not list {resource_id}'
    return matches[0]


def _rows(env, grantee):
    return [r['native'] for r in env.listed('privilege') if r['native'].get('grantee') == grantee]


def _match(listing, kind, native, path):
    """The Python twin of grantRows' filter in DescriptorObjectGrants.jsx."""
    spec = listing['kinds'][kind]
    return (native.get(listing['scope_field']) in spec['scopes']
            and all(native.get(field) == path[len(path) - len(spec['fields']) + i] for i, field in enumerate(spec['fields']))
            and all(native.get(k) == v for k, v in (spec.get('where') or {}).items()))


def test_the_descriptor_is_complete_and_maps_the_grant_dialog():
    security = _security()
    assert security['status'] == 'complete' and security['grants']['status'] == 'complete'
    assert 'dialog' in security['grants']


def test_accounts_and_roles_are_listed_apart_and_roles_have_no_host(env):
    names = env.names
    account = _by_id(env, 'user', f'user:{names.member}@%')
    role = _by_id(env, 'role', f'role:{names.role}')
    assert (account['native']['user'], account['native']['host']) == (names.member, '%')
    assert (role['native']['user'], role['native']['host']) == (names.role, '')
    # the role is not also an account, and the account is not also a role
    assert f'user:{names.role}@' not in {r['resource_id'] for r in env.listed('user')}
    assert not [r for r in env.listed('role') if r['resource_id'].startswith(f'role:{names.member}')]
    principals = {p['kind']: p for p in _security()['principals']}
    assert principals['user']['identity'] == ['name', 'host'] and principals['role']['identity'] == ['name']
    assert 'merged_into' not in (principals['role'].get('roster') or {})


def test_the_roster_markers_read_fields_the_account_rows_carry(env):
    names = env.names
    markers = {m['label']: m for m in _security()['principals'][0]['roster']['markers']}
    account = lambda: _by_id(env, 'user', f'user:{names.member}@%')['native']  # noqa: E731
    locked, expired = markers['Locked'], markers['Password expired']
    assert account()[locked['field']] != locked['equals']
    assert account()[expired['field']] != expired['equals']
    env.exec(f'ALTER USER `{names.member}`@`%` ACCOUNT LOCK')
    assert account()[locked['field']] == locked['equals']
    env.exec(f'ALTER USER `{names.member}`@`%` PASSWORD EXPIRE')
    assert account()[expired['field']] == expired['equals']
    env.exec(f'ALTER USER `{names.member}`@`%` ACCOUNT UNLOCK')
    assert account()[locked['field']] != locked['equals']


def test_the_membership_listings_name_fields_the_provider_returns(env):
    names = env.names
    membership = _security()['membership']
    env.exec(f'GRANT `{names.role}` TO `{names.member}`@`%` WITH ADMIN OPTION')
    env.exec(f'SET DEFAULT ROLE `{names.role}` FOR `{names.member}`@`%`')
    member = _by_id(env, 'user', f'user:{names.member}@%')['native']
    held = member[membership['member_of_listing']['native_field']]
    assert held, member
    for column in membership['member_of_listing']['columns']:
        assert column['field'] in held[0], (column, held[0])
    assert held[0]['role'] == names.role and held[0]['admin_option'] is True and held[0]['default_role'] is True
    role = _by_id(env, 'role', f'role:{names.role}')['native']
    members = role[membership['listing']['native_field']]
    for column in membership['listing']['columns']:
        assert column['field'] in members[0], (column, members[0])
    mine = [m for m in members if m['user'] == names.member]
    assert mine and mine[0]['principal'] == f'{names.member}@%' and mine[0]['admin_option'] is True
    # a membership without the admin option reads as such
    env.exec(f'REVOKE `{names.role}` FROM `{names.member}`@`%`')
    env.exec(f'GRANT `{names.role}` TO `{names.member}`@`%`')
    again = _by_id(env, 'user', f'user:{names.member}@%')['native']['member_of']
    assert again and again[0]['admin_option'] is False


def test_the_declared_listing_finds_every_scope_the_server_reports(env):
    listing = _security()['grants']['listing']
    names = env.names
    account = listing['grantee_template'].format(user=names.member, host='%')
    role = listing['grantee_template'].format(user=names.role, host='')
    assert (account, role) == (f"'{names.member}'@'%'", f"'{names.role}'@''")
    env.exec(f'CREATE PROCEDURE `{SCHEMA}`.`{names.routine}`() BEGIN END')
    for statement in (f'GRANT PROCESS ON *.* TO `{names.member}`@`%`',
                      f'GRANT SELECT ON `{SCHEMA}`.* TO `{names.member}`@`%` WITH GRANT OPTION',
                      f'GRANT SELECT, UPDATE ON `{SCHEMA}`.`{names.table}` TO `{names.member}`@`%`',
                      f'GRANT INSERT (a) ON `{SCHEMA}`.`{names.table}` TO `{names.member}`@`%`',
                      f'GRANT EXECUTE ON PROCEDURE `{SCHEMA}`.`{names.routine}` TO `{names.member}`@`%`',
                      f'GRANT SELECT ON `{SCHEMA}`.`{names.view}` TO `{names.role}`'):
        env.exec(statement)
    rows = _rows(env, account)
    by_scope = {}
    for native in rows:
        by_scope.setdefault(native['scope'], []).append(native)
    assert set(by_scope) == {'global', 'database', 'table', 'column', 'routine'}, sorted(by_scope)
    assert [n['privilege'] for n in by_scope['global']] == ['PROCESS']
    table_path = [SCHEMA, names.table]
    found = [(n['privilege'], n.get('column_name')) for n in rows if _match(listing, 'table', n, table_path)]
    assert sorted(found, key=str) == sorted([('SELECT', None), ('UPDATE', None), ('INSERT', 'a')], key=str), found
    assert [n['privilege'] for n in rows if _match(listing, 'database', n, [SCHEMA])] == ['SELECT']
    assert [n['privilege'] for n in rows if _match(listing, 'procedure', n, [SCHEMA, names.routine])] == ['EXECUTE']
    assert not [n for n in rows if _match(listing, 'function', n, [SCHEMA, names.routine])]
    grantable = {n['privilege']: n[listing['grant_option_field']] for n in by_scope['database']}
    assert grantable == {'SELECT': listing['grant_option_equals']}
    # a role is a grantee too, written with an empty host, and a view is read like a table
    role_rows = _rows(env, role)
    assert [(n['privilege'], n['scope']) for n in role_rows if _match(listing, 'view', n, [SCHEMA, names.view])] \
        == [('SELECT', 'table')], role_rows


def test_the_declared_privileges_are_accepted_by_the_server(env):
    """Every column privilege the descriptor declares is accepted, and one it does not declare is refused."""
    security = _security()
    names = env.names
    grantee = f'`{names.member}`@`%`'
    declared = security['grants']['column_privileges']
    for kind, privileges in declared.items():
        target = names.table if kind == 'table' else names.view
        for privilege in privileges:
            env.exec(f'GRANT {privilege} (a) ON `{SCHEMA}`.`{target}` TO {grantee}')
    with pytest.raises(Exception):
        env.exec(f'GRANT DELETE (a) ON `{SCHEMA}`.`{names.table}` TO {grantee}')
    dialect = _dialect()
    refused = []
    for privilege in dialect['system_privileges']:
        if privilege == 'ALL':
            continue
        try:
            env.exec(f'GRANT {privilege} ON *.* TO {grantee}')
        except Exception as error:  # noqa: BLE001
            refused.append((privilege, str(error)[:80]))
    assert refused == [], 'declared system privileges the server does not accept: %s' % refused
    for kind in security['grants']['listing']['kinds']:
        scope = {'database': f'`{SCHEMA}`.*', 'table': f'`{SCHEMA}`.`{names.table}`',
                 'view': f'`{SCHEMA}`.`{names.view}`'}.get(kind)
        if scope is None:
            continue
        bad = []
        for privilege in dialect['privileges'].get(kind, []):
            try:
                env.exec(f'GRANT {privilege} ON {scope} TO {grantee}')
            except Exception as error:  # noqa: BLE001
                bad.append((privilege, str(error)[:80]))
        assert bad == [], f'declared {kind} privileges the server does not accept: {bad}'


def test_package_grants_are_listed_and_a_package_body_grant_is_known_not_to_be(env):
    """The package kind finds the package's own grant; a package body grant is a
    second routine type the one-rule listing cannot name (said in the descriptor's notes)."""
    listing = _security()['grants']['listing']
    names = env.names
    package = f'sr_pkg_{env.tag}'
    try:
        env.exec("SET sql_mode='ORACLE'")
        env.exec(f'CREATE PACKAGE `{SCHEMA}`.`{package}` AS PROCEDURE p1; END')
        env.exec(f'CREATE PACKAGE BODY `{SCHEMA}`.`{package}` AS PROCEDURE p1 AS BEGIN NULL; END; END')
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'this MariaDB cannot create a package: {error}')
    finally:
        env.exec("SET sql_mode=''")
    try:
        account = listing['grantee_template'].format(user=names.member, host='%')
        env.exec(f'GRANT EXECUTE ON PACKAGE `{SCHEMA}`.`{package}` TO `{names.member}`@`%`')
        env.exec(f'GRANT EXECUTE ON PACKAGE BODY `{SCHEMA}`.`{package}` TO `{names.member}`@`%`')
        rows = _rows(env, account)
        types = sorted(n['routine_type'] for n in rows if n.get('routine_name') == package)
        assert types == ['PACKAGE', 'PACKAGE BODY'], rows
        listed = [n['routine_type'] for n in rows if _match(listing, 'package', n, [SCHEMA, package])]
        assert listed == ['PACKAGE']
        assert 'package body' in _security()['notes'].lower()
    finally:
        env.exec(f'DROP PACKAGE BODY IF EXISTS `{SCHEMA}`.`{package}`')
        env.exec(f'DROP PACKAGE IF EXISTS `{SCHEMA}`.`{package}`')
