/*
 * The query datasource of the datasource dialog (docs/ANALYTICS_MODULE.md SQ-15, SQ-17, SQ-18): the builder opens from the
 * Source tab, runs on the connection or locally over the job's cached datasources, and its model is what is saved.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {DatasourceDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/DatasourceDialog';

const OPTION_IDS = ['cte', 'where', 'where.or', 'window', 'window.frame', 'window.partition_by', 'window.order_by', 'qualify',
  'aggregate', 'join.inner', 'group_by', 'order_by', 'limit'];

function options() {
  return Object.fromEntries(OPTION_IDS.map((id) => [id, {label: id, available: true, reason: ''}]));
}

const JOB = {
  job_id: 'job1',
  connections: [{connection_ref: '18:main', server_id: 18, label: 'pg / sales', engine: 'PostgreSQL', account_name: 'ro'}],
  datasources: [
    {name: 'sales', mode: 'cached', columns: [{name: 'id'}, {name: 'region'}, {name: 'amount'}]},
    {name: 'notes', mode: 'local', columns: [{name: 'id'}]},
    {name: 'live_orders', mode: 'live', columns: [{name: 'id'}]},
  ],
};

describe('the query datasource', () => {
  const originalHeight = window.innerHeight;
  beforeAll(() => { window.innerHeight = 1800; });
  afterAll(() => { window.innerHeight = originalHeight; });

  function client(local) {
    const builder = (request) => {
      if(request.operation === 'options') {
        return Promise.resolve({runtime_version: local ? 'local' : '18.3', options: options(), relations: [
          {path: ['sales'], kind: 'table', name: 'sales', columns: ['id', 'region', 'amount']}]});
      }
      return Promise.resolve({source: 'SELECT 1', language_profile: 'x'});
    };
    return {
      catalog: jest.fn().mockResolvedValue({objects: []}),
      columns: jest.fn(),
      preview: jest.fn().mockResolvedValue({columns: ['region', 'n'], rows: []}),
      remoteBuilder: jest.fn((serverId, request) => builder(request)),
      localBuilder: jest.fn((jobId, request) => builder(request)),
    };
  }

  function mount(api, extra = {}) {
    const Dialog = withTheme(DatasourceDialog);
    const onSave = jest.fn();
    render(<Dialog open job={JOB} client={api} onSave={onSave} onClose={jest.fn()} {...extra} />);
    return onSave;
  }

  function choose(label, option) {
    fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    fireEvent.click(within(popup).getByRole('option', {name: option}));
  }

  it('builds a query that runs on the connection and saves its model, not SQL text', async () => {
    const api = client(false);
    const onSave = mount(api);
    choose('Object type', 'Query built with the query builder');
    fireEvent.change(screen.getByLabelText('Name in this job'), {target: {value: 'by_region'}});
    fireEvent.click(screen.getByRole('button', {name: 'Build the query...'}));
    await screen.findByRole('combobox', {name: 'Query FROM'});
    expect(api.remoteBuilder).toHaveBeenCalledWith(18, {operation: 'options'});
    fireEvent.click(screen.getByRole('button', {name: 'Use this query'}));
    await waitFor(() => expect(api.preview).toHaveBeenCalled());
    // the result's own column names are read from a preview of one row
    expect(api.preview.mock.calls[0][1]).toMatchObject({object: {kind: 'query', name: 'by_region', model: expect.any(Object)}});
    fireEvent.click(await screen.findByRole('button', {name: 'Save datasource'}));
    const saved = onSave.mock.calls[0][0];
    expect(saved).toMatchObject({name: 'by_region', run: 'remote', connection_ref: '18:main',
      object: {kind: 'query', name: 'by_region', model: {query: {selects: [{from: {source: {relation: ['sales']}}}]}}}});
    expect(saved.columns.map((c) => c.name)).toEqual(['region', 'n']);
    expect(JSON.stringify(saved.object)).not.toMatch(/SELECT/);
  });

  it('runs locally over the cached datasources of the job, with no connection', async () => {
    const api = client(true);
    const onSave = mount(api);
    choose('Object type', 'Query built with the query builder');
    choose('Where the query runs', 'Locally: over cached copies of this job\'s datasources');
    expect(screen.queryByRole('combobox', {name: 'Connection'})).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Name in this job'), {target: {value: 'ranked'}});
    fireEvent.click(screen.getByRole('button', {name: 'Build the query...'}));
    await screen.findByRole('combobox', {name: 'Query FROM'});
    expect(api.localBuilder).toHaveBeenCalledWith('job1', {operation: 'options'});
    fireEvent.click(screen.getByRole('button', {name: 'Use this query'}));
    await waitFor(() => expect(screen.queryByRole('button', {name: 'Use this query'})).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', {name: 'Save datasource'}));
    expect(onSave.mock.calls[0][0]).toMatchObject({name: 'ranked', mode: 'live', run: 'local', connection_ref: '', inputs: [],
      object: {kind: 'query'}});
    expect(api.preview).not.toHaveBeenCalled();
  });
});
