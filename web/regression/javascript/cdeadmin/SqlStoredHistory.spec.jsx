import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import '@testing-library/jest-dom';
import SqlStoredHistory from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlStoredHistory';
import {withTheme} from '../fake_theme';

describe('SQL history of the provider-workspace console (the one history, HIS-01 to HIS-05)', () => {
  const Component = withTheme(SqlStoredHistory);
  const response = {policy: {capture_source: true, retention_days: 30, max_records: 500},
    entries: [{entry_id: 'one', created_at: 100, kind: 'statement', request_state: 'accepted', source: 'select 1', status: 'ok',
      elapsed_ms: 5, rows_affected: 3},
    {entry_id: 'secret', created_at: 90, kind: 'statement', request_state: 'accepted', source: null, source_omitted_reason: 'Sensitive source omitted'},
    {entry_id: 'two', created_at: 80, kind: 'statement', request_state: 'request-error', source: 'select 2'}]};

  it('reads only on request, loads text without executing, and shows outcome and rows affected', async () => {
    const post = jest.fn().mockResolvedValue(response), onLoad = jest.fn();
    render(<Component post={post} databaseTargetId="db" dialect={3} onLoad={onLoad} />);
    expect(post).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('SQL history'));
    await screen.findByText('select 1');
    expect(post).toHaveBeenCalledWith({action: 'query_history_read', request: {database_target_id: 'db', client_sql_dialect: 3, search: ''}});
    expect(screen.getByText(/3 rows affected/)).toBeInTheDocument();
    expect(screen.getByText(/SQL not kept \(Sensitive source omitted\)/)).toBeInTheDocument();
    expect(screen.getByText(/Failed/)).toBeInTheDocument();       // a request error is an outcome of the entry
    fireEvent.click(screen.getAllByText('Replace Editor')[0]);
    expect(onLoad).toHaveBeenCalledWith('select 1');
    expect(post).toHaveBeenCalledTimes(1);
  });

  it('sends no dialect for an engine without one, and inserts rather than replaces on request', async () => {
    const post = jest.fn().mockResolvedValue(response), onLoad = jest.fn(), onInsert = jest.fn();
    render(<Component post={post} databaseTargetId="mysql-target" onLoad={onLoad} onInsert={onInsert} />);
    fireEvent.click(screen.getByText('SQL history'));
    await screen.findByText('select 1');
    expect(post).toHaveBeenCalledWith({action: 'query_history_read', request: {database_target_id: 'mysql-target', search: ''}});
    fireEvent.click(screen.getAllByText('Insert')[0]);
    expect(onInsert).toHaveBeenCalledWith('select 1');
    expect(onLoad).not.toHaveBeenCalled();
  });

  it('removes one entry, saves the policy and requires confirmation to clear the scope', async () => {
    const post = jest.fn().mockResolvedValue(response);
    render(<Component post={post} databaseTargetId="db" dialect={1} onLoad={jest.fn()} />);
    fireEvent.click(screen.getByText('SQL history'));
    await screen.findByText('select 1');
    fireEvent.click(screen.getAllByText('Remove')[0]);
    await waitFor(() => expect(post).toHaveBeenCalledWith({action: 'query_history_remove', request: {
      database_target_id: 'db', client_sql_dialect: 1, entry_id: 'one'}}));
    await waitFor(() => expect(screen.getByText('Save history settings')).toBeEnabled());
    fireEvent.click(screen.getByText('Save history settings'));
    await waitFor(() => expect(post).toHaveBeenCalledWith({action: 'query_history_configure', request: expect.objectContaining({
      database_target_id: 'db', client_sql_dialect: 1, policy: expect.objectContaining({capture_source: true})})}));
    await waitFor(() => expect(screen.getByText('Remove all history')).toBeDisabled());
    fireEvent.click(screen.getByLabelText('Confirm removing all history of this database'));
    fireEvent.click(screen.getByText('Remove all history'));
    await waitFor(() => expect(post).toHaveBeenCalledWith({action: 'query_history_clear', request: {
      database_target_id: 'db', client_sql_dialect: 1, confirmed: true}}));
  });
});
