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
      run: jest.fn().mockResolvedValue({outcome: 'unknown', written: null, skipped: 0, note: 'The outcome is unknown. Robin has not retried and will not.'})});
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
