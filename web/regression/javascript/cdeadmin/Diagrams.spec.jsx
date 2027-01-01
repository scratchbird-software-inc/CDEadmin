/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Diagrams tool (owner direction 2026-11-06): named diagrams with default
// settings, crow's foot by default, stored as SBN workspace project assets.
import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {
  DIAGRAM_SCHEMA, createDiagram, isDiagramAsset, listDiagrams, newDiagramAsset,
} from 'sources/cdeadmin_ui/integrations/ddn/diagrams';
import {
  DiagramsNavigator, requestDiagramCreate,
} from 'sources/cdeadmin_ui/integrations/ddn/DiagramsNavigator';
import {ddnModuleDefinition} from 'sources/cdeadmin_ui/integrations/ddn/module';

// The panel the activity renders makes its own project client.
const mockActivityClient = {listProjects: jest.fn().mockResolvedValue([]), project: jest.fn()};
jest.mock('sources/cdeadmin_ui/projects/ProjectAssetClient', () => ({
  ProjectAssetClient: function ProjectAssetClient() { return mockActivityClient; },
}));

// The host lists the types and writes the first text (workspace/new_diagram.py, tools/tests/test_new_diagram.py).
const mockTypes = [
  {id: 'erd.crowfoot@1', label: 'Crow’s-foot ERD', method: 'SBN', kind: 'ERD', catalog: true},
  {id: 'kano.model@1', label: 'Kano model', method: 'SBN', kind: 'Board', catalog: false},
  {id: 'uml.class@1', label: 'Class diagram', method: 'UML', kind: 'Structure', catalog: false},
];
const mockSnapshot = {format: 'ddn-source-workspace@1', entry: 'diagram.sbnd', view: 'diagram', files: {'diagram.sbnd': 'text'}};
const mockHost = {diagramTypes: jest.fn(async () => mockTypes), newDiagram: jest.fn(async () => mockSnapshot)};
jest.mock('sources/cdeadmin_ui/integrations/ddn/sharedDesignLibrary', () => ({
  ...jest.requireActual('sources/cdeadmin_ui/integrations/ddn/sharedDesignLibrary'),
  DesignStoreClient: function DesignStoreClient() { return mockHost; },
}));

const owned = {project_id: 'models', name: 'Models', access: 'owner'};
const viewed = {project_id: 'shared', name: 'Shared', access: 'viewer'};
const diagram = (id, name, notation='erd.crowfoot@1') => ({asset_id: id, name,
  asset_type: 'ddn-workspace', version: 1, access: 'owner', editor_capable: true,
  metadata: {diagram: {schema: DIAGRAM_SCHEMA, notation}}});
const dashboardDraft = {asset_id: 'draft', name: 'MySQL server dashboard draft',
  asset_type: 'ddn-workspace', version: 2, metadata: {}};

function fakeClient(states) {
  const client = {
    listProjects: jest.fn(async () => Object.values(states).map((state) => state.project)),
    project: jest.fn(async (id) => ({...states[id].project, assets: states[id].assets})),
    createProject: jest.fn(async (id, request) => {
      states[id] = {project: {project_id: id, name: request.name, access: 'owner'}, assets: []};
      return states[id].project;
    }),
    saveAsset: jest.fn(async (projectId, assetId, payload) => {
      states[projectId].assets.push({...diagram(assetId, payload.assetRef.displayName,
        payload.metadata.diagram.notation)});
      return {assetRef: {...payload.assetRef, assetVersion: 1}};
    }),
  };
  return client;
}

describe('Diagrams tool', () => {
  it('names the asset and stores the text of the host', () => {
    const payload = newDiagramAsset({projectId: 'models', name: 'Order "core" model', snapshot: mockSnapshot, random: () => 'abc'});
    expect(payload.assetRef).toEqual({schemaVersion: 1, projectId: 'models',
      assetId: 'diagram-abc', assetType: 'ddn-workspace', assetVersion: 0,
      path: 'diagrams/order-core-model-abc.sbnd', displayName: 'Order "core" model'});
    expect(payload.metadata).toEqual({diagram: {schema: DIAGRAM_SCHEMA, notation: 'erd.crowfoot@1'}});
    expect(payload.snapshot).toEqual(mockSnapshot);
    expect(() => newDiagramAsset({projectId: 'models', name: '  ', snapshot: mockSnapshot})).toThrow('needs a name');
  });

  it('lists only diagrams, grouped by project, and keeps a failing project visible', async () => {
    const client = {
      listProjects: jest.fn().mockResolvedValue([owned, viewed]),
      project: jest.fn(async (id) => {
        if(id === 'shared') throw new Error('Project is unavailable');
        return {...owned, assets: [diagram('b', 'Billing'), dashboardDraft, diagram('a', 'Accounts')]};
      }),
    };
    const groups = await listDiagrams(client);
    expect(groups[0].diagrams.map((item) => item.name)).toEqual(['Accounts', 'Billing']);
    expect(groups[1]).toMatchObject({project: viewed, error: 'Project is unavailable', diagrams: []});
    expect(isDiagramAsset(dashboardDraft)).toBe(false);
  });

  it('stores nothing when the host refuses', async () => {
    const client = {saveAsset: jest.fn()};
    const refusing = {newDiagram: jest.fn().mockRejectedValue(new Error('There is no diagram type x.'))};
    await expect(createDiagram(client, refusing, {projectId: 'models', name: 'Orders', notation: 'x'})).rejects.toThrow('no diagram type');
    expect(client.saveAsset).not.toHaveBeenCalled();
  });

  it('creates a named diagram in a new project and opens it', async () => {
    const client = fakeClient({});
    const onOpenDiagram = jest.fn();
    const Component = withTheme(DiagramsNavigator);
    render(<Component client={client} host={mockHost} onOpenDiagram={onOpenDiagram} />);
    expect(await screen.findByText(/No diagrams yet/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'New diagram…'}));
    const dialog = await screen.findByRole('dialog', {name: 'New diagram'});
    expect(within(dialog).getByText('SR-F-010016')).toBeInTheDocument();
    fireEvent.change(within(dialog).getByLabelText(/Diagram name/), {target: {value: 'Orders'}});
    expect(within(dialog).getByLabelText(/Project ID/)).toHaveValue('diagrams');
    fireEvent.click(within(dialog).getByRole('button', {name: 'Create diagram'}));
    await waitFor(() => expect(onOpenDiagram).toHaveBeenCalledTimes(1));
    expect(client.createProject).toHaveBeenCalledWith('diagrams', {name: 'Diagrams'});
    const [projectId, assetId, payload] = client.saveAsset.mock.calls[0];
    expect(projectId).toBe('diagrams');
    expect(assetId).toMatch(/^diagram-[0-9a-f]{32}$/);
    expect(payload.assetRef.path).toBe(`diagrams/orders-${assetId.slice(8, 16)}.sbnd`);
    expect(payload.metadata.diagram.notation).toBe('erd.crowfoot@1');
    expect(onOpenDiagram.mock.calls[0][0]).toMatchObject({project_id: 'diagrams'});
    expect(onOpenDiagram.mock.calls[0][1]).toMatchObject({asset_id: assetId, name: 'Orders'});
    expect(await screen.findByText('Orders')).toBeInTheDocument();
  });

  it('offers every diagram type of the host, filed by method and kind', async () => {
    const client = fakeClient({models: {project: owned, assets: [diagram('a', 'Accounts')]}});
    const Component = withTheme(DiagramsNavigator);
    render(<Component client={client} host={mockHost} onOpenDiagram={jest.fn()} />);
    expect(await screen.findByText('Accounts')).toBeInTheDocument();
    expect(await screen.findByText('Crow’s-foot ERD')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'New diagram…'}));
    const dialog = await screen.findByRole('dialog', {name: 'New diagram'});
    expect(within(dialog).queryByLabelText(/Project ID/)).not.toBeInTheDocument();
    const choose = async (field, option) => {
      fireEvent.mouseDown(within(dialog).getByRole('combobox', {name: field}));
      fireEvent.click(within(await screen.findByRole('listbox')).getByRole('option', {name: option}));
    };
    expect(within(dialog).getByText(/Starts empty/)).toBeInTheDocument();
    await choose(/Kind of diagram/, 'Board');
    expect(within(dialog).getByRole('combobox', {name: /Diagram type/})).toHaveTextContent('Kano model');
    expect(within(dialog).getByText(/small example/)).toBeInTheDocument();
    await choose(/Method/, 'UML');
    expect(within(dialog).getByRole('combobox', {name: /Diagram type/})).toHaveTextContent('Class diagram');
    fireEvent.change(within(dialog).getByLabelText(/Diagram name/), {target: {value: 'Parts'}});
    fireEvent.click(within(dialog).getByRole('button', {name: 'Create diagram'}));
    await waitFor(() => expect(client.saveAsset).toHaveBeenCalled());
    expect(mockHost.newDiagram).toHaveBeenLastCalledWith({type: 'uml.class@1', title: 'Parts'});
    expect(client.saveAsset.mock.calls[0][2].metadata.diagram.notation).toBe('uml.class@1');
  });

  it('opens the create dialog when Tools > New Diagram runs before the panel exists', async () => {
    const client = fakeClient({models: {project: owned, assets: []}});
    const definition = ddnModuleDefinition();
    const command = definition.contributions.commands.find((item) => item.id === 'ddn.diagrams.new');
    expect(command.surfaces).toContain('tools');
    // Users receive permission values since 2026-11-08 (PgAdminPermissions).
    expect(command.permission).toEqual(['project.asset.edit']);
    const showActivity = jest.fn();
    command.execute({}, {showActivity});
    expect(showActivity).toHaveBeenCalledWith('activity.diagrams');
    const activity = definition.contributions.activity.find((item) => item.id === 'activity.diagrams');
    const Activity = withTheme(() => activity.render());
    render(<Activity />);
    expect(await screen.findByRole('dialog', {name: 'New diagram'})).toBeInTheDocument();
    expect(mockActivityClient.listProjects).toHaveBeenCalled();
    expect(client.listProjects).not.toHaveBeenCalled();
  });

  it('opens the dialog of a mounted panel on request', async () => {
    const client = fakeClient({models: {project: owned, assets: [diagram('a', 'Accounts')]}});
    const Component = withTheme(DiagramsNavigator);
    render(<Component client={client} host={mockHost} onOpenDiagram={jest.fn()} />);
    expect(await screen.findByText('Accounts')).toBeInTheDocument();
    act(() => requestDiagramCreate());
    const dialog = await screen.findByRole('dialog', {name: 'New diagram'});
    expect(within(dialog).getByRole('combobox', {name: /Project/})).toHaveTextContent('Models');
  });
});
