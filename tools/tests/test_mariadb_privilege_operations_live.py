"""MariaDB grant and revoke operations (DM-SEC-02): the declared dialogs' drafts compile, and what they compile runs on a live
MariaDB 12.2.2 and does what the dialog says (docs/DATA_ENGINE_MANAGER.md).

The dialog draft is built the way the OperationDialog builds it (field defaults plus the person's values); it is compiled by the
provider's administration (``validate`` then the statement compiler) and the statement is executed on the server with a plain
driver, then the effect is read back from the server's own grant tables. This does not need the rebuilt ScratchBird Studio MariaDB
connector that the provider round trip (``test_ui_descriptor_operations_mariadb.py``) needs. Set ``CDEADMIN_ROUNDTRIP_MARIADB`` to
``{"host", "port", "user", "password"}`` for an account that may create databases, accounts and roles (``source
.devstate/live/env.sh`` after ``tools/development/live_engines.sh up``). Skipped otherwise; everything it creates is dropped.
"""
import json
import os
import sys
import uuid
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools')):
    if entry not in sys.path:
        sys.path.insert(0, entry)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(ROOT / 'web/pgadmin')]
    sys.modules['pgadmin'] = package

SETTINGS = os.environ.get('CDEADMIN_ROUNDTRIP_MARIADB')
if not SETTINGS:
    pytest.skip('CDEADMIN_ROUNDTRIP_MARIADB is not set', allow_module_level=True)
mariadb = pytest.importorskip('mariadb')

from pgadmin.cdeadmin.providers.mysql_family.provider import MARIADB_ADMINISTRATION as ADMINISTRATION  # noqa: E402
from ui_descriptor_roundtrip import engine_operations, operation_draft  # noqa: E402

SETTINGS = json.loads(SETTINGS)
OPERATIONS = engine_operations('mariadb')
UNIQUE = uuid.uuid4().hex[:6]
DATABASE, USER, ROLE, OTHER = f'priv_{UNIQUE}', f'pu_{UNIQUE}', f'pr_{UNIQUE}', f'po_{UNIQUE}'


def connect(database=None):
    return mariadb.connect(host=SETTINGS['host'], port=int(SETTINGS['port']), user=SETTINGS['user'], password=SETTINGS['password'],
                           autocommit=True, **({'database': database} if database else {}))


def sql(statement, database=None):
    connection = connect(database)
    try:
        cursor = connection.cursor()
        cursor.execute(statement)
        return cursor.fetchall() if cursor.description else []
    finally:
        connection.close()


def grants_of(principal):
    """The lines SHOW GRANTS gives for an account or a role."""
    return [row[0] for row in sql(f'SHOW GRANTS FOR {principal}')]


def apply(kind, operation_id, values, target_name='x'):
    """Compile the dialog's draft with the provider and run the statement on the server; returns the statement."""
    operation = OPERATIONS[f'{operation_id}@{kind}']
    target = {'resource_kind': kind, 'display_name': target_name, 'display_path': [target_name], 'native': {}}
    draft = operation_draft(operation, values, confirmation=target_name)
    request = {'resource_kind': kind, 'operation_id': operation_id, 'target_resource': target, 'draft': draft}
    assert ADMINISTRATION.validate(request)['errors'] == []
    statements = ADMINISTRATION._compile(request)['statements']
    assert len(statements) == 1
    sql(statements[0]['source'])
    return statements[0]['source']


@pytest.fixture(scope='module', autouse=True)
def world():
    sql(f'CREATE DATABASE `{DATABASE}`')
    sql('CREATE TABLE orders(id INT PRIMARY KEY, total INT)', DATABASE)
    sql('CREATE FUNCTION fn() RETURNS INT DETERMINISTIC RETURN 1', DATABASE)
    sql('CREATE PROCEDURE pr() BEGIN END', DATABASE)
    sql(f"CREATE USER '{USER}'@'localhost' IDENTIFIED BY 'x'")
    sql(f"CREATE USER '{OTHER}'@'localhost' IDENTIFIED BY 'x'")
    sql(f'CREATE ROLE `{ROLE}`')
    try:
        yield
    finally:
        sql(f'DROP DATABASE IF EXISTS `{DATABASE}`')
        sql(f"DROP USER IF EXISTS '{USER}'@'localhost'")
        sql(f"DROP USER IF EXISTS '{OTHER}'@'localhost'")
        sql(f'DROP ROLE IF EXISTS `{ROLE}`')


def test_a_privilege_granted_on_a_table_with_the_grant_option_and_then_revoked():
    who = f'{USER}@localhost'
    source = apply('privilege', 'grant', {'principal': who, 'object_type': 'TABLE', 'object_name': f'{DATABASE}.orders',
                                          'privileges': ['SELECT', 'UPDATE'], 'grant_option': True})
    assert source.startswith('GRANT SELECT, UPDATE ON ') and source.endswith('WITH GRANT OPTION')
    held = ' '.join(grants_of(f"'{USER}'@'localhost'"))
    assert 'SELECT, UPDATE' in held and f'`{DATABASE}`.`orders`' in held and 'WITH GRANT OPTION' in held
    apply('privilege', 'revoke', {'principal': who, 'object_type': 'TABLE', 'object_name': f'{DATABASE}.orders',
                                  'privileges': ['SELECT', 'UPDATE']}, target_name=who)
    left = [line for line in grants_of(f"'{USER}'@'localhost'") if f'`{DATABASE}`.`orders`' in line]
    # The server keeps the grant option when only the privileges are revoked: a line of USAGE with grant option remains.
    assert left and all(line.startswith('GRANT USAGE ON') and 'WITH GRANT OPTION' in line for line in left)
    apply('privilege', 'revoke', {'principal': who, 'object_type': 'TABLE', 'object_name': f'{DATABASE}.orders',
                                  'privileges': ['GRANT OPTION']}, target_name=who)
    assert not [line for line in grants_of(f"'{USER}'@'localhost'") if f'`{DATABASE}`.`orders`' in line]


def test_privileges_on_a_database_go_to_a_role_and_not_to_a_user_of_the_same_name():
    apply('privilege', 'grant', {'principal': ROLE, 'principal_kind': 'ROLE', 'object_type': 'DATABASE', 'object_name': DATABASE,
                                 'privileges': ['SELECT', 'INSERT']})
    assert any(f'`{DATABASE}`.*' in line and 'SELECT, INSERT' in line for line in grants_of(f'`{ROLE}`'))
    apply('privilege', 'revoke', {'principal': ROLE, 'principal_kind': 'ROLE', 'object_type': 'DATABASE', 'object_name': DATABASE,
                                  'privileges': ['SELECT', 'INSERT']})
    assert not any(f'`{DATABASE}`.*' in line for line in grants_of(f'`{ROLE}`'))


def test_a_function_and_a_procedure_can_be_granted_execute():
    who = f'{OTHER}@localhost'
    apply('privilege', 'grant', {'principal': who, 'object_type': 'FUNCTION', 'object_name': f'{DATABASE}.fn', 'privileges': ['EXECUTE']})
    apply('privilege', 'grant', {'principal': who, 'object_type': 'PROCEDURE', 'object_name': f'{DATABASE}.pr', 'privileges': ['EXECUTE']})
    held = ' '.join(grants_of(f"'{OTHER}'@'localhost'"))
    assert f'ON FUNCTION `{DATABASE}`.`fn`' in held and f'ON PROCEDURE `{DATABASE}`.`pr`' in held
    apply('privilege', 'revoke', {'principal': who, 'object_type': 'FUNCTION', 'object_name': f'{DATABASE}.fn', 'privileges': ['EXECUTE']})
    assert f'ON FUNCTION `{DATABASE}`.`fn`' not in ' '.join(grants_of(f"'{OTHER}'@'localhost'"))


def test_every_privilege_the_dialog_offers_is_a_privilege_the_server_accepts_at_global_scope():
    offered = [option['value'] for option in next(f for f in OPERATIONS['grant@privilege']['fields'] if f['field_id'] == 'privileges')['options']]
    assert 'SELECT' in offered and 'BINLOG ADMIN' in offered and len(offered) > 30
    who = f'{OTHER}@localhost'
    refused = []
    for name in offered:
        if name == 'ALL PRIVILEGES':
            continue                                   # a shorthand for all of them, tested in the next case
        try:
            apply('privilege', 'grant', {'principal': who, 'object_type': 'GLOBAL', 'object_name': '*', 'privileges': [name]})
            apply('privilege', 'revoke', {'principal': who, 'object_type': 'GLOBAL', 'object_name': '*', 'privileges': [name]}, target_name=who)
        except mariadb.Error as error:
            refused.append((name, str(error)[:80]))
    assert refused == []
    held = ' '.join(grants_of(f"'{OTHER}'@'localhost'"))
    assert 'ON *.*' not in held.replace('USAGE ON *.*', '')          # nothing global is left behind


def test_all_privileges_on_a_database_and_revoking_it_leaves_usage_only():
    who = f'{OTHER}@localhost'
    apply('privilege', 'grant', {'principal': who, 'object_type': 'DATABASE', 'object_name': DATABASE, 'privileges': ['ALL PRIVILEGES']})
    assert any(f'`{DATABASE}`.*' in line and 'ALL PRIVILEGES' in line for line in grants_of(f"'{OTHER}'@'localhost'"))
    apply('privilege', 'revoke', {'principal': who, 'object_type': 'DATABASE', 'object_name': DATABASE, 'privileges': ['ALL PRIVILEGES']})
    assert not any(f'`{DATABASE}`.*' in line for line in grants_of(f"'{OTHER}'@'localhost'"))


def members():
    # The creating account holds the role with the admin option; only the members this test adds are of interest.
    return sql(f"SELECT user, host, admin_option FROM mysql.roles_mapping WHERE role = '{ROLE}' AND user <> '{SETTINGS['user']}'")


def test_a_role_is_granted_to_a_user_with_and_without_the_admin_option_and_revoked():
    apply('role', 'grant', {'member': f'{USER}@localhost', 'admin_option': True}, target_name=ROLE)
    assert [(u, h, a) for u, h, a in members()] == [(USER, 'localhost', 'Y')]
    apply('role', 'revoke', {'member': f'{USER}@localhost', 'admin_option_only': True}, target_name=ROLE)
    assert [(u, h, a) for u, h, a in members()] == [(USER, 'localhost', 'N')]               # still a member, no delegation
    apply('role', 'revoke', {'member': f'{USER}@localhost'}, target_name=ROLE)
    assert members() == []


def test_a_role_can_be_granted_to_another_role():
    other_role = f'pr2_{UNIQUE}'
    sql(f'CREATE ROLE `{other_role}`')
    try:
        apply('role', 'grant', {'member': other_role, 'member_kind': 'ROLE'}, target_name=ROLE)
        assert [(u, h) for u, h, _a in members()] == [(other_role, '')]                     # a role has no host
        apply('role', 'revoke', {'member': other_role, 'member_kind': 'ROLE'}, target_name=ROLE)
        assert members() == []
    finally:
        sql(f'DROP ROLE IF EXISTS `{other_role}`')


def test_the_dialog_cannot_smuggle_a_second_statement_or_an_empty_grant():
    from pgadmin.cdeadmin.sdk import RelationalClientError
    operation = OPERATIONS['grant@privilege']
    target = {'resource_kind': 'privilege', 'display_name': 'x', 'display_path': ['x'], 'native': {}}
    for privileges in (['SELECT; DROP DATABASE x'], [], ['SELECT -- ']):
        draft = operation_draft(operation, {'principal': USER, 'object_type': 'DATABASE', 'object_name': DATABASE, 'privileges': privileges})
        request = {'resource_kind': 'privilege', 'operation_id': 'grant', 'target_resource': target, 'draft': draft}
        with pytest.raises(RelationalClientError):
            ADMINISTRATION._compile(request)
    hostile = operation_draft(operation, {'principal': "a' OR '1'='1", 'object_type': 'DATABASE', 'object_name': DATABASE, 'privileges': ['SELECT']})
    source = ADMINISTRATION._compile({'resource_kind': 'privilege', 'operation_id': 'grant', 'target_resource': target,
                                      'draft': hostile})['statements'][0]['source']
    assert "'a'' OR ''1''=''1'" in source                       # quoted as one account name, not read as SQL
