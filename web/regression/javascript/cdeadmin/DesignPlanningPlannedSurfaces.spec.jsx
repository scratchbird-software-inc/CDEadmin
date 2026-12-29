/*
 * Design & Planning's unbuilt surfaces: plannedSurfaces, PlannedSurface and DesignPlanningHome (docs/DESIGN_PLANNING.md DP-D9, docs/UI_HOME_DESIGNS.md).
 * A surface is never offered as working when it is not; the Home reads the design store and opens a design in the work area.
 */
import {render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import PlannedSurface from 'sources/cdeadmin_ui/modules/design_planning/PlannedSurface';
import DesignPlanningHome, {STATUS_WORD} from 'sources/cdeadmin_ui/modules/design_planning/DesignPlanningHome';
import {PLANNED_SURFACES, STATE, plannedSurface} from 'sources/cdeadmin_ui/modules/design_planning/plannedSurfaces';
import {designSelection} from 'sources/cdeadmin_ui/modules/design_planning/designSelection';

const Planned = withTheme(PlannedSurface);
const Home = withTheme(DesignPlanningHome);

describe('plannedSurfaces', () => {
  it('gives every surface an id, a label, a summary, a wait list and rows with a known state', () => {
    const ids = PLANNED_SURFACES.map((s) => s.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids).toEqual(expect.arrayContaining(['landscapes', 'whiteboards', 'mindmaps', 'documents', 'dictionary', 'notations', 'modelfiles']));
    PLANNED_SURFACES.forEach((s) => {
      expect(s.label && s.summary).toBeTruthy();
      expect(Array.isArray(s.waits)).toBe(true);
      expect(s.rows.length).toBeGreaterThan(0);
      s.rows.forEach(([rid, what, state]) => { expect(rid && what).toBeTruthy(); expect(Object.keys(STATE)).toContain(state); });
    });
  });

  it('finds a surface by id and returns null for an unknown one', () => {
    expect(plannedSurface('mindmaps').label).toBe('Mind maps');
    expect(plannedSurface('nope')).toBeNull();
  });
});

describe('PlannedSurface', () => {
  it('shows the requirement rows with their honest states and what the surface waits on', () => {
    render(<Planned id="whiteboards" />);
    const region = screen.getByRole('region', {name: 'Whiteboards'});
    expect(region).toHaveAttribute('data-testid', 'planned-whiteboards');
    expect(screen.getByRole('table', {name: 'Requirements'})).toBeInTheDocument();
    expect(screen.getByText('DP-WB-P1')).toBeInTheDocument();
    expect(screen.getByText(/the profile offers a freehand pen and sticky notes/)).toBeInTheDocument();
  });

  it('says so for an unknown surface, and returns to Home from the button', () => {
    const home = jest.spyOn(designSelection, 'home').mockImplementation(() => {});
    const {unmount} = render(<Planned id="nope" />);
    expect(screen.getByRole('alert')).toHaveTextContent('That part of the module is not known.');
    unmount();
    render(<Planned id="documents" />);
    expect(screen.getByText('It does not wait on another team, so it can be built now.')).toBeInTheDocument();
    screen.getByRole('button', {name: 'Back to Home'}).click();
    expect(home).toHaveBeenCalledTimes(1);
    home.mockRestore();
  });
});

describe('DesignPlanningHome', () => {
  it('counts designs at a glance and lists the ones that await acceptance', async () => {
    const client = {listAllDesigns: jest.fn().mockResolvedValue({designs: [
      {id: 'd1', kind: 'erd', name: 'Estate model', head_status: 'in_review', project_id: 'p1', updated_at: '2026-12-02T10:00:00Z'},
      {id: 'd2', kind: 'cube', name: 'Sales cube', status: 'accepted', project_id: 'p1', updated_at: '2026-12-01T10:00:00Z'},
      {id: 'd3', kind: 'erd', name: 'Draft model', status: 'draft', project_id: 'p1', updated_at: '2026-11-30T10:00:00Z'}]})};
    render(<Home client={client} />);
    await screen.findByText('Estate model awaits acceptance');
    expect(client.listAllDesigns).toHaveBeenCalled();
    expect(screen.getByRole('region', {name: 'Design & Planning Home'})).toBeInTheDocument();
    expect(screen.getByRole('listitem', {name: '2 Models'})).toBeInTheDocument();
    expect(screen.getByRole('listitem', {name: '1 Cubes'})).toBeInTheDocument();
    expect(screen.getByRole('listitem', {name: '1 In review'})).toBeInTheDocument();
    expect(screen.getByRole('listitem', {name: '3 Designs in all'})).toBeInTheDocument();
    expect(screen.getByText('Sales cube')).toBeInTheDocument();
    expect(STATUS_WORD.in_review).toBe('IN REVIEW');
  });

  it('shows the empty-state text when the store has no designs and still lists what is planned', async () => {
    const client = {listAllDesigns: jest.fn().mockResolvedValue([])};
    render(<Home client={client} />);
    await waitFor(() => expect(client.listAllDesigns).toHaveBeenCalled());
    expect(await screen.findByText('No design awaits acceptance.')).toBeInTheDocument();
    expect(screen.getByText('No designs yet. Start a data model or a cube.')).toBeInTheDocument();
    expect(screen.getByText('Whiteboards')).toBeInTheDocument();
  });
});
