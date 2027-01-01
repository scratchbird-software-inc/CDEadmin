/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// To Diagram (owner direction 2026-11-06). The host reads the catalog and changes the diagram (tools/tests/test_diagram_edit.py);
// the browser hands it the diagram, saves what comes back and opens it.
import {
  addNodeToDiagram, diagramChoices, refreshDiagramChoices, resetDiagramChoicesForTests, setDiagramChoices,
} from 'sources/cdeadmin_ui/integrations/ddn/toDiagramMenu';
import {providerTreeContextActions} from '../../../pgadmin/browser/static/js/ProviderContextMenu';

// The menu's own listing goes through the project API.
jest.mock('sources/api_instance', () => () => ({
  get: jest.fn().mockResolvedValue({data: {data: []}}),
}));

beforeEach(() => resetDiagramChoicesForTests());

const before = {format: 'ddn-source-workspace@1', entry: 'diagram.sbnd', view: 'diagram', files: {'diagram.sbnd': 'before'}};
const after = {...before, files: {'diagram.sbnd': 'after', 'objects/sqlite-abc.sbnd': 'tables'}};

describe('To Diagram', () => {
  it('loads the diagram, saves the next version and opens it', async () => {
    const asset = {asset_id: 'diagram-abc', name: 'Shop', asset_type: 'ddn-workspace', version: 4,
      access: 'owner', editor_capable: true, metadata: {diagram: {schema: 'cdeadmin.diagram.v1',
        notation: 'erd.crowfoot@1'}}, assetRef: {schemaVersion: 1, projectId: 'models', assetId: 'diagram-abc',
        assetType: 'ddn-workspace', assetVersion: 4, path: 'diagrams/shop-abc.sbnd', displayName: 'Shop'},
      content: before};
    const client = {asset: jest.fn().mockResolvedValue(asset), listProjects: jest.fn().mockResolvedValue([]),
      saveAsset: jest.fn().mockResolvedValue({version: 5})};
    const post = jest.fn().mockResolvedValue({snapshot: after, added: 1, dropped: 0, selected: 1, warnings: []});
    const opened = jest.fn();
    window.addEventListener('cdeadmin:open-project-asset', opened);
    const result = await addNodeToDiagram({client, post, args: {
      database_target_id: 't-1', resource_id: 'customer', resource_kind: 'table',
      diagram: {project: {project_id: 'models'}, asset}}});
    window.removeEventListener('cdeadmin:open-project-asset', opened);
    expect(post).toHaveBeenCalledWith({action: 'catalog_diagram', request: {
      database_target_id: 't-1', diagram: before, resource_ids: ['customer']}});
    expect(result.added).toBe(1);
    const [projectId, assetId, payload] = client.saveAsset.mock.calls[0];
    expect([projectId, assetId]).toEqual(['models', 'diagram-abc']);
    expect(payload.assetRef.assetVersion).toBe(4);
    expect(payload.metadata).toEqual(asset.metadata);
    expect(payload.snapshot).toEqual(after);
    expect(opened).toHaveBeenCalledTimes(1);
    expect(opened.mock.calls[0][0].detail.asset).toMatchObject({asset_id: 'diagram-abc', version: 5});
  });

  it('offers the editable diagrams as a submenu of the provider menu', async () => {
    const action = {schema: 'cdeadmin.context-action.v1', command_id: 'resource.sqlite.to_diagram',
      label: 'To Diagram', handler: 'add_to_diagram', icon_key: 'tool.erd', menu_group: 'common',
      priority: 90, mutation_class: 'none', enabled: true,
      arguments: {resource_id: 'r1', database_target_id: 't-1', resource_kind: 'table'}};
    const itemData = {_type: 'cde_resource', cde_provider_id: 'org.cdeadmin.sqlite', cde_context_actions: [action]};
    const client = {listProjects: jest.fn().mockResolvedValue([]), project: jest.fn()};
    // The first opening lists while it loads; New diagram is always there.
    expect(diagramChoices()).toBeNull();
    let entry = providerTreeContextActions(itemData).find((item) => item.id === 'resource.sqlite.to_diagram');
    expect(entry.children.map((item) => [item.label, item.enabled])).toEqual([
      ['Loading diagrams…', false], ['New diagram…', true]]);
    await refreshDiagramChoices(client);
    setDiagramChoices([
      {project: {project_id: 'models', access: 'owner'}, diagrams: [{asset_id: 'a', name: 'Shop'}]},
      {project: {project_id: 'shared', access: 'viewer'}, diagrams: [{asset_id: 'b', name: 'Read only'}]},
    ]);
    entry = providerTreeContextActions(itemData).find((item) => item.id === 'resource.sqlite.to_diagram');
    expect(entry.children.map((item) => item.label)).toEqual(['Shop', 'New diagram…']);
  });
});
