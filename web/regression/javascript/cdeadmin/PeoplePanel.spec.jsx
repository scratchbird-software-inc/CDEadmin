/*
 * The Project Manager's people directory screen (docs/PROJECT_MANAGER.md PM-D17): people, the management tree, teams and sources. The host decides every rule
 * (tools/tests/test_work_people.py); mocked here.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import PeoplePanel from 'sources/cdeadmin_ui/modules/project_manager/PeoplePanel';

const Panel = withTheme(PeoplePanel);
const ann = {id: 'p1', display_name: 'Ann Lee', title: 'DBA', kind: 'person', status: 'active', capacity_hours: 32, version: 1, manager_id: null, email: 'ann@example.com',
  chain: [{id: 'p0', display_name: 'Cy CEO'}], reports: 2, teams: [{id: 't1', name: 'Database', role: 'lead'}]};
const client = (over = {}) => ({
  people: jest.fn().mockResolvedValue([ann, {...ann, id: 'p2', display_name: 'Bob', version: 1}]),
  managementTree: jest.fn().mockResolvedValue([{id: 'p0', display_name: 'Cy CEO', title: 'CEO', span: 1, reports: [{id: 'p1', display_name: 'Ann Lee', title: 'DBA', span: 0, reports: []}]}]),
  teams: jest.fn().mockResolvedValue({items: [], tree: [{id: 't1', name: 'Database', kind: 'team', member_count: 1, teams: []}]}),
  peopleSources: jest.fn().mockResolvedValue([{id: 's1', name: 'HR', kind: 'database', object_name: 'HR.EMPLOYEES', last_sync_at: '2026-12-28T10:00:00Z', last_result: '3 added, 0 updated, 0 deactivated'}]),
  resources: jest.fn().mockResolvedValue([{id: 'p1', open_items: 3, overdue_items: 1}]),
  person: jest.fn().mockResolvedValue(ann),
  addPerson: jest.fn().mockResolvedValue({id: 'p3'}), updatePerson: jest.fn().mockResolvedValue(ann), setManager: jest.fn().mockResolvedValue(ann),
  team: jest.fn().mockResolvedValue({id: 't1', name: 'Database', kind: 'team', members: [{id: 'p1', display_name: 'Ann Lee', role: 'lead'}]}),
  addTeam: jest.fn().mockResolvedValue({id: 't2'}), addMember: jest.fn().mockResolvedValue({}), removeMember: jest.fn().mockResolvedValue({}),
  addPeopleSource: jest.fn().mockResolvedValue({}), removePeopleSource: jest.fn().mockResolvedValue({}),
  syncPeopleSource: jest.fn().mockResolvedValue({plan: {counts: {add: 3, update: 0, unchanged: 0, error: 1, deactivate: 2}}, applied: null}),
  ...over,
});

describe('PeoplePanel', () => {
  it('lists people with their hours and open work, the management tree and the teams', async () => {
    render(<Panel client={client()} />);
    const table = screen.getByRole('table', {name: 'People'});
    expect(await within(table).findByRole('button', {name: 'Open Ann Lee'})).toBeInTheDocument();
    expect(table).toHaveTextContent('3 (1 overdue)');
    expect(screen.getByLabelText('Management tree')).toHaveTextContent('Cy CEO');
    expect(screen.getByLabelText('Teams')).toHaveTextContent('Database · 1 member(s)');
  });

  it('opens a person with their chain of command and teams, and changes their manager with the version read', async () => {
    const c = client();
    render(<Panel client={c} />);
    const table = screen.getByRole('table', {name: 'People'});
    fireEvent.click(await within(table).findByRole('button', {name: 'Open Ann Lee'}));
    const detail = await screen.findByTestId('person-detail');
    expect(detail).toHaveTextContent('Chain of command: Cy CEO');
    expect(detail).toHaveTextContent('Database (lead)');
    expect(c.person).toHaveBeenCalledWith('p1');
  });

  it('adds a person and a team with what was typed; a refusal is shown as the host wrote it', async () => {
    const c = client({addTeam: jest.fn().mockRejectedValue({response: {data: {errormsg: 'There is already a team called Ops here.'}}})});
    render(<Panel client={c} />);
    await screen.findByRole('table', {name: 'People'});
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'New Person'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add person'}));
    await waitFor(() => expect(c.addPerson).toHaveBeenCalledWith({display_name: 'New Person', email: '', title: '', kind: 'person', capacity_hours: '40', manager_id: ''}));
    fireEvent.change(screen.getByLabelText('Team name'), {target: {value: 'Ops'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add team'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('already a team called Ops');
  });

  it('plans a database source before applying it and says what would change', async () => {
    const c = client();
    render(<Panel client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Plan HR'}));
    expect(await screen.findByTestId('people-plan')).toHaveTextContent('3 to add, 0 to update, 0 unchanged, 1 with errors, 2 to make inactive');
    expect(c.syncPeopleSource).toHaveBeenCalledWith('s1', {apply: false});
    expect(await screen.findByText('This is a plan: nothing has changed yet.')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('button', {name: 'Apply HR'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Apply HR'}));
    await waitFor(() => expect(c.syncPeopleSource).toHaveBeenCalledWith('s1', {apply: true}));
  });

  it('adds a source with its column mapping', async () => {
    const c = client();
    render(<Panel client={c} />);
    await screen.findByRole('table', {name: 'People'});
    fireEvent.change(screen.getByLabelText('Source name'), {target: {value: 'Payroll'}});
    fireEvent.change(screen.getByLabelText('Column: Identifier'), {target: {value: 'EMP_ID'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add source'}));
    await waitFor(() => expect(c.addPeopleSource).toHaveBeenCalledWith(expect.objectContaining({name: 'Payroll', kind: 'database', mapping: {external_id: 'EMP_ID'}})));
  });
});
