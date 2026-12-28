/*
 * The Seed data block of Source control (docs/DATA_DEVELOPER.md DD-GIT-09): choose tables and keys to write as files, plan the files against a database and apply them by key. The host plans,
 * checks and writes; the block shows and never retries.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SeedDataBlock from 'sources/cdeadmin_ui/modules/data_developer/SeedDataBlock';

const Block = withTheme(SeedDataBlock);
const connections = [{id: 'c1', serverId: 1, label: 'Shop', engine: 'SQLite 3'}];
const item = {table: 'countries', path: 'seed/_/countries.jsonl', key: ['code'], columns: ['code', 'name'], rows: 3, problem: null};
const planned = (over = {}) => ({engine: 'sqlite', tables: [{table: 'countries', path: item.path, insert: 1, update: 1, delete: 1, same: 1, left_alone: 0, rejected: [], rejected_count: 0, missing_required: [],
  sample_update: [{key: {code: 'US'}, was: {name: 'USA'}, now: {name: 'United States'}}], ...over}]});
const client = (over = {}) => ({seedList: jest.fn().mockResolvedValue({items: [item]}), seedExport: jest.fn().mockResolvedValue({written: [{path: item.path, rows: 3}]}), seedPlan: jest.fn().mockResolvedValue(planned()),
  seedApply: jest.fn().mockResolvedValue({outcome: 'ok', note: 'The changes were written in one transaction.', counts: [{table: 'countries', inserted: 1, updated: 1, deleted: 1}]}), ...over});
const tables = () => Promise.resolve({tables: [{table: 'countries', columns: []}]});
function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getByRole('listbox')).getByRole('option', {name: option}));
}

describe('SeedDataBlock', () => {
  it('writes the chosen tables with their key and commits', async () => {
    const c = client();
    render(<Block client={c} repository="shop" connections={connections} canWrite canApply tables={tables} />);
    choose('Seed data database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'List the tables'}));
    fireEvent.click(await screen.findByLabelText('countries'));
    fireEvent.change(screen.getByLabelText('Key columns of countries'), {target: {value: 'code'}});
    fireEvent.click(screen.getByRole('button', {name: 'Write the rows to the seed folder and commit'}));
    await waitFor(() => expect(c.seedExport).toHaveBeenCalledWith('shop', {side: {sid: 1, database_target_id: null}, label: 'Shop', tables: [{table: 'countries', key: ['code']}], commit: true, message: 'Seed data'}));
    expect(await screen.findByText('seed/_/countries.jsonl: 3 rows')).toBeInTheDocument();
  });
  it('plans first and applies only with the name typed and a deletion confirmed', async () => {
    const c = client();
    render(<Block client={c} repository="shop" connections={connections} canWrite canApply tables={tables} />);
    choose('Seed data database', 'Shop');
    choose('Rows only in the database', 'Delete them (sync)');
    fireEvent.click(await screen.findByLabelText(/countries · key code · 3 rows/));
    fireEvent.click(screen.getByRole('button', {name: 'Plan the changes to the database'}));
    expect(await screen.findByText(/1 to add, 1 to update, 1 to delete, 1 unchanged, 0 left alone./)).toBeInTheDocument();
    expect(screen.getByText('Update US: name USA → United States')).toBeInTheDocument();
    expect(c.seedApply).not.toHaveBeenCalled();
    const apply = screen.getByRole('button', {name: 'Apply to the database'});
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm'), {target: {value: 'Shop'}});
    expect(apply).toBeDisabled();
    fireEvent.click(screen.getByLabelText('Delete 1 rows that are not in the files'));
    fireEvent.click(apply);
    await waitFor(() => expect(c.seedApply).toHaveBeenCalledWith('shop', {side: {sid: 1, database_target_id: null}, label: 'Shop', state: undefined, mode: 'sync', paths: [item.path], typed: 'Shop', confirm_delete: true}));
    expect(await screen.findByText(/The changes were written in one transaction. countries: 1 added, 1 updated, 1 deleted./)).toBeInTheDocument();
  });
  it('shows rows that do not fit, and offers no apply without the permission', async () => {
    const c = client({seedPlan: jest.fn().mockResolvedValue(planned({rejected_count: 2, rejected: [{row: 1, reason: 'code: The text is longer than the column holds (3 characters).'}]}))});
    render(<Block client={c} repository="shop" connections={connections} canWrite={false} canApply={false} tables={tables} />);
    choose('Seed data database', 'Shop');
    fireEvent.click(await screen.findByLabelText(/countries · key code/));
    fireEvent.click(screen.getByRole('button', {name: 'Plan the changes to the database'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('2 rows of the file do not fit the table: code: The text is longer');
    expect(screen.getByText('Applying seed data needs a permission you do not hold.')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Apply to the database'})).toBeNull();
  });
});
