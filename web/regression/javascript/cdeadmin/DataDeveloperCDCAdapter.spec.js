/////////////////////////////////////////////////////////////
// The read-only CDC adapter over the host, driving the real CDC service.
/////////////////////////////////////////////////////////////
import {
  FederatedSearchService, RelationshipGraphService, TaskExecutionService,
} from 'sources/cdeadmin_ui/platform/CoordinationServices';
import {CDCService} from 'sources/cdeadmin_ui/modules/cdc/CDCService';
import {HostFrameworks} from 'sources/cdeadmin_ui/modules/data_developer/frameworks/hostFrameworks';

const reading = {engine: 'mysql', supportState: 'supported_via_cdeadmin', providerVersion: '9.7.0', observedAt: '2026-12-10T00:00:00Z',
  mechanisms: ['binary log'], privileged: true, missing: [], position: {kind: 'binlog', value: 'bin.000001:4'}, warnings: [],
  limitations: ['Only discovery is built.'], details: {binlogFormat: 'ROW'}};

describe('CDC over the host', () => {
  it('discovers the change log of the chosen server and refuses to provision', async () => {
    const host = new HostFrameworks({post: jest.fn(async (url, body) => ({data: {data: url.endsWith('/endpoints') ?
      body.connections.map((c) => ({sid: c.sid, engine: 'mysql', label: c.label, database_target_id: null})) : reading}}))});
    const service = new CDCService({tasks: new TaskExecutionService(), relationships: new RelationshipGraphService(),
      search: new FederatedSearchService(), projectAssets: {}});
    const [resource] = await host.cdc(service, [{serverId: 1, label: 'Main'}]);
    const adapter = service.adapters.get('mysql');

    expect((await adapter.listCaptureMechanisms(resource.reference)).value).toEqual(['binary log']);
    const source = {resourceRef: resource.reference};
    expect((await adapter.validateCapturePrivileges(source)).value).toEqual({valid: true, missing: []});
    expect((await adapter.resolveStartPosition(source)).value.value).toBe('bin.000001:4');
    const refused = await adapter.provision(source);
    expect(refused.supportState).toBe('unsupported');
    expect(refused.limitations[0]).toMatch(/not built/);
  });
});
