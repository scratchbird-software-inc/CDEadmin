/*
 * The masked copy screen (docs/DATA_DEVELOPER.md DD-TD-03 to DD-TD-05). The host decides every rule (tools/tests/test_masked_copy*.py);
 * these tests check what the person sees and what the screen asks the host for.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import MaskedCopyWorkspace from 'sources/cdeadmin_ui/modules/data_developer/MaskedCopyWorkspace';

const CONNECTIONS = [
  {id: 'c1', serverId: 11, databaseTargetId: 'db-a', engine: 'SQLite', label: 'Shop / a'},
  {id: 'c2', serverId: 12, databaseTargetId: 'db-b', engine: 'DuckDB', label: 'Copy / b'},
  {id: 'c3', serverId: 13, databaseTargetId: '', engine: 'Redis', label: 'Legacy / x'},
];
const TABLES = [{table: 'customers', columns: [
  {name: 'id', type: 'INTEGER', nullable: false}, {name: 'email', type: 'TEXT', nullable: true}, {name: 'city', type: 'TEXT', nullable: true}]}];

function makeClient(over = {}) {
  return {
    tables: jest.fn().mockResolvedValue({engine: 'sqlite', schema: null, tables: TABLES}),
    suggest: jest.fn().mockResolvedValue({suggestions: [
      {table: 'customers', column: 'email', rule: {rule: 'hash', length: 16}, basis: 'name', reason: 'it looks like an e-mail address'}]}),
    check: jest.fn().mockResolvedValue({outcome: 'planned', rows: 7, tables: [{source: 'customers', target: 'customers', source_rows: 7, target_rows: 0}]}),
    run: jest.fn().mockResolvedValue({outcome: 'ok', committed: true, key_fingerprint: 'abc123def456', report: {statement: 'This copy is not anonymisation.', tables: {
      customers: {source_rows: 7, target_rows: 7, row_counts_match: true, columns: {email: {rule: 'hash', masked: 7}, id: {rule: 'hash', masked: 7}},
        unmasked: [{column: 'city', values_copied_as_they_are: 7}]}}}}),
    ...over,
  };
}

const Workspace = withTheme(MaskedCopyWorkspace);

function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
  fireEvent.click(within(popup).getByRole('option', {name: option}));
}

async function loaded(client) {
  render(<Workspace client={client} connections={CONNECTIONS} />);
  choose('Source', 'SQLite - Shop / a');
  choose('Target', 'DuckDB - Copy / b');
  fireEvent.click(screen.getByRole('button', {name: 'Load tables'}));
  await screen.findByRole('checkbox', {name: 'Copy customers'});
}

describe('MaskedCopyWorkspace', () => {
  it('offers only the engines the host can copy and asks for the source tables by server and database', async () => {
    const client = makeClient();
    render(<Workspace client={client} connections={CONNECTIONS} />);
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Source'}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    expect(within(popup).queryByRole('option', {name: /Redis/})).toBeNull();
    fireEvent.click(within(popup).getByRole('option', {name: 'SQLite - Shop / a'}));
    fireEvent.click(screen.getByRole('button', {name: 'Load tables'}));
    await waitFor(() => expect(client.tables).toHaveBeenCalledWith({sid: 11, database_target_id: 'db-a', schema: null}));
  });

  it('proposes rules with the reason, applies none until accepted, and sends the accepted and chosen rules', async () => {
    const client = makeClient();
    await loaded(client);
    fireEvent.click(screen.getByRole('checkbox', {name: 'Copy customers'}));
    fireEvent.click(screen.getByRole('button', {name: 'Propose rules'}));
    const proposed = await screen.findByRole('region', {name: 'Proposed rules'});
    expect(proposed).toHaveTextContent('customers.email: hash');
    expect(proposed).toHaveTextContent('it looks like an e-mail address');
    expect(client.suggest).toHaveBeenCalledWith({sid: 11, database_target_id: 'db-a', schema: null}, ['customers']);
    fireEvent.click(screen.getByRole('button', {name: 'Copy now'}));
    await waitFor(() => expect(client.run).toHaveBeenCalled());
    expect(client.run.mock.calls[0][0].rules).toEqual({});                            // nothing was accepted, so no rule was sent
    fireEvent.click(within(proposed).getByRole('button', {name: 'Accept customers.email'}));
    choose('Rule for customers.id', 'Hash');                                               // an integer column takes an integer hash
    fireEvent.click(screen.getByRole('button', {name: 'Copy now'}));
    await waitFor(() => expect(client.run).toHaveBeenCalledTimes(2));
    const sent = client.run.mock.calls[1][0];
    expect(sent.rules).toEqual({customers: {email: {rule: 'hash', length: 16}, id: {rule: 'hash', as: 'integer', digits: 9}}});
    expect(sent.source).toEqual({sid: 11, database_target_id: 'db-a', schema: null});
    expect(sent.target).toEqual({sid: 12, database_target_id: 'db-b', schema: null});
    expect(sent.tables).toEqual([{source: 'customers', target: 'customers'}]);
    expect(sent.key_phrase).toBeUndefined();
  });

  it('checks without writing, then shows the report with unmasked columns named and the not-anonymisation statement', async () => {
    const client = makeClient();
    await loaded(client);
    fireEvent.click(screen.getByRole('checkbox', {name: 'Copy customers'}));
    fireEvent.change(screen.getByLabelText('Key phrase (optional)'), {target: {value: 'a long enough phrase'}});
    fireEvent.click(screen.getByRole('button', {name: 'Check'}));
    expect(await screen.findByRole('region', {name: 'Check result'})).toHaveTextContent('7 rows in 1 table. Nothing was written.');
    expect(client.run).not.toHaveBeenCalled();
    expect(client.check.mock.calls[0][0].key_phrase).toBe('a long enough phrase');
    fireEvent.click(screen.getByRole('button', {name: 'Copy now'}));
    const report = await screen.findByRole('region', {name: 'Copy report'});
    expect(report).toHaveTextContent('The copy finished and was committed.');
    expect(report).toHaveTextContent('customers: 7 rows read, 7 written');
    expect(report).toHaveTextContent('Copied as they are (no rule): city');
    expect(report).toHaveTextContent('Key fingerprint abc123def456');
    expect(report).toHaveTextContent('not anonymisation');
    expect(screen.queryByRole('region', {name: 'Check result'})).toBeNull();
  });

  it('shows the host\'s refusal in its own words and a failed copy as kept nothing', async () => {
    const client = makeClient({run: jest.fn().mockRejectedValue({response: {data: {errormsg: 'customers: the target table already has rows.'}}})});
    await loaded(client);
    fireEvent.click(screen.getByRole('checkbox', {name: 'Copy customers'}));
    fireEvent.click(screen.getByRole('button', {name: 'Copy now'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('already has rows');
    client.run.mockResolvedValue({outcome: 'failed', committed: false, error: {error_type: 'IntegrityError', code: '23000'}, report: {tables: {}}});
    fireEvent.click(screen.getByRole('button', {name: 'Copy now'}));
    const report = await screen.findByRole('region', {name: 'Copy report'});
    expect(report).toHaveTextContent('The copy failed; nothing was kept.');
    expect(report).toHaveTextContent('IntegrityError (23000)');
  });

  it('says an unknown outcome plainly and offers Copy only once a source, a target and a table are chosen', async () => {
    const client = makeClient({run: jest.fn().mockResolvedValue({outcome: 'unknown', committed: false, error: {error_type: 'OperationalError'}, report: {tables: {}}})});
    render(<Workspace client={client} connections={CONNECTIONS} />);
    expect(screen.queryByRole('button', {name: 'Copy now'})).toBeNull();
    choose('Source', 'SQLite - Shop / a');
    choose('Target', 'DuckDB - Copy / b');
    fireEvent.click(screen.getByRole('button', {name: 'Load tables'}));
    fireEvent.click(await screen.findByRole('checkbox', {name: 'Copy customers'}));
    fireEvent.click(screen.getByRole('button', {name: 'Copy now'}));
    expect(await screen.findByRole('region', {name: 'Copy report'})).toHaveTextContent('may or may not have been committed');
  });
});

describe('DataDeveloperSurface', () => {
  it('opens on Home and offers the Test data and Masked copy tabs', async () => {
    // eslint-disable-next-line global-require
    const DataDeveloperSurface = require('sources/cdeadmin_ui/modules/data_developer/DataDeveloperSurface').default;
    // eslint-disable-next-line global-require
    require('sources/cdeadmin_ui/modules/data_developer/developerSelection').developerSelection.reset();
    const Surface = withTheme(DataDeveloperSurface);
    render(<Surface client={{...makeClient(), streams: jest.fn().mockResolvedValue({needs_action: [], running: [], idle: [], counts: {needs_action: 0, running: 0, idle: 0}})}} />);
    expect(screen.getByRole('tab', {name: 'Home'})).toHaveAttribute('aria-selected', 'true');
    fireEvent.click(screen.getByRole('tab', {name: 'Masked copy'}));
    expect(screen.getByRole('tab', {name: 'Masked copy'})).toHaveAttribute('aria-selected', 'true');
    expect(await screen.findByText(/This is not anonymisation/)).toBeInTheDocument();
  });
});


describe('TestDataLauncher', () => {
  // eslint-disable-next-line global-require
  const Launcher = withTheme(require('sources/cdeadmin_ui/modules/data_developer/TestDataLauncher').default);

  it('opens the dialog the engine\'s descriptor names for the chosen connected database', async () => {
    const openTool = jest.fn();
    const client = {testDataTool: jest.fn().mockResolvedValue({engine: 'sqlite', tab: 'sqlite-test-data', label: 'Test data'})};
    render(<Launcher client={client} connections={[{id: 'c1', serverId: 11, engine: 'SQLite', label: 'Shop / a', openTool},
      {id: 'c2', serverId: 12, engine: 'DuckDB', label: 'Old', openTool: undefined}]} />);
    expect(screen.getByRole('button', {name: 'Generate test data for Old'})).toBeDisabled();           // registered without a way to open it
    fireEvent.click(screen.getByRole('button', {name: 'Generate test data for Shop / a'}));
    await waitFor(() => expect(openTool).toHaveBeenCalledWith('sqlite-test-data'));
    expect(client.testDataTool).toHaveBeenCalledWith(11);
  });

  it('says so when the engine has no test-data tool, and when nothing is connected', async () => {
    const client = {testDataTool: jest.fn().mockRejectedValue({response: {data: {errormsg: 'This engine has no test-data tool.'}}})};
    const {rerender} = render(<Launcher client={client} connections={[{id: 'c1', serverId: 11, engine: 'Redis', label: 'r', openTool: jest.fn()}]} />);
    fireEvent.click(screen.getByRole('button', {name: 'Generate test data for r'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('no test-data tool');
    rerender(<Launcher client={client} connections={[]} />);
    expect(screen.getByText(/No database is connected/)).toBeInTheDocument();
  });
});
