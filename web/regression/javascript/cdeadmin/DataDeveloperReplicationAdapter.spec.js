/////////////////////////////////////////////////////////////
// The read-only replication adapter over the host, driving the real replication service.
/////////////////////////////////////////////////////////////
import {
  FederatedSearchService, RelationshipGraphService, TaskExecutionService,
} from 'sources/cdeadmin_ui/platform/CoordinationServices';
import {ReplicationService} from 'sources/cdeadmin_ui/modules/replication/ReplicationService';
import {HostFrameworks} from 'sources/cdeadmin_ui/modules/data_developer/frameworks/hostFrameworks';

const reading = {engine: 'postgresql', supportState: 'supported_via_cdeadmin', providerVersion: '18.3', observedAt: '2026-12-10T00:00:00Z',
  warnings: [], limitations: ['Read-only.'], mechanisms: ['streaming'], slots: [],
  participants: [
    {id: 'this', name: 'Main', normalizedRole: 'writer_capable', nativeRole: 'primary', nativeState: 'accepting connections',
      health: {overall: 'healthy', dimensions: {connectivity: 'healthy'}, policyAllowsUnknownCritical: true}, nativeDetails: {},
      position: {provider: 'postgresql', positionType: 'LSN', rawValue: '0/5000', comparableWithinScope: true,
        observedAt: '2026-12-10T00:00:00Z', nativeDetails: {}}},
    {id: 'standby-1', name: 'Copy', normalizedRole: 'unknown', nativeRole: 'WAL receiver', nativeState: 'state not visible',
      health: {overall: 'unknown', dimensions: {}, policyAllowsUnknownCritical: false}, position: null, nativeDetails: {}}],
  links: [{id: 'send-1', name: 'this to standby-1', sourceParticipantId: 'this', targetParticipantId: 'standby-1', mechanism: 'streaming',
    nativeState: 'state not visible', health: {overall: 'unknown', dimensions: {}, policyAllowsUnknownCritical: false}, position: null,
    checkpoint: {}, errors: [], nativeDetails: {}}],
  lagSamples: []};

const api = () => ({post: jest.fn(async (url, body) => ({data: {data: url.endsWith('/endpoints') ?
  body.connections.map((c) => ({sid: c.sid, database_target_id: null, label: c.label, engine: 'postgresql'})) : reading}}))});

describe('Replication over the host', () => {
  it('lists each connected server, reads one on refresh and leaves an unreported lag unknown', async () => {
    const transport = api();
    const tasks = new TaskExecutionService();
    const service = new ReplicationService({tasks, relationships: new RelationshipGraphService(),
      search: new FederatedSearchService(), projectAssets: {}});
    const host = new HostFrameworks(transport);
    const savedTopologies = await host.replication(service, [{serverId: 1, label: 'Main'}, {serverId: 2, label: 'Other'}]);
    expect(savedTopologies.map((item) => item.name)).toEqual(['Main', 'Other']);
    const session = service.create({content: {name: 'Connected databases', savedTopologies}});
    expect(session.state).toBe('ready');
    expect(transport.post).toHaveBeenCalledTimes(1);

    service.refresh(session.id, savedTopologies[0].id);
    await new Promise((resolve) => setTimeout(resolve, 50));
    const read = service.get(session.id);
    expect(read.error).toBe('');
    expect(read.liveTopologies[0].participants.map((item) => item.position?.rawValue ?? null)).toEqual([null, '0/5000']);    // participants are ordered by id: standby-1, this
    expect(read.liveTopologies[0].lagSamples).toEqual([]);
    expect(read.dirty).toBe(false);
    await expect(service.controlLink(session.id, savedTopologies[0].id, 'send-1', 'pause')).rejects.toThrow();
  });
});
