/*
 * The Project Manager's plan screen: items, dependencies and the four views the host writes as SBN text (work_store/planning.py and plan_ddn.py decide; the viewer is mocked here,
 * PlanViews.spec.js draws the real text).
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import PlanPanel from 'sources/cdeadmin_ui/modules/project_manager/PlanPanel';

jest.mock('sources/cdeadmin_ui/primitives/Choice', () => ({
  __esModule: true,
  Select: ({label, value, options, onChange}) => (
    <label>{label}<select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>),
}));
jest.mock('sources/cdeadmin_ui/integrations/ddn/DDNViewerSurface', () => ({
  __esModule: true,
  DDNViewerSurface: ({files, view}) => <pre data-testid="viewer" data-view={view}>{files['plan.sbnd']}</pre>,
}));

const Panel = withTheme(PlanPanel);
const item = (over) => ({id: 'i1', kind: 'task', title: 'Build charts', starts_on: '2026-10-08', ends_on: '2026-10-23', status: 'planned', progress: 60, parent_id: '', label: '', assignee: 'Ann', version: 1, ...over});
const client = (over = {}) => ({
  plan: jest.fn().mockResolvedValue({items: [item({}), item({id: 'i2', kind: 'release', title: '1.0', starts_on: '2026-10-30', ends_on: '2026-10-30', label: '1.0.0', assignee: ''}), item({id: 'i3', title: 'Sub', parent_id: 'i1'})],
    dependencies: [{id: 'd1', before_id: 'i1', after_id: 'i2'}]}),
  planView: jest.fn().mockImplementation((view) => Promise.resolve({view, ddn: `ddn for ${view}`, items: 3})),
  addPlanItem: jest.fn().mockResolvedValue({}), deletePlanItem: jest.fn().mockResolvedValue({}), addPlanDependency: jest.fn().mockResolvedValue({}), removePlanDependency: jest.fn().mockResolvedValue({}),
  updatePlanItem: jest.fn().mockResolvedValue({}), ...over,
});

describe('PlanPanel', () => {
  it('lists the items with groups marked and the dependencies by title, and draws the Gantt the host wrote', async () => {
    const c = client();
    render(<Panel client={c} />);
    const table = screen.getByRole('table', {name: 'Plan items'});
    expect(await within(table).findByText(/Build charts/)).toBeInTheDocument();
    expect(table).toHaveTextContent('↳ Sub');
    expect(table).toHaveTextContent('1.0 (1.0.0)');
    expect(screen.getByRole('list', {name: 'Dependency list'})).toHaveTextContent('Build charts before 1.0');
    const viewer = await screen.findByTestId('viewer');
    expect(viewer).toHaveAttribute('data-view', 'plan');
    expect(viewer).toHaveTextContent('ddn for gantt');
  });

  it('changes the view, and a calendar asks for its days', async () => {
    const c = client();
    render(<Panel client={c} />);
    await screen.findByTestId('viewer');
    fireEvent.click(screen.getByRole('button', {name: 'Show Roadmap'}));
    await waitFor(() => expect(screen.getByTestId('viewer')).toHaveAttribute('data-view', 'roadmap'));
    fireEvent.click(screen.getByRole('button', {name: 'Show Calendar'}));
    await waitFor(() => expect(screen.getByTestId('viewer')).toHaveAttribute('data-view', 'calendar'));
    expect(c.planView).toHaveBeenLastCalledWith('calendar', expect.objectContaining({from: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/), to: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/)}));
    fireEvent.click(screen.getByRole('button', {name: 'Show Workload'}));
    await waitFor(() => expect(screen.getByTestId('viewer')).toHaveAttribute('data-view', 'load'));
  });

  it('adds a task and a one-day release with what was typed; a milestone has no last day', async () => {
    const c = client();
    render(<Panel client={c} />);
    await screen.findByTestId('viewer');
    fireEvent.change(screen.getByLabelText('Plan title'), {target: {value: 'Write docs'}});
    fireEvent.change(screen.getByLabelText('First day'), {target: {value: '2026-11-02'}});
    fireEvent.change(screen.getByLabelText('Last day'), {target: {value: '2026-11-06'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add to plan'}));
    await waitFor(() => expect(c.addPlanItem).toHaveBeenCalledWith(expect.objectContaining({kind: 'task', title: 'Write docs', starts_on: '2026-11-02', ends_on: '2026-11-06', hours: 0})));
    fireEvent.change(screen.getByLabelText('Item kind'), {target: {value: 'milestone'}});
    expect(screen.queryByLabelText('Last day')).toBeNull();
    fireEvent.change(screen.getByLabelText('Plan title'), {target: {value: 'Kick-off'}});
    fireEvent.change(screen.getByLabelText('Day'), {target: {value: '2026-11-01'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add to plan'}));
    await waitFor(() => expect(c.addPlanItem).toHaveBeenLastCalledWith(expect.not.objectContaining({ends_on: expect.anything()})));
  });

  it('shows the host\'s refusal of a dependency loop as written and removes a dependency', async () => {
    const c = client({addPlanDependency: jest.fn().mockRejectedValue({response: {data: {errormsg: 'That would make a loop: 1.0 already has to come after Build charts.'}}})});
    render(<Panel client={c} />);
    await screen.findByTestId('viewer');
    fireEvent.change(screen.getByLabelText('Finishes first'), {target: {value: 'i2'}});
    fireEvent.change(screen.getByLabelText('Starts after it'), {target: {value: 'i1'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add dependency'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('would make a loop');
    fireEvent.click(screen.getByRole('button', {name: 'Remove dependency Build charts 1.0'}));
    await waitFor(() => expect(c.removePlanDependency).toHaveBeenCalledWith('d1'));
  });

  it('says so when nothing is planned and draws nothing', async () => {
    render(<Panel client={client({plan: jest.fn().mockResolvedValue({items: [], dependencies: []})})} />);
    expect(await screen.findByText('Nothing is planned yet.')).toBeInTheDocument();
    expect(screen.queryByTestId('viewer')).toBeNull();
  });
});
