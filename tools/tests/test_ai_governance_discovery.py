##########################################################################
# CDEadmin AI governance, step 5: the host's Discovery index a model may search.
##########################################################################

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
for path in (str(WEB), str(ROOT / 'tools' / 'tests')):
    if path not in sys.path:
        sys.path.insert(0, path)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance import discovery  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.results import ResultHandles  # noqa: E402
from pgadmin.cdeadmin.ai_governance.tools import TOOL_SPECS, validate_arguments  # noqa: E402
from pgadmin.cdeadmin.ai_governance.tool_loop import LOOP_COMMANDS  # noqa: E402

ROWS = [('public', 'orders', 'BASE TABLE', 'id', 'integer'), ('public', 'orders', 'BASE TABLE', 'customer_email', 'text'),
        ('public', 'order_lines', 'BASE TABLE', 'order_id', 'integer'), ('public', 'customers', 'BASE TABLE', 'name', 'text'),
        ('public', 'sales_view', 'VIEW', 'total', 'numeric')]


class Events:
    def __init__(self):
        self.rows = []

    def append(self, kind, user_id, **detail):
        self.rows.append((kind, str(user_id), detail))
        return {}

    def by_subject(self, subject, kind=None):
        return [{'payload': d['payload'], 'ref_id': d['ref_id']} for k, _u, d in self.rows
                if k == kind and d.get('subject_id') == subject]


def stored(rows=ROWS, connector='c1'):
    index = discovery.DiscoveryIndex(Events())
    index.store('proj', 1, connector, 'postgresql', rows)
    return index


def everyone(_connector):
    return True


def test_the_index_holds_names_and_types_and_search_ranks_by_name_then_columns():
    index = stored()
    found = index.search('proj', 'order', visible=everyone)
    assert [hit['name'] for hit in found['hits']] == ['order_lines', 'orders']        # a name match outranks a column match
    assert found['hits'][1]['columns'] == ['id', 'customer_email']
    assert [hit['name'] for hit in index.search('proj', 'email', visible=everyone)['hits']] == ['orders']
    assert index.search('proj', 'nothing-like-it', visible=everyone)['hits'] == []
    assert [hit['kind'] for hit in index.search('proj', 'sales', visible=everyone)['hits']] == ['view']
    with pytest.raises(GovernanceError, match='some text'):
        index.search('proj', '  !! ', visible=everyone)


def test_only_connectors_the_person_may_use_are_searched_or_described_and_the_two_refusals_look_alike():
    index = stored()
    index.store('proj', 1, 'secret', 'postgresql', [('s', 'payroll', 'BASE TABLE', 'salary', 'numeric')])
    mine = lambda connector: connector == 'c1'  # noqa: E731
    assert [hit['name'] for hit in index.search('proj', 'payroll salary', visible=mine)['hits']] == []
    assert index.describe('proj', 'c1', 'orders', visible=mine)['columns'][0] == {'name': 'id', 'type': 'integer'}
    with pytest.raises(GovernanceError) as hidden:
        index.describe('proj', 'secret', 'payroll', visible=mine)
    with pytest.raises(GovernanceError) as absent:
        index.describe('proj', 'c1', 'payroll', visible=mine)
    assert str(hidden.value).replace('payroll', 'x') == str(absent.value).replace('payroll', 'x')


def test_the_latest_refresh_wins_and_another_project_has_its_own_index():
    index = stored()
    index.store('proj', 1, 'c1', 'postgresql', [('public', 'invoices', 'BASE TABLE', 'id', 'integer')])
    assert [hit['name'] for hit in index.search('proj', 'orders invoices', visible=everyone)['hits']] == ['invoices']
    assert index.search('elsewhere', 'invoices', visible=everyone)['hits'] == []
    assert index.status('proj') == [{'connectorId': 'c1', 'dialectId': 'postgresql', 'tables': 1, 'truncated': False}]


def test_describe_needs_the_schema_when_two_tables_share_a_name_and_limits_mark_the_index_truncated(monkeypatch):
    index = stored([('a', 't', 'BASE TABLE', 'x', 'int'), ('b', 't', 'BASE TABLE', 'y', 'int')])
    with pytest.raises(GovernanceError, match='name the schema'):
        index.describe('proj', 'c1', 't', visible=everyone)
    assert index.describe('proj', 'c1', 't', schema='b', visible=everyone)['columns'] == [{'name': 'y', 'type': 'int'}]
    monkeypatch.setattr(discovery, 'MAX_TABLES', 2)
    index.store('proj', 1, 'c2', 'postgresql', [('s', 't%d' % n, 'BASE TABLE', 'c', 'int') for n in range(3)])
    assert [item for item in index.status('proj') if item['connectorId'] == 'c2'][0]['truncated'] is True


def test_a_dialect_with_no_catalogue_statement_is_refused_and_a_bad_row_is_rejected():
    for dialect in ('postgresql', 'mariadb-sql', 'firebird-sql', 'sqlite'):
        assert 'SELECT' in discovery.catalog_sql(dialect)
    with pytest.raises(GovernanceError, match='cannot index'):
        discovery.catalog_sql('duckdb')
    with pytest.raises(GovernanceError, match='wrong shape'):
        discovery.entries_from_rows([('only', 'two')])


class Queries:
    """A query service that answers the catalogue statement with a result handle, as the real one does."""

    def __init__(self, handles, rows=ROWS, kind='read_only'):
        self.handles, self.rows, self.kind, self.compiled = handles, rows, kind, []

    def compile(self, request, context):
        self.compiled.append(request)
        return {'queryClassification': self.kind, 'connectorId': request['connectorId']}

    def execute(self, user_id, query_id, context, approval_ids=None):
        handle = self.handles.create(
            result_type='tabular', value={'columns': ['a', 'b', 'c', 'd', 'e'], 'rows': [list(r) for r in self.rows]},
            schema_summary={}, classification='INTERNAL', permitted_operations=['slice'], resource_refs=[], owner_id=user_id,
            connector_id='c1', authorization_ref='d')
        return {'kind': 'result_handle', 'resultHandle': handle}


def test_a_refresh_reads_the_catalogue_through_the_query_service_stores_it_and_revokes_the_handle():
    handles, index = ResultHandles(), discovery.DiscoveryIndex(Events())
    queries = Queries(handles)
    done = discovery.refresh(index, queries=queries, handles=handles, project='proj', user_id=1, connector_id='c1',
                             dialect_id='postgresql', environment='dev', context={'budgetPolicy': {}}, page=2)
    assert done == {'projectKey': 'proj', 'connectorId': 'c1', 'tables': 4, 'truncated': False}
    assert queries.compiled[0]['source'] == discovery.catalog_sql('postgresql') and queries.compiled[0]['requestExplain'] is False
    assert index.describe('proj', 'c1', 'orders', visible=everyone)['columns'][1]['name'] == 'customer_email'
    assert handles._handles == {}                                                     # the handle was revoked
    cut = discovery.refresh(index, queries=queries, handles=handles, project='proj', user_id=1, connector_id='c1',
                            dialect_id='postgresql', environment='dev',
                            context={'budgetPolicy': {'maxDatabaseRowsPerQuery': 5}})
    assert cut['truncated'] is True                                                   # as many rows as the limit allows


def test_a_refresh_refuses_a_statement_the_host_does_not_classify_as_a_read():
    handles, index = ResultHandles(), discovery.DiscoveryIndex(Events())
    with pytest.raises(GovernanceError, match='not classified as a read'):
        discovery.refresh(index, queries=Queries(handles, kind='mutation'), handles=handles, project='proj', user_id=1,
                          connector_id='c1', dialect_id='postgresql', environment='dev', context={})
    assert index.status('proj') == []


def test_the_discovery_tools_are_loop_commands_with_specifications_and_bounds():
    for command in ('ai.discovery.search', 'ai.discovery.describe'):
        assert command in LOOP_COMMANDS and command in TOOL_SPECS
    validate_arguments(TOOL_SPECS['ai.discovery.search']['inputSchema'], {'text': 'orders', 'limit': 5})
    for bad in ({}, {'text': 3}, {'text': 'x', 'extra': 1}, {'text': 'x', 'limit': 'many'}):
        with pytest.raises(GovernanceError):
            validate_arguments(TOOL_SPECS['ai.discovery.search']['inputSchema'], bad)
    with pytest.raises(GovernanceError):
        validate_arguments(TOOL_SPECS['ai.discovery.describe']['inputSchema'], {'connectorId': 'c'})


def test_every_catalogue_statement_names_its_five_columns_so_a_keyed_row_cannot_collapse():
    import re
    for family, sql in discovery.CATALOG_SQL.items():
        head = sql[sql.index('SELECT') + 6: sql.index(' FROM ')]
        aliases = re.findall(r'\bAS\s+(\w+)', head)
        assert aliases == ['schema_name', 'table_name', 'table_kind', 'column_name', 'data_type'], family
