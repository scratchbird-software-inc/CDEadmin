/*
 * The data dictionary screen (docs/DESIGN_PLANNING.md DP-DOC-01, 02, 06): the model's tables and columns, editing a description and saving only what changed, the history of one element,
 * the differences with a chosen database, and the comment plan sent to review. Every answer is the host's, mocked here.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/editors/SQLConnections', () => ({
  useSQLConnections: () => ({entries: [{id: 'c1', label: 'Shop', engine: 'postgresql', endpointUrl: '/ep/1', databaseTargetId: 't1', baseEndpointUrl: '/ep/1'}], selected: 'c1'}),
}));
jest.mock('sources/cdeadmin_ui/integrations/ddn/catalogModel', () => ({
  readCatalogModel: jest.fn().mockResolvedValue({tables: [{name: 'customers', kind: 'table', fields: [{name: 'email', datatype: 'TEXT', nullable: true}]}, {name: 'v', kind: 'view', fields: []}]}),
}));

import DataDictionary from 'sources/cdeadmin_ui/modules/design_planning/DataDictionary';
import {applyDraft, comparable, countUnsaved, filterRows} from 'sources/cdeadmin_ui/modules/design_planning/dictionaryModel';

const Screen = withTheme(DataDictionary);
const ROWS = [
  {level: 'physical', kind: 'table', element_id: 't1', table_id: 't1', table: 'customers', name: 'customers', datatype: '', description: 'People who buy.', owner: '', sensitivity: ''},
  {level: 'physical', kind: 'column', element_id: 'c1', table_id: 't1', table: 'customers', name: 'email', datatype: 'VARCHAR(255)', nullable: false, pk: false, unique: false, references: '', description: '', owner: '', sensitivity: ''},
];
const READ = {version: 3, head_version: 3, rows: ROWS, counts: {tables: 1, columns: 1, described: 1, undescribed: 1, owned: 0, labelled: 0}, sensitivity_labels: ['public', 'personal']};
const client = (over = {}) => ({
  listAllDesigns: jest.fn().mockResolvedValue([{id: 'm1', project_id: 'p1', kind: 'erd', name: 'Shop model'}]),
  erdDictionary: jest.fn(async (_p, _d, body) => ({read: READ, save: {saved: 1}, history: {changes: [{version: 3, saved_at: 'x', actor_id: 7, before: {description: '', owner: '', sensitivity: ''}, after: {description: 'Mail', owner: 'CS', sensitivity: ''}}]},
    compare: {note: null, differences: [{kind: 'type_differs', table: 'customers', column: 'email', model: 'VARCHAR(255)', database: 'TEXT', message: 'The type differs.'}]},
    plan: {statements: [{statement: 'COMMENT ON TABLE "customers" IS \'People who buy.\';'}], refused: [{table: 'customers', column: 'email', reason: 'a reason'}], migration_sql: 'COMMENT ON TABLE "customers" IS \'People who buy.\';', note: 'Review first.'},
    submit_review: {statement_count: 1, stage: 'awaiting_approval'}}[body.action])),
  ...over,
});

describe('the dictionary model', () => {
  it('counts only real changes, filters, and passes the host only tables with their columns', () => {
    expect(countUnsaved(ROWS, {c1: {description: ''}})).toBe(0);
    expect(countUnsaved(ROWS, {c1: {description: 'Mail'}, t1: {owner: 'x'}})).toBe(2);
    expect(applyDraft(ROWS, {c1: {owner: 'CS'}})[1].owner).toBe('CS');
    expect(filterRows(ROWS, {only: 'undescribed'}).map((r) => r.element_id)).toEqual(['c1']);
    expect(filterRows(ROWS, {query: 'EMAIL'}).map((r) => r.element_id)).toEqual(['c1']);
    expect(comparable([{name: 'a', kind: 'table', fields: [{name: 'x', datatype: 'INT', pk: true}]}, {name: 'v', kind: 'view', fields: []}])).toEqual([{name: 'a', columns: [{name: 'x', datatype: 'INT', nullable: false}]}]);
  });
});

describe('DataDictionary', () => {
  it('shows the model, saves only what was typed with the version it read, and shows the history of one element', async () => {
    const c = client();
    render(<Screen client={c} />);
    expect(await screen.findByText('email')).toBeInTheDocument();
    expect(screen.getByLabelText('Coverage')).toHaveTextContent('1 tables, 1 columns: 1 described, 1 not described');
    const save = screen.getByRole('button', {name: /Save the descriptions/});
    expect(save).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Description of customers.email'), {target: {value: 'The mail address.'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save the descriptions (1)'}));
    await waitFor(() => expect(c.erdDictionary).toHaveBeenCalledWith('p1', 'm1', {action: 'save', entries: {c1: {description: 'The mail address.', owner: '', sensitivity: ''}}, expected_head_version: 3}));
    await waitFor(() => expect(screen.getByRole('button', {name: /Save the descriptions/})).toBeDisabled());     // the read after the save is done
    fireEvent.click(screen.getAllByRole('button', {name: 'History'})[1]);
    expect(await screen.findByText(/by user 7/)).toBeInTheDocument();
  });

  it('shows a refusal in words and compares and plans against the chosen connected database', async () => {
    const c = client();
    render(<Screen client={c} />);
    await screen.findByText('email');
    fireEvent.change(screen.getByLabelText('Find'), {target: {value: 'zzz'}});
    expect(screen.getByText('Nothing matches.')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Find'), {target: {value: ''}});
    fireEvent.click(screen.getByLabelText('Database'));
    fireEvent.click(await screen.findByRole('option', {name: 'postgresql: Shop'}));
    fireEvent.click(screen.getByRole('button', {name: 'Compare'}));
    expect(await screen.findByText(/The type differs\. Model: “VARCHAR\(255\)”\. Database: “TEXT”/)).toBeInTheDocument();
    expect(c.erdDictionary).toHaveBeenCalledWith('p1', 'm1', {action: 'compare', catalog_tables: [{name: 'customers', columns: [{name: 'email', datatype: 'TEXT', nullable: true}]}]});
    fireEvent.click(screen.getByRole('button', {name: 'Plan the comments'}));
    expect(await screen.findByLabelText('Statements')).toHaveTextContent('COMMENT ON TABLE');
    expect(within(screen.getByLabelText('Not written')).getByText(/a reason/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Send to review'}));
    expect(await screen.findByRole('status')).toHaveTextContent('waiting for approval. Nothing has been run.');
    expect(c.erdDictionary).toHaveBeenLastCalledWith('p1', 'm1', {action: 'submit_review', target_engine: 'postgresql', endpoint_id: '/ep/1', catalog_tables: expect.any(Array)});
  });

  it('says why when the host refuses', async () => {
    const c = client({erdDictionary: jest.fn().mockRejectedValue({response: {data: {errormsg: 'The sensitivity label must be one of: public.'}}})});
    render(<Screen client={c} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('must be one of');
  });
});
