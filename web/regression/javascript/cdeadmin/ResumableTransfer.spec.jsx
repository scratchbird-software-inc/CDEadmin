/*
 * Large transfers in chunks (docs/DATA_DEVELOPER.md DD-IO-04): keys per table, start, carry on with progress, stop, and settling an unknown chunk only as the evidence allows.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import ResumableTransfer from 'sources/cdeadmin_ui/modules/data_developer/ResumableTransfer';

const Block = withTheme(ResumableTransfer);
const prog = (over = {}) => ({id: 'j1', label: 'Mirror', rows: 0, total: 250, percent: 0, status: 'in_progress', note: '', chunk: 100,
  tables: [{table: 'people', rows: 0, total: 250, state: 'pending', error: null, pending: null}], ...over});
const client = (over = {}) => ({resumableJobs: jest.fn().mockResolvedValue({items: []}), resumableStart: jest.fn().mockResolvedValue(prog()), resumableStep: jest.fn(), resumableSettle: jest.fn(),
  resumableAbandon: jest.fn().mockResolvedValue({}), resumableJob: jest.fn(), ...over});
const props = (c) => ({client: c, tables: [{table: 'people'}], request: (extra) => ({tables: ['people'], ...extra}), label: 'Mirror', typed: 'Mirror', canTransfer: true});

describe('ResumableTransfer', () => {
  it('starts with each table\'s key, then carries on step by step showing progress until it is done', async () => {
    const steps = [prog({rows: 100, percent: 40}), prog({rows: 200, percent: 80}), prog({rows: 250, percent: 100, status: 'done', note: 'Every table was copied and the counts match.'})];
    const c = client({resumableStep: jest.fn().mockImplementation(() => Promise.resolve(steps.shift()))});
    render(<Block {...props(c)} />);
    const start = screen.getByRole('button', {name: 'Start a transfer in chunks'});
    expect(start).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Key columns of people'), {target: {value: 'id'}});
    fireEvent.click(start);
    await waitFor(() => expect(c.resumableStart).toHaveBeenCalledWith({tables: ['people'], label: 'Mirror', typed: 'Mirror', keys: {people: ['id']}, chunk: 5000}));
    fireEvent.click(await screen.findByRole('button', {name: 'Copy'}));
    expect(await screen.findByText(/Every table was copied and the counts match./)).toBeInTheDocument();
    expect(c.resumableStep).toHaveBeenCalledTimes(3);
    expect(screen.getByText('Mirror: 100% (250 of 250 rows)')).toBeInTheDocument();
  });
  it('stops after the chunk it is on when asked, and carries on later', async () => {
    let release;
    const c = client({resumableStart: jest.fn().mockResolvedValue(prog({rows: 100, percent: 40})),
      resumableStep: jest.fn().mockImplementation(() => new Promise((resolve) => { release = () => resolve(prog({rows: 200, percent: 80})); }))});
    render(<Block {...props(c)} />);
    fireEvent.change(screen.getByLabelText('Key columns of people'), {target: {value: 'id'}});
    fireEvent.click(screen.getByRole('button', {name: 'Start a transfer in chunks'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Carry on'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Stop after this chunk'}));
    release();
    expect(await screen.findByText('Mirror: 80% (200 of 250 rows)')).toBeInTheDocument();
    expect(c.resumableStep).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByRole('button', {name: 'Carry on'})).not.toBeDisabled());
  });
  it('lets an unknown chunk be settled only the way the count says', async () => {
    const unknown = prog({rows: 100, percent: 40, status: 'unknown', note: 'A chunk has an unknown outcome.', tables: [{table: 'people', rows: 100, total: 250, state: 'unknown', error: {message: 'link lost'}, pending: 100}]});
    const c = client({resumableStart: jest.fn().mockResolvedValue(unknown),
      resumableSettle: jest.fn().mockImplementation((id, table, decision) => Promise.resolve(decision ? prog({rows: 200, percent: 80}) : {evidence: {table, target_rows: 200, if_not_applied: 100, if_applied: 200, matches: 'applied'}}))});
    render(<Block {...props(c)} />);
    fireEvent.change(screen.getByLabelText('Key columns of people'), {target: {value: 'id'}});
    fireEvent.click(screen.getByRole('button', {name: 'Start a transfer in chunks'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Check what the target holds for people'}));
    expect(await screen.findByText(/The target holds 200 new rows. Not written would leave 100; written would leave 200./)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Settle: the chunk was not written'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Settle: the chunk was written'}));
    await waitFor(() => expect(c.resumableSettle).toHaveBeenLastCalledWith('j1', 'people', 'applied'));
    expect(await screen.findByText('Mirror: 80% (200 of 250 rows)')).toBeInTheDocument();
  });
  it('offers a stopped transfer from the list to open again', async () => {
    const c = client({resumableJobs: jest.fn().mockResolvedValue({items: [{id: 'j9', label: 'Old copy', status: 'in_progress'}]}), resumableJob: jest.fn().mockResolvedValue(prog({id: 'j9', label: 'Old copy', rows: 100, percent: 40}))});
    render(<Block {...props(c)} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open Old copy'}));
    expect(await screen.findByText('Old copy: 40% (100 of 250 rows)')).toBeInTheDocument();
    expect(c.resumableJob).toHaveBeenCalledWith('j9');
  });
});
