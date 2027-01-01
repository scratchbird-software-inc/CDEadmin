/*
 * The Move data import panel (docs/DATA_DEVELOPER.md DD-IO-01, DD-IO-05): file, table, mapping, preview with rejected rows, run. The host converts and writes; the panel shows and never retries.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import MoveDataPanel from 'sources/cdeadmin_ui/modules/data_developer/MoveDataPanel';

const Panel = withTheme(MoveDataPanel);
const connections = [{id: 'c1', serverId: 1, label: 'Shop', engine: 'SQLite 3'}];
const shown = (over = {}) => ({engine: 'sqlite', table: 'people', file_columns: ['ID', 'Name'], sheets: null, file_rows: 3, columns: [{name: 'id', type: 'integer', nullable: false}, {name: 'name', type: 'text', nullable: true}],
  mapping: {id: 'ID', name: 'Name'}, will_write: 2, rejected_count: 1, rejected: [{row: 3, column: 'id', source: 'ID', reason: 'Not a whole number.'}], unmapped_required: [],
  sample: {columns: ['id', 'name'], rows: [['1', 'Ann'], ['2', null]]}, notes: ['Rows are only added; existing rows are never changed.'], ...over});
const fake = (over = {}) => ({preview: jest.fn().mockResolvedValue(shown()), run: jest.fn().mockResolvedValue({outcome: 'ok', written: 2, skipped: 1, note: 'The rows were written in one transaction.'}), ...over});
function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getByRole('listbox')).getByRole('option', {name: option}));
}
async function start(client) {
  render(<Panel client={client} connections={connections} />);
  choose('Database', 'Shop');
  fireEvent.change(screen.getByLabelText('Table'), {target: {value: 'people'}});
  const file = new File(['ID,Name\n1,Ann\n'], 'people.csv', {type: 'text/csv'});
  Object.defineProperty(file, 'arrayBuffer', {value: () => Promise.resolve(new TextEncoder().encode('ID,Name\n1,Ann\n').buffer)});
  fireEvent.change(screen.getByLabelText('File to import'), {target: {files: [file]}});
  await screen.findByText('File: people.csv');
}

describe('MoveDataPanel', () => {
  it('previews first, shows rejected rows with their reason and sends the file and format it read', async () => {
    const c = fake();
    await start(c);
    fireEvent.click(screen.getByRole('button', {name: 'Read and preview'}));
    expect(await screen.findByText(/2 of 3 row\(s\) would be written. 1 would be rejected./)).toBeInTheDocument();
    expect(screen.getByText('Row 3, id: Not a whole number.')).toBeInTheDocument();
    expect(c.preview).toHaveBeenCalledWith(expect.objectContaining({side: {sid: 1, database_target_id: null}, table: 'people', format: 'csv', content: btoa('ID,Name\n1,Ann\n')}));
    expect(c.run).not.toHaveBeenCalled();
  });
  it('will not write while a row is rejected unless skipping is chosen, and needs the name typed', async () => {
    const c = fake();
    await start(c);
    fireEvent.click(screen.getByRole('button', {name: 'Read and preview'}));
    const write = await screen.findByRole('button', {name: 'Write the rows'});
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm'), {target: {value: 'Shop'}});
    expect(write).toBeDisabled();
    fireEvent.click(screen.getByLabelText('Skip the rejected rows and write the rest'));
    expect(write).not.toBeDisabled();
    fireEvent.click(write);
    await waitFor(() => expect(c.run).toHaveBeenCalledWith(expect.objectContaining({on_error: 'skip', label: 'Shop', typed: 'Shop', mapping: {id: 'ID', name: 'Name'}})));
    expect(await screen.findByText('Imported')).toBeInTheDocument();
    expect(screen.getByText('2 row(s) written, 1 skipped.')).toBeInTheDocument();
  });
  it('sends a changed mapping with the next preview and shows an unknown outcome as unknown', async () => {
    const c = fake({preview: jest.fn().mockResolvedValue(shown({rejected_count: 0, rejected: []})),
      run: jest.fn().mockResolvedValue({outcome: 'unknown', written: null, skipped: 0, note: 'The outcome is unknown. Studio has not retried and will not.'})});
    await start(c);
    fireEvent.click(screen.getByRole('button', {name: 'Read and preview'}));
    await screen.findByText('Column mapping');
    choose('name (text)', 'Not imported');
    fireEvent.click(screen.getByRole('button', {name: 'Preview again with this mapping'}));
    await waitFor(() => expect(c.preview).toHaveBeenLastCalledWith(expect.objectContaining({mapping: {id: 'ID', name: null}})));
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm'), {target: {value: 'Shop'}});
    fireEvent.click(screen.getByRole('button', {name: 'Write the rows'}));
    expect(await screen.findByText('Outcome unknown')).toBeInTheDocument();
    expect(c.run).toHaveBeenCalledTimes(1);
  });
  it('shows the host\'s refusal', async () => {
    const c = fake({preview: jest.fn().mockRejectedValue({response: {data: {errormsg: 'A JSON file must be a list of objects, one per row.'}}})});
    await start(c);
    fireEvent.click(screen.getByRole('button', {name: 'Read and preview'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('A JSON file must be a list of objects');
  });
});

describe('MoveDataPanel export', () => {
  const tables = {engine: 'sqlite', can_export: true, can_import: true, tables: [{table: 'people', columns: [{name: 'id'}, {name: 'name'}]}, {table: 'pets', columns: [{name: 'n'}]}]};
  const answer = {filename: 'people.csv', mime: 'text/csv', content: btoa('id\n1\n'), rows: 1, bytes: 5, truncated: ['people'], note: 'The rows of people stop at the row limit; the tables hold more.'};
  it('lists the tables, refuses several tables for a one-table format, and hands the file over with its note', async () => {
    const c = fake({tables: jest.fn().mockResolvedValue(tables), exportTables: jest.fn().mockResolvedValue(answer)});
    const download = jest.fn();
    render(<Panel client={c} connections={connections} download={download} />);
    fireEvent.click(screen.getByRole('tab', {name: 'Export'}));
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'List the tables'}));
    fireEvent.click(await screen.findByLabelText('people (2 columns)'));
    fireEvent.click(screen.getByLabelText('pets (1 columns)'));
    expect(screen.getByRole('button', {name: 'Export'})).toBeDisabled();
    expect(screen.getByText(/holds one table/)).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText('pets (1 columns)'));
    fireEvent.click(screen.getByRole('button', {name: 'Export'}));
    await waitFor(() => expect(c.exportTables).toHaveBeenCalledWith({side: {sid: 1, database_target_id: null}, tables: [{table: 'people'}], format: 'csv', max_rows: 100000, structure: false}));
    expect(await screen.findByText(/people.csv: 1 row\(s\), 5 bytes./)).toBeInTheDocument();
    expect(screen.getByText(/stop at the row limit/)).toBeInTheDocument();
    expect(download).toHaveBeenCalledWith(answer);
  });
  it('does not offer the export without the permission', async () => {
    const c = fake({tables: jest.fn().mockResolvedValue({...tables, can_export: false})});
    render(<Panel client={c} connections={connections} />);
    fireEvent.click(screen.getByRole('tab', {name: 'Export'}));
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'List the tables'}));
    fireEvent.click(await screen.findByLabelText('people (2 columns)'));
    expect(screen.getByRole('button', {name: 'Export'})).toBeDisabled();
    expect(screen.getByText(/needs the permission/)).toBeInTheDocument();
  });
});

describe('MoveDataPanel transfer', () => {
  const connectionsTwo = [{id: 'c1', serverId: 1, label: 'Shop', engine: 'SQLite 3'}, {id: 'c2', serverId: 2, label: 'Warehouse', engine: 'PostgreSQL 18'}];
  const tables = {tables: [{table: 'people', columns: [{name: 'id'}]}]};
  const plan = (over = {}) => ({source_engine: 'sqlite', target_engine: 'postgresql', rows: 31, atomic: true, can_run: true, can_transfer: true, limit: 1000000, not_carried: ['indexes', 'default values'],
    lossy: [{column: 'people.born', source_type: 'date', type: 'text', reason: 'SQLite has no date type.'}], needs_type: [],
    tables: [{table: 'people', mode: 'create', lossy: [], needs_type: [], columns: [{name: 'id', source_type: 'integer', type: 'integer'}, {name: 'area', source_type: 'geometry', type: null}]}], ...over});
  async function plan_it(c) {
    render(<Panel client={c} connections={connectionsTwo} />);
    fireEvent.click(screen.getByRole('tab', {name: 'Transfer'}));
    choose('From database', 'Shop');
    choose('To database', 'Warehouse');
    fireEvent.click(screen.getByRole('button', {name: 'List the source tables'}));
    fireEvent.click(await screen.findByLabelText('people (1 columns)'));
    fireEvent.click(screen.getByRole('button', {name: 'Plan the transfer'}));
    await screen.findByText(/31 row\(s\) from 1 table\(s\)/);
  }
  it('plans first, lists what is lost and what is not carried, sends a chosen type and needs the target name typed', async () => {
    const c = fake({tables: jest.fn().mockResolvedValue(tables), transferPlan: jest.fn().mockResolvedValue(plan()),
      transferRun: jest.fn().mockResolvedValue({outcome: 'ok', note: 'The tables were written in one transaction.', tables: [{table: 'people', rows: 31}]})});
    await plan_it(c);
    expect(screen.getByText('people.born: date → text. SQLite has no date type.')).toBeInTheDocument();
    expect(screen.getByText(/Not carried: indexes, default values/)).toBeInTheDocument();
    expect(c.transferRun).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText('people.area (geometry)'), {target: {value: 'text'}});
    fireEvent.click(screen.getByRole('button', {name: 'Plan again with these types'}));
    await waitFor(() => expect(c.transferPlan).toHaveBeenLastCalledWith(expect.objectContaining({tables: ['people'], types: {'people.area': 'text'}, append: false})));
    const go = screen.getByRole('button', {name: 'Transfer', hidden: false, description: ''});
    expect(go).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name of the target database to confirm'), {target: {value: 'Warehouse'}});
    fireEvent.click(screen.getAllByRole('button', {name: 'Transfer'}).pop());
    await waitFor(() => expect(c.transferRun).toHaveBeenCalledWith(expect.objectContaining({label: 'Warehouse', typed: 'Warehouse'})));
    expect(await screen.findByText('Transferred')).toBeInTheDocument();
  });
  it('cannot run while a type must be chosen, and shows an unknown outcome as unknown', async () => {
    const c = fake({tables: jest.fn().mockResolvedValue(tables), transferPlan: jest.fn().mockResolvedValue(plan({can_run: false, needs_type: ['people.area'], atomic: false}))});
    await plan_it(c);
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a type for people.area.');
    expect(screen.getByText(/drops the tables it created/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Type the name of the target database to confirm'), {target: {value: 'Warehouse'}});
    expect(screen.getAllByRole('button', {name: 'Transfer'}).pop()).toBeDisabled();
  });
});
