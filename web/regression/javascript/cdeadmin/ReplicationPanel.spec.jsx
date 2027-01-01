/*
 * The Replication history panel (docs/DATA_DEVELOPER.md DD-REP, DD-D20): a reading of one server, the events that differ from the last one, the history and a failover plan that is only shown.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import ReplicationPanel from 'sources/cdeadmin_ui/modules/data_developer/ReplicationPanel';

const Panel = withTheme(ReplicationPanel);
const connections = [{id: 'c1', serverId: 3, label: 'Replica one', engine: 'PostgreSQL 16'}];
const discovery = {supportState: 'supported_via_cdeadmin', limitations: [], warnings: ['One slot is idle.'], participants: [{id: 'this'}],
  links: [{id: 'receive', name: 'up → this', nativeState: 'streaming', health: {overall: 'healthy'}, errors: []}], lagSamples: [{id: 'lag:receive:seconds', linkId: 'receive', unit: 'seconds', value: 2}],
  conflicts: [{source: 'standby query cancelled', kind: 'lock', count: 2, detail: 'Queries were cancelled.'}]};
const client = (over = {}) => ({
  observe: jest.fn().mockResolvedValue({discovery, summary: {role: 'standby', position: '0/5000'}, events: [{kind: 'link_down', level: 'critical', detail: 'up → this: stopped (was streaming).'}], lag_seconds: 60}),
  history: jest.fn().mockResolvedValue({observations: [{observed_at: 0, role: 'standby', links: [{health: 'healthy'}], lag: [{value: 2, unit: 'seconds'}], conflicts: 2}], events: [{observed_at: 0, level: 'warning', detail: 'Lag is high.'}]}),
  plan: jest.fn().mockResolvedValue({note: 'This is a plan. Studio runs none of it.', checks: [{check: 'Link up → this is running', state: 'passes', detail: 'streaming'}], risks: ['Split brain if the old primary still takes writes.'],
    steps: [{n: 1, where: 'the old primary', what: 'Stop it taking writes.', sql: null}, {n: 2, where: 'this replica', what: 'Promote it.', sql: 'SELECT pg_promote(wait => true);'}]}), ...over});
function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getByRole('listbox')).getByRole('option', {name: option}));
}

describe('ReplicationPanel', () => {
  it('reads the chosen server with the lag limit and shows links, lag, conflicts, warnings and new events', async () => {
    const c = client();
    render(<Panel client={c} connections={connections} />);
    expect(screen.getByRole('button', {name: 'Read it now'})).toBeDisabled();
    choose('Server', 'Replica one');
    fireEvent.change(screen.getByLabelText('Lag limit in seconds'), {target: {value: '30'}});
    fireEvent.click(screen.getByRole('button', {name: 'Read it now'}));
    await waitFor(() => expect(c.observe).toHaveBeenCalledWith({sid: 3, database_target_id: null, label: 'Replica one'}, 30));
    expect(await screen.findByText('up → this: streaming (healthy)')).toBeInTheDocument();
    expect(screen.getByText('standby query cancelled: lock × 2. Queries were cancelled.')).toBeInTheDocument();
    expect(screen.getByText('receive: 2 seconds')).toBeInTheDocument();
    expect(screen.getByText('One slot is idle.')).toBeInTheDocument();
    expect(screen.getByText('Needs attention: up → this: stopped (was streaming).')).toBeInTheDocument();
    expect(await screen.findByRole('region', {name: 'History'})).toBeInTheDocument();
  });
  it('shows the failover plan with its risks and statements and offers nothing to run', async () => {
    const c = client();
    render(<Panel client={c} connections={connections} />);
    choose('Server', 'Replica one');
    fireEvent.click(screen.getByRole('button', {name: 'Plan promoting this server'}));
    expect(await screen.findByText('Failover plan (not run)')).toBeInTheDocument();
    expect(screen.getByText('Split brain if the old primary still takes writes.')).toBeInTheDocument();
    expect(screen.getByText('SELECT pg_promote(wait => true);')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: /run|execute|promote now/i})).toBeNull();
  });
  it('says why a refused request was refused', async () => {
    const c = client({plan: jest.fn().mockRejectedValue({response: {data: {errormsg: 'This server is not a replica.'}}})});
    render(<Panel client={c} connections={connections} />);
    choose('Server', 'Replica one');
    fireEvent.click(screen.getByRole('button', {name: 'Plan promoting this server'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('This server is not a replica.');
  });
});
