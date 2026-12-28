/*
 * The Pipelines panel (docs/DATA_DEVELOPER.md DD-ETL, DD-D25): a definition built from typed controls, a preview that writes nothing, a run that needs the target typed, and an unknown outcome
 * that is shown as unknown and settled only by a person. The host checks, converts and writes.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import PipelinesPanel, {fromDefinition, toDefinition} from 'sources/cdeadmin_ui/modules/data_developer/PipelinesPanel';

const Panel = withTheme(PipelinesPanel);
const connections = [{id: 'c1', serverId: 1, label: 'Shop', engine: 'SQLite 3'}, {id: 'c2', serverId: 2, label: 'Reports', engine: 'PostgreSQL 16'}];
const client = (over = {}) => ({
  list: jest.fn().mockResolvedValue({items: [], can_run: true}), get: jest.fn(), save: jest.fn().mockResolvedValue({id: 'p1', version: 1}), remove: jest.fn(), runs: jest.fn().mockResolvedValue({items: []}),
  preview: jest.fn().mockResolvedValue({columns: ['who', 'total'], rows: [['ann', '21.0']], rows_read: 4, rows_out: 1, counts: [3], rejected_count: 1, rejected: [{row: 4, step: 2, reason: 'The value is not a number.'}], missing_required: [], idempotent: false, mode: 'append'}),
  run: jest.fn().mockResolvedValue({run: 'r1', state: 'unknown', rows_read: 4, rows_written: null, rows_rejected: 0, note: 'The outcome is unknown.', lineage: {}}), settle: jest.fn().mockResolvedValue({settled: true}), ...over});
const mover = () => ({tables: jest.fn().mockResolvedValue({tables: [{table: 'sales', columns: []}, {table: 'report', columns: []}]})});
function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getByRole('listbox')).getByRole('option', {name: option}));
}
async function build(c, m) {
  render(<Panel client={c} moveClient={m} connections={connections} />);
  await waitFor(() => expect(c.list).toHaveBeenCalled());
  fireEvent.change(screen.getByLabelText('Name of the pipeline'), {target: {value: 'sales to report'}});
  choose('Read from', 'Shop');
  await screen.findByRole('combobox', {name: 'Read from: table'});
  choose('Read from: table', 'sales');
  choose('Add a step', 'Filter rows');
  fireEvent.change(screen.getByLabelText('Column'), {target: {value: 'qty'}});
  choose('Is', '>');
  fireEvent.change(screen.getByLabelText('Value'), {target: {value: '0'}});
  choose('Write to', 'Reports');
  await screen.findByRole('combobox', {name: 'Write to: table'});
  choose('Write to: table', 'report');
}

describe('PipelinesPanel', () => {
  it('builds the definition from the controls, previews without writing and shows the rejected rows', async () => {
    const c = client();
    await build(c, mover());
    fireEvent.click(screen.getByRole('button', {name: 'Preview'}));
    expect(await screen.findByText(/4 rows read, 1 would be written, 1 rejected. Running again adds the rows again./)).toBeInTheDocument();
    expect(screen.getByText('Row 4, step 2: The value is not a number.')).toBeInTheDocument();
    expect(c.preview).toHaveBeenCalledWith({name: 'sales to report', on_error: 'stop', source: {side: {sid: 1, database_target_id: null}, label: 'Shop', table: 'sales'},
      steps: [{op: 'filter', match: 'all', conditions: [{column: 'qty', cmp: '>', value: '0'}]}], target: {side: {sid: 2, database_target_id: null}, label: 'Reports', table: 'report', mode: 'append'}});
    expect(c.run).not.toHaveBeenCalled();
  });
  it('saves, then runs only after the target is typed, and shows an unknown outcome as unknown with a way to settle it', async () => {
    const c = client({runs: jest.fn().mockResolvedValue({items: [{id: 'r1abcdef0', state: 'unknown', started_at: 0, rows_written: null, lineage: {sources: [{database: 'Shop', table: 'sales'}], target: {database: 'Reports', table: 'report'}}}]})});
    await build(c, mover());
    fireEvent.click(screen.getByRole('button', {name: 'Save the pipeline'}));
    const run = await screen.findByRole('button', {name: 'Run the pipeline'});
    expect(run).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name of the target database to confirm'), {target: {value: 'Reports'}});
    fireEvent.click(run);
    await waitFor(() => expect(c.run).toHaveBeenCalledWith('p1', {typed: 'Reports', confirm_replace: false}));
    expect(await screen.findByText(/Outcome unknown: The outcome is unknown. 4 read, unknown written, 0 rejected./)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', {name: 'I have checked the target r1abcdef'}));
    await waitFor(() => expect(c.settle).toHaveBeenCalledWith('r1abcdef0'));
  });
  it('turns a saved definition back into the editor state and out again unchanged', () => {
    const usable = [{id: 'c1', serverId: 1, databaseTargetId: null}];
    const saved = {name: 'p', on_error: 'skip', source: {side: {sid: 1, database_target_id: null}, label: 'Shop', table: 's'},
      steps: [{op: 'map', outputs: [{name: 'x', expr: {fn: 'cast', args: [{col: 'a'}], to: 'integer'}}]}, {op: 'sort', by: [{column: 'x', desc: true}]},
        {op: 'join', kind: 'left', with_: {side: {sid: 1, database_target_id: null}, label: 'Shop', table: 't'}, on: [{left: 'x', right: 'k'}], take: ['v']}],
      target: {side: {sid: 1, database_target_id: null}, label: 'Shop', table: 'o', mode: 'replace'}};
    const state = fromDefinition(saved, usable);
    const back = toDefinition(state, saved.source, saved.target);
    expect(back.steps[0]).toEqual(saved.steps[0]);
    expect(back.steps[1]).toEqual(saved.steps[1]);
    expect(back.steps[2]).toEqual({op: 'join', kind: 'left', with: {side: {sid: 1, database_target_id: null}, label: 'Shop', table: 't'}, on: [{left: 'x', right: 'k'}], take: ['v']});
    expect(back.target.mode).toBe('replace');
  });
});
