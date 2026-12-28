/*
 * The Change capture panel (docs/DATA_DEVELOPER.md DD-CDC, DD-D24): a flow from typed controls, a baseline, passes that keep events, a stop on a column change that asks, and an unknown
 * delivery shown as unknown with a way for a person to settle it. The host compares, delivers and refuses.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import ChangeCapturePanel, {toFlow} from 'sources/cdeadmin_ui/modules/data_developer/ChangeCapturePanel';

const Panel = withTheme(ChangeCapturePanel);
const connections = [{id: 'c1', serverId: 1, label: 'Shop', engine: 'SQLite 3'}, {id: 'c2', serverId: 2, label: 'Mirror', engine: 'PostgreSQL 16'}];
const definition = {name: 'people', method: 'compare', source: {side: {sid: 1, database_target_id: null}, label: 'Shop', table: 'people'}, key: ['id'], columns: [], sink: {side: {sid: 2, database_target_id: null}, label: 'Mirror', table: 'mirror'}};
const flowOf = (over = {}) => ({id: 'f1', name: 'people', definition, state: 'ready', first_seq: 1, last_seq: 3, delivered_seq: 3, note: null, schema: [], passes: [{started_at: 0, outcome: 'captured', rows_seen: 4, events_found: 3}], ...over});
const client = (over = {}) => ({
  list: jest.fn().mockResolvedValue({items: [{id: 'f1', name: 'people', state: 'ready', pending: 0}], can_run: true}), get: jest.fn().mockResolvedValue(flowOf()), save: jest.fn().mockResolvedValue({id: 'f1', version: 1, rebaseline: false}),
  remove: jest.fn(), baseline: jest.fn().mockResolvedValue({note: 'Changes from now on are captured.'}), capture: jest.fn().mockResolvedValue({state: 'captured', events: 3, delivery: {state: 'delivered'}}),
  decide: jest.fn().mockResolvedValue({note: 'The columns are now id, name.'}), deliver: jest.fn(), replay: jest.fn().mockResolvedValue({state: 'delivered'}), settle: jest.fn().mockResolvedValue({settled: true}),
  events: jest.fn().mockResolvedValue({items: [{seq: 1, kind: 'insert', key: [4], after: {id: 4, name: 'dee'}, before: null}], first_seq: 1, last_seq: 3, delivered_seq: 3}),
  exportEvents: jest.fn().mockResolvedValue({filename: 'people-1-1.jsonl', text: '{}\n'}), ...over});
const mover = () => ({tables: jest.fn().mockResolvedValue({tables: [{table: 'people', columns: []}, {table: 'mirror', columns: []}]})});
function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getByRole('listbox')).getByRole('option', {name: option}));
}
async function opened(c, download) {
  render(<Panel client={c} moveClient={mover()} connections={connections} download={download} />);
  await waitFor(() => expect(c.list).toHaveBeenCalled());
  choose('Saved flows', /people/);
  await screen.findByRole('group', {name: 'Flow'});
}

describe('ChangeCapturePanel', () => {
  it('says what a pass finds and builds the flow from the controls', async () => {
    const c = client();
    render(<Panel client={c} moveClient={mover()} connections={connections} />);
    expect(screen.getByText(/not every change made/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Name of the flow'), {target: {value: 'people'}});
    choose('Watch', 'Shop');
    await screen.findByRole('combobox', {name: 'Watch: table'});
    choose('Watch: table', 'people');
    fireEvent.change(screen.getByLabelText('Key columns, separated by commas'), {target: {value: 'id'}});
    choose('Deliver to (optional)', 'Mirror');
    await screen.findByRole('combobox', {name: 'Deliver to (optional): table'});
    choose('Deliver to (optional): table', 'mirror');
    fireEvent.click(screen.getByRole('button', {name: 'Save the flow'}));
    await waitFor(() => expect(c.save).toHaveBeenCalledWith(definition, undefined));
  });
  it('captures only with the sink typed, shows the events and exports a range', async () => {
    const c = client();
    const download = jest.fn();
    await opened(c, download);
    const capture = screen.getByRole('button', {name: 'Capture now'});
    expect(capture).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name of the sink database to confirm'), {target: {value: 'Mirror'}});
    fireEvent.click(capture);
    await waitFor(() => expect(c.capture).toHaveBeenCalledWith('f1', 'Mirror'));
    expect(await screen.findByText(/3 changes found, delivery: delivered./)).toBeInTheDocument();
    expect(screen.getByText('id=4, name=dee')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Up to event number'), {target: {value: '1'}});
    fireEvent.click(screen.getByRole('button', {name: 'Export the range as a file'}));
    await waitFor(() => expect(download).toHaveBeenCalledWith('people-1-1.jsonl', '{}\n'));
    expect(c.exportEvents).toHaveBeenCalledWith('f1', {after: 0, upto: 1});
  });
  it('offers Add or Ignore on a stopped flow and settles an unknown delivery only when a person chooses', async () => {
    const c = client({get: jest.fn().mockResolvedValue(flowOf({state: 'stopped'}))});
    await opened(c);
    expect(screen.getByRole('button', {name: 'Capture now'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Ignore the new columns'}));
    await waitFor(() => expect(c.decide).toHaveBeenCalledWith('f1', 'ignore'));
  });
  it('shows an unknown delivery as unknown and never delivers again by itself', async () => {
    const c = client({get: jest.fn().mockResolvedValue(flowOf({state: 'unknown'})), capture: jest.fn()});
    await opened(c);
    expect(screen.getByRole('button', {name: 'Capture now'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'I have checked the sink: it holds every event'}));
    await waitFor(() => expect(c.settle).toHaveBeenCalledWith('f1', 3));
    expect(c.capture).not.toHaveBeenCalled();
  });
  it('turns the editor state into the flow the host checks', () => {
    expect(toFlow({name: 'f', source: {side: {sid: 1}, label: 'Shop', table: 't', key: 'x'}, key: 'id, org', columns: '', sink: null})).toEqual({name: 'f', method: 'compare', source: {side: {sid: 1}, label: 'Shop', table: 't'}, key: ['id', 'org'], columns: []});
    expect(() => toFlow({name: 'f', source: null, key: '', columns: '', sink: null})).toThrow('Choose the table to watch.');
  });
  it('sets a log flow up and removes it only with the source name typed, and says what the slot costs', async () => {
    const logged = flowOf({definition: {...definition, method: 'log'}, state: 'new', log: null});
    const set = flowOf({definition: {...definition, method: 'log'}, state: 'ready', log: {slot: 'sr_cdc_abc', lsn: '0/1'}});
    const get = jest.fn().mockResolvedValue(logged);
    const c = client({get, logSetup: jest.fn().mockImplementation(async () => { get.mockResolvedValue(set); return {note: 'The log is followed from 0/1.'}; }), logTeardown: jest.fn().mockResolvedValue({note: 'removed'})});
    await opened(c, jest.fn());
    expect(screen.queryByRole('button', {name: 'Take the baseline'})).toBeNull();
    const setUp = screen.getByRole('button', {name: 'Set the log up'});
    expect(setUp).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name of the source database to confirm'), {target: {value: 'Shop'}});
    fireEvent.click(setUp);
    await waitFor(() => expect(c.logSetup).toHaveBeenCalledWith('f1', 'Shop'));
    fireEvent.click(await screen.findByRole('button', {name: 'Remove the log from the server'}));
    await waitFor(() => expect(c.logTeardown).toHaveBeenCalledWith('f1', 'Shop'));
    expect(await screen.findByText(/sr_cdc_abc/)).toBeInTheDocument();
  });
  it('says where a binary-log flow reads from and that nothing is removed from the server', async () => {
    const c = client({get: jest.fn().mockResolvedValue(flowOf({definition: {...definition, method: 'log'}, state: 'ready', log: {kind: 'binlog', file: 'b.000003', pos: 120, lsn: 'b.000003:120'}}))});
    await opened(c, jest.fn());
    expect(screen.getByText(/b\.000003:120/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Stop following the log'})).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Remove the log from the server'})).toBeNull();
  });
});
