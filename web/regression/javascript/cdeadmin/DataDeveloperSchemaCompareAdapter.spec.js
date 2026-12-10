/////////////////////////////////////////////////////////////
// The Schema Comparison adapter over the host, driving the real comparison service.
/////////////////////////////////////////////////////////////
import {
  DiagnosticsService, FederatedSearchService, PlatformEventService,
  RelationshipGraphService, TaskExecutionService,
} from 'sources/cdeadmin_ui/platform';
import {SchemaCompareService} from 'sources/cdeadmin_ui/modules/schema_compare';
import {HostFrameworks, resourceOf} from 'sources/cdeadmin_ui/modules/data_developer/frameworks/hostFrameworks';

const table = (id, name, columns, extra={}) => ({id, kind: 'table', qualifiedName: name, displayName: name, parentId: null, nativeId: null,
  normalized: {columns}, native: {path: [name], ddl: `CREATE TABLE ${name} (\n  a int\n)`}, dependencies: [], children: [], comment: '', ...extra});

const captures = {
  1: {engine: 'sqlite', objects: [table('l1', 'kept', ['a']), table('l2', 'added', ['a'])]},
  2: {engine: 'sqlite', objects: [table('r1', 'kept', ['a'])]},
};

function api() {
  const calls = [];
  return {calls, post: jest.fn(async (url, body) => {
    calls.push([url, body]);
    let data;
    if(url.endsWith('/endpoints')) data = body.connections.map((c) => ({sid: c.sid, database_target_id: c.database_target_id,
      label: c.label, engine: captures[c.sid].engine}));
    else if(url.endsWith('/capture')) {
      const found = captures[body.side.sid];
      data = {supportState: 'supported_via_cdeadmin', providerVersion: found.engine, warnings: [], evidence: {}, nativeDetails: {},
        value: {schema: 'cdeadmin.schema-compare.snapshot.v1', schemaVersion: 1, snapshotId: `snapshot-${body.side.sid}`,
          engine: found.engine, revision: `rev-${body.side.sid}`, objects: found.objects}};
    } else if(url.endsWith('/render')) data = {nativeStatement: `CREATE TABLE added (\n  a int\n);`, executable: true, warnings: [], nativeDetails: {}};
    else data = {unchanged: true, revision: body.revision, providerVersion: 'sqlite', engine: 'sqlite', warnings: []};
    return {data: {data}};
  })};
}

function service() {
  return new SchemaCompareService({tasks: new TaskExecutionService(), relationships: new RelationshipGraphService(),
    search: new FederatedSearchService(), events: new PlatformEventService(), diagnostics: new DiagnosticsService(),
    projectAssets: {}});
}

describe('Schema Comparison over the host', () => {
  it('captures again when a source is changed, instead of comparing the previous pair', async () => {
    const host = new HostFrameworks(api());
    const compare = service();
    const [left, right] = await host.schemaCompare(compare, [{serverId: 1, label: 'Left'}, {serverId: 2, label: 'Right'}]);
    const session = compare.create({leftRef: left.reference, rightRef: right.reference});
    expect((await compare.run(session.id)).counts.left_only).toBe(1);
    compare.configure(session.id, {rightRef: left.reference});
    const same = await compare.run(session.id);
    expect([same.counts.left_only, same.counts.identical]).toEqual([0, 2]);
  });

  it('compares two connected databases, writes a multi-line statement for review and never applies it', async () => {
    const transport = api();
    const host = new HostFrameworks(transport);
    const compare = service();
    const resources = await host.schemaCompare(compare, [{serverId: 1, label: 'Left'}, {serverId: 2, label: 'Right'}]);
    expect(resources.map((r) => [r.label, r.path, r.reference.provider])).toEqual([['Left', 'sqlite', 'sqlite'], ['Right', 'sqlite', 'sqlite']]);
    await host.schemaCompare(compare, [{serverId: 1, label: 'Left'}]);
    expect(compare.adapters.list()).toEqual(['sqlite']);

    const session = compare.create({leftRef: resources[0].reference, rightRef: resources[1].reference});
    const result = await compare.run(session.id);
    expect(result.counts.left_only).toBe(1);
    const plan = await compare.generatePlan(session.id, {targetRef: resources[1].reference});
    expect(plan.operations.map((o) => [o.action, o.qualifiedName])).toEqual([['create', 'added']]);
    expect(plan.operations[0].nativeStatement).toContain('\n');
    const render = transport.calls.find(([url]) => url.endsWith('/render'))[1];
    expect(render).toMatchObject({engine: 'sqlite', sourceEngine: 'sqlite', parentInTarget: false});

    const validation = await compare.validatePlan(session.id);
    expect(validation.valid).toBe(true);
    expect(validation.fullyMaterialized).toBe(true);
    expect(validation.applyReady).toBe(false);
    await expect(compare.applyPlan(session.id)).rejects.toThrow('must pass validation');
    // No credential travels: a side is a server number and a database.
    expect(JSON.stringify(transport.calls)).not.toMatch(/password|secret|token/i);
  });

  it('reports the host refusal in its own words', async () => {
    const host = new HostFrameworks({post: jest.fn(async () => { throw {response: {data: {errormsg: 'Not your server.'}}}; })});
    await expect(host.schemaCompare(service(), [{serverId: 3, label: 'x'}])).rejects.toThrow('Not your server.');
    expect(resourceOf({sid: 3, label: 'x', engine: 'mysql', database_target_id: 't'}).reference.canonical).toBe('database:3:t');
  });
});
