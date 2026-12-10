/////////////////////////////////////////////////////////////
// The three connected frameworks as the application opens them: each module's surface restored with the host, then rendered.
/////////////////////////////////////////////////////////////
import React from 'react';
import {render, screen, waitFor} from '@testing-library/react';
import {
  DiagnosticsService, FederatedSearchService, PlatformEventService, RelationshipGraphService, TaskExecutionService,
} from 'sources/cdeadmin_ui/platform';
import {replicationModuleDefinition} from 'sources/cdeadmin_ui/modules/replication/module';
import {ReplicationService} from 'sources/cdeadmin_ui/modules/replication/ReplicationService';
import {cdcModuleDefinition} from 'sources/cdeadmin_ui/modules/cdc/module';
import {CDCService} from 'sources/cdeadmin_ui/modules/cdc/CDCService';
import {schemaCompareModuleDefinition} from 'sources/cdeadmin_ui/modules/schema_compare/module';
import {SchemaCompareService} from 'sources/cdeadmin_ui/modules/schema_compare';
import {HostFrameworks} from 'sources/cdeadmin_ui/modules/data_developer/frameworks/hostFrameworks';
import {createToolDescriptor} from 'sources/cdeadmin_ui/workspace/ToolDescriptor';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/editors/SQLConnections', () => {
  const entries = [{serverId: 1, label: 'Main'}, {serverId: 2, label: 'Other'}];
  return {...jest.requireActual('sources/cdeadmin_ui/editors/SQLConnections'), useSQLConnections: () => ({entries})};
});

const services = () => ({tasks: new TaskExecutionService(), relationships: new RelationshipGraphService(),
  search: new FederatedSearchService(), events: new PlatformEventService(), diagnostics: new DiagnosticsService(), projectAssets: {}});

const host = () => new HostFrameworks({post: jest.fn(async (url, body) => ({data: {data: body.connections.map((c) => (
  {sid: c.sid, database_target_id: null, label: c.label, engine: 'postgresql'}))}}))});

async function open(definition, service, surfaceIndex, extra={}) {
  const hosted = host();
  const module = definition({resolve: async () => service});
  const surface = module.contributions.surfaces[surfaceIndex];
  const kind = surface.id;
  // The descriptor the application really builds: the restore reference defaults to the tab's id.
  const element = await surface.restore(createToolDescriptor({toolInstanceId: `module-${kind}`, toolKind: kind, ...extra}),
    {hostFrameworks: hosted, currentUser: {permissions: ['replication.view']}, commands: {execute: jest.fn()}, services: {}});
  const Themed = withTheme(() => element);
  const view = render(<Themed />);
  return {view, hosted};
}

describe('Framework surfaces as the application opens them', () => {
  it('Replication keeps one "connected databases" session, not dirty, and leaves a named session alone', async () => {
    const service = new ReplicationService(services());
    await open(replicationModuleDefinition, service, 0);
    await waitFor(() => expect(service.get('replication:connected').content.savedTopologies).toHaveLength(2));
    await open(replicationModuleDefinition, service, 0);
    expect(service.list().map((item) => item.id)).toEqual(['replication:connected']);
    expect(service.get('replication:connected').dirty).toBe(false);
    expect(await screen.findAllByLabelText('Topology')).not.toHaveLength(0);

    const named = service.create({}).id;
    await open(replicationModuleDefinition, service, 0, {restoreRef: named});
    expect(service.get(named).content.savedTopologies).toHaveLength(0);
  });

  it('CDC opens and registers the host adapter for the connected engines', async () => {
    const service = new CDCService(services());
    await open(cdcModuleDefinition, service, 0);
    await waitFor(() => expect(service.adapters.list()).toEqual(['postgresql']));
  });

  it('Schema Comparison opens and registers the host adapter for the connected engines', async () => {
    const service = new SchemaCompareService(services());
    await open(schemaCompareModuleDefinition, service, 0);
    await waitFor(() => expect(service.adapters.list()).toEqual(['postgresql']));
  });
});
