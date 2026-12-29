/*
 * On-call rotations, overrides, swaps and escalation policies (work_store/rotations.py decides every rule; mocked here).
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import RotationsPanel from 'sources/cdeadmin_ui/modules/project_manager/RotationsPanel';
import EscalationPanel from 'sources/cdeadmin_ui/modules/project_manager/EscalationPanel';

jest.mock('sources/cdeadmin_ui/primitives/Choice', () => ({
  __esModule: true,
  Select: ({label, value, options, onChange}) => (
    <label>{label}<select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>),
}));

const Panel = withTheme(RotationsPanel);
const Esc = withTheme(EscalationPanel);
const rot = {id: 'r1', name: 'Primary', tier: 1, people: ['Ann', 'Bob'], shift_hours: 168, enabled: true};
const client = (over = {}) => ({
  rotations: jest.fn().mockResolvedValue({items: [rot], tiers: [{tier: 1, person: 'Ann', source: 'rotation', until: '2027-01-04T09:00:00Z'}, {tier: 2, person: 'Cy', source: 'override', until: null}]}),
  grants: jest.fn().mockResolvedValue([]), teams: jest.fn().mockResolvedValue({items: []}),
  escalationPolicies: jest.fn().mockResolvedValue([{id: 'p1', name: 'Standard', default: true, steps: [{tier: 1, after_minutes: 0}, {tier: 2, after_minutes: 30}]}]),
  rotationTimeline: jest.fn().mockResolvedValue({items: [{starts_at: 'A', ends_at: 'B', person: 'Ann', source: 'rotation'}, {starts_at: 'B', ends_at: 'C', person: 'Dee', source: 'override'}],
    overrides: [{id: 'o1', person: 'Dee', starts_at: 'B', ends_at: 'C', kind: 'override', reason: 'ill'}, {id: 'o2', person: 'Bob', starts_at: 'D', ends_at: 'E', kind: 'swap', reason: ''}]}),
  addRotation: jest.fn().mockResolvedValue({}), removeRotation: jest.fn().mockResolvedValue({}), addOverride: jest.fn().mockResolvedValue({}), removeOverride: jest.fn().mockResolvedValue({}),
  swapShifts: jest.fn().mockResolvedValue([]), addEscalationPolicy: jest.fn().mockResolvedValue({}), removeEscalationPolicy: jest.fn().mockResolvedValue({}), ...over,
});

describe('RotationsPanel', () => {
  it('shows who is on at each tier, the rotations and the policies', async () => {
    render(<Panel client={client()} />);
    await screen.findByText(/Tier 1: Ann/);
    expect(screen.getByRole('list', {name: 'Tiers'})).toHaveTextContent('Tier 2: Cy (override)');
    await waitFor(() => expect(screen.getByRole('list', {name: 'Policies'})).toHaveTextContent('Standard (default): tier 1 after 0 min, tier 2 after 30 min'));
  });

  it('adds a rotation from the people typed in order', async () => {
    const c = client();
    render(<Panel client={c} />);
    await screen.findByText(/Tier 1: Ann/);
    fireEvent.change(screen.getByLabelText('Rotation name'), {target: {value: 'Second'}});
    fireEvent.change(screen.getByLabelText('People in order (; separated)'), {target: {value: 'Cy; Dee'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add rotation'}));
    await waitFor(() => expect(c.addRotation).toHaveBeenCalledWith({name: 'Second', people: ['Cy', 'Dee'], tier: 1, shift_hours: 168}));
  });

  it('shows the next weeks with overrides marked, adds an override, swaps, and does not offer to remove half a swap', async () => {
    const c = client();
    render(<Panel client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Show Primary'}));
    const line = await screen.findByTestId('rotation-timeline');
    expect(line).toHaveTextContent('B → C: Dee (override)');
    expect(within(line).queryByRole('button', {name: 'Remove override of Bob'})).toBeNull();
    expect(within(line).getByRole('button', {name: 'Remove override of Dee'})).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Override: person'), {target: {value: 'Eli'}});
    fireEvent.change(screen.getByLabelText('From (UTC)'), {target: {value: '2026-12-30T00:00:00Z'}});
    fireEvent.change(screen.getByLabelText('Until (UTC)'), {target: {value: '2026-12-31T00:00:00Z'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add override'}));
    await waitFor(() => expect(c.addOverride).toHaveBeenCalledWith('r1', {person: 'Eli', starts_at: '2026-12-30T00:00:00Z', ends_at: '2026-12-31T00:00:00Z', reason: ''}));
    fireEvent.change(screen.getByLabelText('Swap: a time in the first shift'), {target: {value: '2026-12-29T00:00:00Z'}});
    fireEvent.change(screen.getByLabelText('with a time in the second shift'), {target: {value: '2027-01-05T00:00:00Z'}});
    fireEvent.click(screen.getByRole('button', {name: 'Swap'}));
    await waitFor(() => expect(c.swapShifts).toHaveBeenCalledWith('r1', {at_a: '2026-12-29T00:00:00Z', at_b: '2027-01-05T00:00:00Z', reason: ''}));
  });

  it('adds an escalation policy from tier:minutes steps and shows a refusal as written', async () => {
    const c = client({addEscalationPolicy: jest.fn().mockRejectedValue({response: {data: {errormsg: 'Each tier appears once in a policy.'}}})});
    render(<Panel client={c} />);
    await screen.findByText(/Standard \(default\)/);
    fireEvent.change(screen.getByLabelText('Policy name'), {target: {value: 'Quick'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add policy'}));
    await waitFor(() => expect(c.addEscalationPolicy).toHaveBeenCalledWith({name: 'Quick', steps: [{tier: 1, after_minutes: 0}, {tier: 2, after_minutes: 30}]}));
    expect(await screen.findByRole('alert')).toHaveTextContent('appears once');
  });
});

describe('EscalationPanel', () => {
  const state = {due: [{tier: 1, person: 'Ann', reached_at: 'T1'}, {tier: 2, person: null, reached_at: 'T2'}], history: [{tier: 1}]};
  it('lists the tiers reached, marks the recorded ones and says nobody is on when nobody is', async () => {
    const c = {incidentEscalation: jest.fn().mockResolvedValue(state), escalateIncident: jest.fn()};
    render(<Esc client={c} incidentId="i1" />);
    const list = await screen.findByRole('list', {name: 'Tiers reached'});
    await waitFor(() => expect(list).toHaveTextContent('Tier 1: Ann · reached T1 · recorded'));
    expect(list).toHaveTextContent('Tier 2: nobody is on at this tier');
  });

  it('records the escalation and reads again; with nothing new to record the button is off', async () => {
    const c = {incidentEscalation: jest.fn().mockResolvedValue(state), escalateIncident: jest.fn().mockResolvedValue({escalated: [{tier: 2}], history: [{tier: 1}, {tier: 2}]})};
    const changed = jest.fn();
    render(<Esc client={c} incidentId="i1" onChanged={changed} />);
    const button = await screen.findByRole('button', {name: 'Record escalation'});
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    await waitFor(() => expect(c.escalateIncident).toHaveBeenCalledWith('i1'));
    expect(changed).toHaveBeenCalled();
    const idle = {incidentEscalation: jest.fn().mockResolvedValue({due: [{tier: 1, person: 'Ann', reached_at: 'T1'}], history: [{tier: 1}]}), escalateIncident: jest.fn()};
    render(<Esc client={idle} incidentId="i2" />);
    await waitFor(() => expect(screen.getAllByRole('button', {name: 'Record escalation'})[1]).toBeDisabled());
  });
});
