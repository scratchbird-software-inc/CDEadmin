/*
 * The Design & Planning module as one place (docs/DESIGN_PLANNING.md, UI_PATTERNS.md): Home first, the Design Navigator in the mockup's order with planned surfaces marked and opening a status
 * page, a model or a cube opening its designer in the work area, and the Home reading the design store. The designers themselves are tested in their own specs and mocked here.
 */
import {act, fireEvent, render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/integrations/ddn/ERDDesignerSurface', () => ({ERDDesignerSurface: ({projectId, designId}) => <div data-testid="erd-surface">{`ERD ${projectId}/${designId}`}</div>}));
jest.mock('sources/cdeadmin_ui/integrations/ddn/CubeDesignerSurface', () => ({CubeDesignerSurface: ({projectId, designId}) => <div data-testid="cube-surface">{`CUBE ${projectId}/${designId}`}</div>}));
jest.mock('sources/cdeadmin_ui/integrations/ddn/ERDModelsNavigator', () => ({
  requestERDModelCreate: jest.fn(),
  ERDModelsNavigator: ({onOpenModel}) => <button type="button" onClick={() => onOpenModel('p1', {id: 'd1', name: 'Frappe Books'})}>Open Frappe Books</button>,
}));
jest.mock('sources/cdeadmin_ui/integrations/ddn/CubesNavigator', () => ({
  requestCubeCreate: jest.fn(),
  CubesNavigator: ({onOpenCube}) => <button type="button" onClick={() => onOpenCube('p2', {id: 'c1', title: 'Sales'})}>Open Sales cube</button>,
}));
jest.mock('sources/cdeadmin_ui/integrations/ddn/DiagramsNavigator', () => ({DiagramsNavigator: () => <div>Diagrams list</div>}));

import DesignPlanningSurface from 'sources/cdeadmin_ui/modules/design_planning/DesignPlanningSurface';
import DesignNavigator from 'sources/cdeadmin_ui/modules/design_planning/DesignNavigator';
import {designSelection} from 'sources/cdeadmin_ui/modules/design_planning/designSelection';
import {PLANNED_SURFACES, plannedSurface} from 'sources/cdeadmin_ui/modules/design_planning/plannedSurfaces';
import {requestERDModelCreate} from 'sources/cdeadmin_ui/integrations/ddn/ERDModelsNavigator';

const Surface = withTheme(DesignPlanningSurface);
const Navigator = withTheme(DesignNavigator);
const DESIGNS = [
  {id: 'd1', project_id: 'p1', kind: 'erd', name: 'Frappe Books', head_status: 'in_review', updated_at: '2026-12-06T10:00:00Z'},
  {id: 'c1', project_id: 'p2', kind: 'cube', name: 'Sales', head_status: 'draft', updated_at: '2026-12-05T10:00:00Z'},
  {id: 'q1', project_id: 'p3', kind: 'question', name: 'A question', head_status: 'accepted', updated_at: '2026-12-04T10:00:00Z'},
];
const client = () => ({listAllDesigns: jest.fn().mockResolvedValue(DESIGNS)});

beforeEach(() => designSelection.reset());

describe('planned surfaces', () => {
  it('state their requirements honestly and never claim more than the code does', () => {
    expect(PLANNED_SURFACES.map((s) => s.id)).toEqual(['landscapes', 'whiteboards', 'mindmaps', 'documents', 'dictionary', 'notations', 'modelfiles']);
    PLANNED_SURFACES.forEach((s) => s.rows.forEach(([id, what, state, note]) => {
      expect(id).toMatch(/^DP-/);
      expect(['built', 'partly', 'not_built']).toContain(state);
      expect(what.length).toBeGreaterThan(5);
      if (state === 'partly') expect(note.length).toBeGreaterThan(20);            // a "partly" names the code that exists
    }));
    expect(plannedSurface('mindmaps').rows.every((r) => r[2] === 'not_built')).toBe(true);
    expect(plannedSurface('nope')).toBeNull();
  });
});

describe('DesignNavigator', () => {
  it('lists everything the module designs in the mockup order, marks the planned ones and opens a model or a cube', () => {
    render(<Navigator client={client()} />);
    const names = screen.getAllByRole('treeitem').map((n) => n.textContent.replace(/[▾▸○]/g, '').replace(/\s+/g, ' ').trim());
    expect(names.slice(0, 9)).toEqual(['Home', 'Models', 'Diagrams', 'LandscapesPLANNED', 'WhiteboardsPLANNED', 'Mind mapsPLANNED', 'Documents', 'Cubes', 'Data dictionary']);
    fireEvent.click(screen.getByRole('button', {name: 'Open Frappe Books'}));
    expect(designSelection.get()).toMatchObject({tab: 'item', open: {kind: 'erd', projectId: 'p1', designId: 'd1', name: 'Frappe Books'}});
    fireEvent.click(screen.getByRole('button', {name: 'Open Sales cube'}));
    expect(designSelection.get().open).toMatchObject({kind: 'cube', designId: 'c1', name: 'Sales'});
    fireEvent.click(screen.getByRole('treeitem', {name: /Mind maps/}));
    expect(designSelection.get()).toMatchObject({tab: 'planned', planned: 'mindmaps'});
    fireEvent.click(screen.getAllByRole('treeitem')[1]);                                        // Models: collapse
    expect(screen.queryByRole('button', {name: 'Open Frappe Books'})).toBeNull();
  });
});

describe('DesignPlanningSurface', () => {
  it('opens on Home with real figures, and a model opens its designer as a second tab that can be closed', async () => {
    render(<Surface client={client()} />);
    expect(await screen.findByLabelText('1 Models')).toBeInTheDocument();
    expect(screen.getByLabelText('1 Cubes')).toBeInTheDocument();
    expect(screen.getByLabelText('1 In review')).toBeInTheDocument();
    expect(screen.getByLabelText('3 Designs in all')).toBeInTheDocument();
    expect(screen.getByLabelText('Unknown Dictionary described')).toBeInTheDocument();
    expect(screen.getAllByRole('tab')[0]).toHaveTextContent('Home');
    fireEvent.click(await screen.findByRole('button', {name: 'Frappe Books awaits acceptance'}));
    expect(await screen.findByTestId('erd-surface')).toHaveTextContent('ERD p1/d1');
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual(['Home', 'Data dictionary', 'Documents', 'Model: Frappe Books']);
    fireEvent.click(screen.getByRole('button', {name: 'Close the open design'}));
    expect(await screen.findByLabelText('1 Models')).toBeInTheDocument();
    expect(screen.queryByTestId('erd-surface')).toBeNull();
  });
  it('opens a cube in the cube designer and does not offer what is planned as a working tile', async () => {
    render(<Surface client={client()} />);
    fireEvent.click(await screen.findByRole('button', {name: /Sales/}));
    expect(await screen.findByTestId('cube-surface')).toHaveTextContent('CUBE p2/c1');
    fireEvent.click(screen.getByRole('tab', {name: 'Home'}));
    expect(await screen.findByRole('button', {name: /New landscape/})).toBeDisabled();
    expect(screen.getByRole('button', {name: /New whiteboard/})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: /New data model/}));
    expect(requestERDModelCreate).toHaveBeenCalled();
    expect(await screen.findByRole('group', {name: /Still planned/})).toHaveTextContent('Mind maps');
  });
  it('shows what a planned surface will do, its honest state and what it waits on', async () => {
    render(<Surface client={client()} />);
    act(() => designSelection.openPlanned('landscapes'));
    const page = await screen.findByTestId('planned-landscapes');
    expect(within(page).getByRole('table', {name: 'Requirements'})).toHaveTextContent('DP-LAND-04');
    expect(within(page).getByText(/Health Reporter \(the status overlay/)).toBeInTheDocument();
    expect(page).toHaveTextContent('planned and not offered as working');
    fireEvent.click(within(page).getByRole('button', {name: 'Back to Home'}));
    expect(await screen.findByLabelText('1 Models')).toBeInTheDocument();
  });
  it('is never blank with no designs', async () => {
    render(<Surface client={{listAllDesigns: jest.fn().mockResolvedValue([])}} />);
    expect(await screen.findByText(/No designs yet. Start a data model or a cube/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /New cube/})).toBeEnabled();
  });
});
