/*
 * Imported spreadsheets of a report template (docs/REPORTING.md RP-TPL-05): the host reads the sheet, the person sees its first rows, names it and adds it to the template;
 * a data set a block reads cannot be removed. The reading is the host's (tools/tests/test_report_pm_sources.py), mocked here.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SpreadsheetImports from 'sources/cdeadmin_ui/modules/reporting/SpreadsheetImports';

const Panel = withTheme(SpreadsheetImports);
const ANSWER = {sheets: [{name: 'Estate', rows: 3, hidden: false}, {name: 'Old', rows: 2, hidden: true}], name: 'estate', formulas: 0,
  imported: {columns: ['Server', 'Owner'], rows: [['alpha', 'Ann'], ['beta', 'Bob']], file: 'estate.xlsx', sheet: 'Estate', imported_at: '2026-12-28T10:00:00Z'}};
const file = () => new File([new Uint8Array([80, 75, 3, 4])], 'estate.xlsx', {type: 'application/octet-stream'});

describe('SpreadsheetImports', () => {
  it('reads the chosen file through the host, shows the first rows and adds the set under the name given', async () => {
    const client = {importWorkbook: jest.fn().mockResolvedValue(ANSWER)};
    const set = jest.fn();
    render(<Panel client={client} template={{imports: {}, blocks: []}} editable set={set} />);
    fireEvent.change(screen.getByLabelText('Spreadsheet file'), {target: {files: [file()]}});
    expect(await screen.findByTestId('import-preview')).toHaveTextContent('2 rows and 2 columns from sheet Estate');
    expect(client.importWorkbook).toHaveBeenCalledWith({workbook: 'UEsDBA==', filename: 'estate.xlsx', sheet: undefined, taken: []});
    expect(screen.getByText('alpha')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Name of the data set'), {target: {value: 'Estate List'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add to template'}));
    expect(set).toHaveBeenCalledWith({imports: {estate_list: ANSWER.imported}});
  });

  it('says why the host refused a file, and lists a stored set with how it came, keeping one a block reads', async () => {
    const client = {importWorkbook: jest.fn().mockRejectedValue({response: {data: {errormsg: 'The sheet has 3000 rows; a table holds at most 2000.'}}})};
    const set = jest.fn();
    const template = {imports: {owners: ANSWER.imported}, blocks: [{id: 't', type: 'table', source: {kind: 'imported', name: 'owners'}}]};
    render(<Panel client={client} template={template} editable set={set} />);
    expect(screen.getByRole('group', {name: 'Imported spreadsheet owners'})).toHaveTextContent('2 rows, 2 columns, from estate.xlsx, sheet Estate, imported 2026-12-28T10:00:00Z');
    expect(screen.getByRole('button', {name: 'Remove imported spreadsheet owners'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Spreadsheet file'), {target: {files: [file()]}});
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('at most 2000'));
    expect(screen.queryByTestId('import-preview')).toBeNull();
  });

  it('offers no import to a person who cannot edit', () => {
    render(<Panel client={{}} template={{imports: {}, blocks: []}} editable={false} set={jest.fn()} />);
    expect(screen.queryByLabelText('Spreadsheet file')).toBeNull();
  });
});
