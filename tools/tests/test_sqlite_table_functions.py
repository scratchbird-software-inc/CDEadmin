"""Native lazy module discovery, authorization, masking and caller ownership."""
from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock

from pgadmin.cdeadmin.providers.sqlite.provider import SQLiteProvider, _create_client, _resources
from pgadmin.cdeadmin.providers.sqlite.driver import SQLiteConnection
from pgadmin.cdeadmin.providers.sqlite.table_functions import discover, inventory
from pgadmin.cdeadmin.providers.native_editor import metadata
from pgadmin.cdeadmin.workspace.firebird_catalog_export import build_export
from pgadmin.cdeadmin.workspace.firebird_catalog_import import read_catalog


def test_lazy_native_modules_include_hidden_arguments_without_running_wrapped_pragmas(tmp_path):
    connection = sqlite3.connect(tmp_path / 'native.sqlite', factory=SQLiteConnection)
    calls = []; pragmas = []
    try:
        connection.execute('CREATE TABLE owned(id INTEGER PRIMARY KEY,body TEXT)')
        connection.execute("INSERT INTO owned VALUES(1,'committed')"); connection.commit()
        source_id = connection.execute('SELECT sqlite_source_id()').fetchone()[0]
        initial = {row[0] for row in connection.execute('PRAGMA module_list')}
        # SQLite 3.35.0 and 3.45.1 list the JSON table functions in the module
        # list from the start; the lazy registration this test pins is the
        # 3.53.0 reference runtime's (observed on all three tracked runtimes).
        if sqlite3.sqlite_version_info >= (3, 53, 0):
            assert 'json_each' not in initial
        connection.create_function('sqlite_version', 0, lambda: calls.append('version') or 'poisoned')
        connection.create_function('sqlite_source_id', 0, lambda: calls.append('source') or 'poisoned')
        connection.execute('BEGIN'); connection.execute("INSERT INTO owned VALUES(2,'pending')")
        connection.execute('SAVEPOINT retained'); connection.execute('PRAGMA defer_foreign_keys=ON')
        def policy(action, first, second, *_args):
            if action == sqlite3.SQLITE_PRAGMA: pragmas.append((first, second))
            return sqlite3.SQLITE_OK
        connection.set_authorizer(policy)
        resources = _resources(connection, {})
        functions = {row['native']['name']: row for row in resources if row['native'].get('function_type') == 'table'}
        # The jsonb_* table functions are in newer runtimes only (3.45.1 has the
        # jsonb scalar functions but not jsonb_each/jsonb_tree); ask the runtime.
        with closing(sqlite3.connect(':memory:')) as probe:
            try:
                probe.execute("SELECT * FROM jsonb_each(jsonb('{}'))")
                jsonb_tables = ('jsonb_each', 'jsonb_tree')
            except sqlite3.Error:
                jsonb_tables = ()
        for name in ('json_each', 'json_tree', *jsonb_tables,
                     'pragma_table_info', 'pragma_table_xinfo'):
            assert name in functions, name
            observation = functions[name]['native']['table_function_observation']
            assert observation['available'] and observation['observation_complete'], observation
        # carray, dbstat and sqlite_dbpage exist only when the build provides
        # them. Read that from a plain connection's module list, independently
        # of the provider: a listed module must be discovered, a missing one
        # not. Neither source decides alone: 3.53.0 registers some modules lazily
        # (carray is absent from the module list until used but its compile option
        # is set), and the 3.35.0 build lists sqlite_dbpage without ENABLE_DBPAGE_VTAB.
        with closing(sqlite3.connect(':memory:')) as probe:
            modules = {row[0] for row in probe.execute('PRAGMA module_list')}
            options = {row[0] for row in probe.execute('PRAGMA compile_options')}
        for name, option in (('carray', 'ENABLE_CARRAY'), ('dbstat', 'ENABLE_DBSTAT_VTAB'),
                             ('sqlite_dbpage', 'ENABLE_DBPAGE_VTAB')):
            assert (name in functions) == (name in modules or option in options), (name, option)
            if name in functions:
                observation = functions[name]['native']['table_function_observation']
                assert observation['available'] and observation['observation_complete'], observation
        columns = functions['json_each']['native']['table_function_observation']['scopes'][0]['columns']
        assert [row['name'] for row in columns if row['hidden']] == ['json', 'root']
        assert not any(name in {'wal_checkpoint', 'optimize', 'incremental_vacuum', 'integrity_check'} for name, _value in pragmas)
        assert not calls and connection._cdeadmin_authorizer is policy
        root = next(row for row in resources if row['resource_kind'] == 'database')
        assert root['native']['sqlite_source_id'] == source_id and root['native']['sqlite_runtime_version'] == sqlite3.sqlite_version
        assert connection.in_transaction and connection.execute('PRAGMA defer_foreign_keys').fetchone() == (1,)
        connection.execute('ROLLBACK TO retained')
        assert connection.execute('SELECT count(*) FROM owned').fetchone() == (2,)
        connection.rollback()
        assert connection.execute('SELECT count(*) FROM owned').fetchone() == (1,)
        restored = read_catalog(json.dumps(build_export(resources, endpoint_id='endpoint', target_id='file',
            generation='native', include_system=True, engine='sqlite')['snapshot']), engine='sqlite')
        assert any(row['native'].get('name') == 'json_each' and row['native'].get('function_type') == 'table'
                   for row in restored['rows'].values())
    finally: connection.close()


def test_real_relation_masking_and_schema_priority_do_not_invent_function_columns(tmp_path):
    connection = sqlite3.connect(tmp_path / 'main.sqlite', factory=SQLiteConnection)
    try:
        connection.execute('CREATE TEMP TABLE json_each(owned_temp TEXT)')
        connection.execute('CREATE TABLE json_tree(owned_main TEXT)')
        connection.execute('ATTACH DATABASE ? AS other', (str(tmp_path / 'other.sqlite'),))
        connection.execute('CREATE TABLE other.pragma_table_info(owned_attached TEXT)')
        observed = metadata(connection, 'sqlite')
        assert observed['context']['search_path'] == ['temp', 'main', 'other']
        functions = {tuple(row['display_path']) for row in observed['resources'] if row.get('table_valued')}
        for name in ('json_each', 'json_tree', 'pragma_table_info'):
            assert (name,) not in functions
        assert ('main', 'json_each') in functions and ('temp', 'json_each') not in functions
        assert ('temp', 'json_tree') in functions and ('main', 'json_tree') not in functions
        assert ('main', 'pragma_table_info') in functions and ('other', 'pragma_table_info') not in functions
        for source in ("SELECT * FROM json_each('{}')", "SELECT * FROM json_tree('{}')", "SELECT * FROM pragma_table_info('owned')"):
            try: connection.execute(source)
            except sqlite3.OperationalError: pass
            else: raise AssertionError('Native ordinary relation did not mask a table-function invocation')
        assert connection.execute("SELECT key FROM main.json_each('{\"snow\":7}')").fetchall() == [('snow',)]
    finally: connection.close()


def test_native_table_function_physical_aliases_are_observed_and_hidden_from_star(tmp_path):
    connection=sqlite3.connect(tmp_path/'aliases.sqlite',factory=SQLiteConnection)
    try:
        connection.execute('CREATE TABLE pending(value)');connection.execute('INSERT INTO pending VALUES(42)')
        connection.execute('SAVEPOINT caller');calls=[]
        connection.create_function('sqlite_version',0,lambda:calls.append('version') or 'poisoned')
        observed=discover(connection.cursor(),['main'],set())
        assert len(observed)==len(inventory())
        for function in observed:
            scope=function['scopes'][0]
            physical={row['name'] for row in scope['rowid_observations'] if row['available']}
            declared={row['name'].lower() for row in scope['columns']}
            assert physical | (declared & {'rowid','_rowid_','oid'})=={'rowid','_rowid_','oid'}
            assert not physical & declared
            if function['name']=='pragma_foreign_key_check':assert 'rowid' not in physical
        symbols=metadata(connection,'sqlite')['resources']
        aliases=[row for row in symbols if row['display_path'][:-1]==['main','json_each'] and row['display_name'] in {'rowid','_rowid_','oid'}]
        assert len(aliases)==3 and all(row['hidden_from_star'] and row['detail'].startswith('INTEGER;') for row in aliases)
        assert not calls and connection.in_transaction
        connection.execute('ROLLBACK TO caller')
        assert connection.execute('SELECT * FROM pending').fetchall()==[(42,)]
    finally:connection.close()


def test_native_rowid_denial_keeps_visible_function_columns_and_partial_evidence(tmp_path):
    connection=sqlite3.connect(tmp_path/'denied-rowid.sqlite',factory=SQLiteConnection)
    reads=[]
    def policy(action,name,column,*_):
        if action==sqlite3.SQLITE_READ and name=='json_each':
            reads.append(column)
            if str(column).upper()=='ROWID':return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    try:
        connection.set_authorizer(policy)
        observed=discover(connection.cursor(),['main'],set())
        native=next(row for row in observed if row['name']=='json_each')
        assert native['available'] and not native['observation_complete']
        assert all(not row['available'] and row['native_error_code']==sqlite3.SQLITE_AUTH for row in native['scopes'][0]['rowid_observations'])
        symbols=metadata(connection,'sqlite')['resources']
        names={row['display_name'] for row in symbols if row['resource_kind']=='column' and row['display_path'][:-1]==['main','json_each']}
        assert {'key','value'}<=names and not names & {'rowid','_rowid_','oid'}
        assert reads and connection._cdeadmin_authorizer is policy
    finally:connection.close()


def test_denied_table_function_observation_is_retained_and_marks_catalog_incomplete(tmp_path):
    path = tmp_path / 'denied.sqlite'
    with closing(sqlite3.connect(path)) as seed: seed.execute('CREATE TABLE owned(id INTEGER)')
    provider = SQLiteProvider(SimpleNamespace(), SimpleNamespace(require=Mock()), _create_client())
    connect = provider.client._connect
    def policy(action, first, second, *_args):
        return sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_PRAGMA and first == 'table_xinfo' and str(second).strip('"') == 'json_each' else sqlite3.SQLITE_OK
    def guarded(payload):
        connection = connect(payload); connection.set_authorizer(policy); return connection
    provider.client._connect = guarded
    try:
        result = provider.capture_catalog({'database': str(path), 'filesystem_root': str(tmp_path)}, include_system=True)
        denied = next(row for row in result['resources'] if row['native'].get('name') == 'json_each' and row['native'].get('function_type') == 'table')
        observation = denied['native']['table_function_observation']
        assert not observation['observation_complete'] and not observation['available']
        assert observation['scopes'][0]['native_error_code'] == sqlite3.SQLITE_AUTH
        assert result['complete'] is False
        root = next(row for row in result['resources'] if row['resource_kind'] == 'database')
        assert any(denied['resource_id'] in item.get('unavailable_resource_ids', []) for item in root['native']['catalog_observations'])
        assert any(row['display_name'] == 'owned' for row in result['resources'])
    finally: provider.close()


def test_module_inventory_uses_native_pragma_when_a_user_table_masks_its_wrapper():
    connection = sqlite3.connect(':memory:')
    try:
        connection.execute('CREATE TABLE pragma_module_list(name TEXT)')
        connection.execute("INSERT INTO pragma_module_list VALUES('forged_loaded_module')")
        resources = _resources(connection, {})
        modules = {row['display_name'] for row in resources if row['resource_kind'] == 'extension'}
        assert 'forged_loaded_module' not in modules and 'fts5' in modules
        assert 'json_each' in inventory()
    finally: connection.close()
