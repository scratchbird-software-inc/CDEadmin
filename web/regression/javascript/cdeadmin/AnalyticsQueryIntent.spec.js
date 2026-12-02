import {
  connectionFor, datasourceName, intentFromPayload, postIntent, presetDatasource, serverIdFromEndpointUrl, takePendingIntent,
  QUERY_INTENT_EVENT,
} from 'sources/cdeadmin_ui/modules/bi_jobs/queryIntent';

const JOB = {job_id: 'j1', connections: [{connection_ref: '18:main', server_id: 18}],
  datasources: [{name: 'orders'}]};

describe('a query datasource from the table menu or the SQL Editor', () => {
  it('reads the intent of a table and of SQL, and nothing else', () => {
    expect(intentFromPayload({design_shortcut: 'query_datasource_from_table', schema: 'public', table: 'orders', endpointId: 18}))
      .toEqual({kind: 'table', relation: ['public', 'orders'], serverId: 18, title: ''});
    expect(intentFromPayload({design_shortcut: 'query_datasource_from_table', resource_id: 'table:db:public:orders', endpointId: 4}))
      .toMatchObject({relation: ['public', 'orders']});
    expect(intentFromPayload({design_shortcut: 'query_datasource_from_sql', sql: ' SELECT 1 ', endpointId: 2}))
      .toEqual({kind: 'sql', sql: 'SELECT 1', serverId: 2, title: ''});
    expect(intentFromPayload({design_shortcut: 'query_datasource_from_table'})).toBeNull();
    expect(intentFromPayload(null)).toBeNull();
  });

  it('keeps an intent until the surface opens, and tells a surface that is already open', () => {
    const seen = [];
    const listener = (event) => seen.push(event.detail);
    window.addEventListener(QUERY_INTENT_EVENT, listener);
    try {
      expect(postIntent({design_shortcut: 'query_datasource_from_sql', sql: 'SELECT 1', endpointId: 3})).toBe(true);
      expect(seen).toHaveLength(1);
      expect(takePendingIntent()).toMatchObject({kind: 'sql', sql: 'SELECT 1'});
      expect(takePendingIntent()).toBeNull();
      expect(postIntent({design_shortcut: 'other'})).toBe(false);
    } finally {
      window.removeEventListener(QUERY_INTENT_EVENT, listener);
    }
  });

  it('names the datasource after the table and never reuses a name of the job', () => {
    const intent = {kind: 'table', relation: ['public', 'Orders'], serverId: 18};
    expect(datasourceName(intent, ['orders'])).toBe('orders_2');
    expect(datasourceName({kind: 'sql', sql: 'SELECT 1'}, [])).toBe('query');
  });

  it('presets a structured query for a table, and for SQL the parser read without loss; otherwise the SQL stays text', () => {
    const table = presetDatasource({kind: 'table', relation: ['public', 'orders'], serverId: 18}, JOB);
    expect(table).toMatchObject({name: 'orders_2', connection_ref: '18:main', run: 'remote',
      object: {kind: 'query', model: {query: {selects: [{from: {source: {relation: ['public', 'orders']}}}]}}}});
    const model = {query: {selects: [{from: {source: {relation: ['t']}}}]}};
    expect(presetDatasource({kind: 'sql', sql: 'SELECT * FROM t', serverId: 18}, JOB, {fidelity: 'exact', model}).object)
      .toMatchObject({kind: 'query', model});
    const lossy = presetDatasource({kind: 'sql', sql: 'SELECT foo(x) FROM t', serverId: 18}, JOB, {fidelity: 'none', model: null});
    expect(lossy.object).toMatchObject({kind: 'query', sql: 'SELECT foo(x) FROM t'});
    expect(lossy.object).not.toHaveProperty('model');
    expect(presetDatasource({kind: 'sql', sql: 'SELECT 1', serverId: 99}, JOB).connection_ref).toBe('');
    expect(connectionFor(JOB, {serverId: 99})).toBeNull();
  });

  it('reads the server of a workspace URL', () => {
    expect(serverIdFromEndpointUrl('/browser/server/cde_workspace/1/18')).toBe(18);
    expect(serverIdFromEndpointUrl('/browser/server/cde_workspace/1/18?database_target_id=x')).toBe(18);
    expect(serverIdFromEndpointUrl('')).toBe(0);
  });
});
