/*
 * The result policy of a display (docs/ANALYTICS_MODULE.md AN-Q-10, AN-Q-11, AN-RES-01, AN-RES-02): the dialog fields, the accessible data table, and
 * an export offered only for the formats the policy allows.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {DisplayDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/DisplayDialog';
import {DisplayView} from 'sources/cdeadmin_ui/modules/bi_jobs/DisplayView';
import {displayFromState, policyFromState, policyToState, stateFromDisplay} from 'sources/cdeadmin_ui/modules/bi_jobs/jobModel';

jest.mock('sources/cdeadmin_ui/integrations/ddn/DDNViewerSurface', () => ({DDNViewerSurface: () => <div data-testid="viewer" />}));
jest.mock('sources/cdeadmin_ui/integrations/ddn/sharedDesignLibrary', () => ({DesignStoreClient: function DesignStoreClient() {}}));

describe('result policy state', () => {
  it('sends only what differs from the defaults and reads a saved policy back', () => {
    expect(policyFromState(policyToState(undefined))).toEqual({});
    const policy = {redact: ['ssn'], export: {allowed: true, formats: ['csv', 'pdf']}, cache_ttl: 60, page_size: 25};
    expect(policyFromState(policyToState(policy))).toEqual(policy);
    expect(policyFromState({redact: [], exportAllowed: true, exportFormats: [], cacheTtl: 300, pageSize: 100})).toEqual({});   // allowed with no format is not sent
    const display = {name: 'D', datasources: ['orders'], chart_type: 'table', result_policy: policy};
    expect(displayFromState(stateFromDisplay(display)).result_policy).toEqual(policy);
    expect(displayFromState(stateFromDisplay({...display, result_policy: undefined}))).not.toHaveProperty('result_policy');
  });
});

describe('display dialog result policy', () => {
  const Dialog = withTheme(DisplayDialog);
  const job = {datasources: [{name: 'orders', mode: 'cached', columns: [{name: 'name'}, {name: 'ssn'}]}]};

  it('shows the export formats only once exports are allowed and saves the policy', () => {
    const onSave = jest.fn();
    render(<Dialog open job={job} display={null} onSave={onSave} onClose={jest.fn()} />);
    fireEvent.change(screen.getByLabelText(/^Name/), {target: {value: 'People'}});
    expect(screen.queryByRole('group', {name: 'Export formats'})).not.toBeInTheDocument();
    fireEvent.click(screen.getByLabelText('Allow readers to export the result'));
    fireEvent.click(screen.getByLabelText('xlsx'));
    fireEvent.change(screen.getByLabelText('Rows per page'), {target: {value: '25'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save display'}));
    expect(onSave.mock.calls[0][0].result_policy).toEqual({export: {allowed: true, formats: ['xlsx']}, page_size: 25});
  });
});

describe('display view', () => {
  const View = withTheme(DisplayView);
  const display = {name: 'People', title: 'People', chart_type: 'table', datasources: ['orders'], result_policy: {export: {allowed: true, formats: ['csv', 'pdf']}}};
  const client = () => ({
    displayDdn: jest.fn().mockResolvedValue({ddn_text: 'x', row_count: 2, category: null}),
    displayDetail: jest.fn().mockResolvedValue({columns: ['name', 'amount'], rows: [['Ada', 5], ['Bo', null]], row_count: 2, truncated: false}),
    exportDisplay: jest.fn().mockResolvedValue({filename: 'People.csv', mime: 'text/csv', content_b64: btoa('name\nAda')}),
  });

  it('offers an accessible data table of the same rows under the same filters', async () => {
    const api = client();
    render(<View client={api} jobId="j1" display={display} filters={{region: ['EMEA']}} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Show as a data table'}));
    const table = await screen.findByRole('table', {name: 'People: data table'});
    expect(table).toBeInTheDocument();
    expect(screen.getByRole('columnheader', {name: 'name'})).toBeInTheDocument();
    expect(screen.getByRole('cell', {name: 'Ada'})).toBeInTheDocument();
    expect(api.displayDetail).toHaveBeenCalledWith('j1', 'People', {region: ['EMEA']}, 200);
    fireEvent.click(screen.getByRole('button', {name: 'Hide the data table'}));
    expect(screen.queryByRole('table', {name: 'People: data table'})).not.toBeInTheDocument();
  });

  it('offers an export only in the allowed formats and downloads what the server returns; no policy, no export', async () => {
    const api = client();
    URL.createObjectURL = jest.fn(() => 'blob:x');
    URL.revokeObjectURL = jest.fn();
    const click = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});     // jsdom cannot navigate to a download
    const {unmount} = render(<View client={api} jobId="j1" display={display} filters={{}} />);
    expect(await screen.findByRole('button', {name: 'Export as csv'})).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Export as pdf'})).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Export as xlsx'})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Export as csv'}));
    await waitFor(() => expect(api.exportDisplay).toHaveBeenCalledWith('j1', 'People', 'csv', {}));
    await waitFor(() => expect(click).toHaveBeenCalled());
    click.mockRestore();
    unmount();
    render(<View client={api} jobId="j1" display={{...display, result_policy: undefined}} filters={{}} />);
    await screen.findByRole('button', {name: 'Show as a data table'});
    expect(screen.queryByRole('button', {name: /^Export as/})).not.toBeInTheDocument();
  });

  it('shows what the server refused', async () => {
    const api = client();
    api.exportDisplay.mockRejectedValue(new Error('export is off for this display, or not in this format'));
    render(<View client={api} jobId="j1" display={display} filters={{}} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Export as csv'}));
    expect(await screen.findByText('export is off for this display, or not in this format')).toBeInTheDocument();
  });
});

describe('number formats and date grain', () => {
  const {CURRENCIES, currencyOfPrefix, optionsFromState, optionsToState} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');

  it('offers a wide currency list and finds a currency again only when its symbol is unique', () => {
    expect(CURRENCIES.length).toBeGreaterThan(15);
    expect(CURRENCIES.find((c) => c.code === 'JPY')).toMatchObject({symbol: '¥', decimals: 0});
    expect(currencyOfPrefix('€')).toBe('EUR');
    expect(currencyOfPrefix('kr ')).toBe('');                                        // SEK, NOK and DKK share it: not guessed
    expect(currencyOfPrefix('')).toBe('');
  });

  it('sends a date grain only when it is not the automatic one, and reads it back', () => {
    expect(optionsFromState({dateGrain: 'month', showValues: true})).toMatchObject({date_grain: 'month'});
    expect(optionsFromState({dateGrain: 'auto', showValues: true})).not.toHaveProperty('date_grain');
    expect(optionsToState({date_grain: 'quarter'}).dateGrain).toBe('quarter');
    expect(optionsToState({}).dateGrain).toBe('auto');
  });
});

describe('display editor undo and redo', () => {
  const Dialog = withTheme(DisplayDialog);
  it('steps back and forward through changes, and a new change after an undo drops what was undone', () => {
    render(<Dialog open job={{datasources: [{name: 'orders', mode: 'cached', columns: [{name: 'a'}]}]}} display={null} onSave={jest.fn()} onClose={jest.fn()} />);
    const name = () => screen.getByLabelText(/^Name/);
    expect(screen.getByRole('button', {name: 'Undo'})).toBeDisabled();
    fireEvent.change(name(), {target: {value: 'One'}});
    fireEvent.change(name(), {target: {value: 'Two'}});
    fireEvent.click(screen.getByRole('button', {name: 'Undo'}));
    expect(name()).toHaveValue('One');
    fireEvent.click(screen.getByRole('button', {name: 'Redo'}));
    expect(name()).toHaveValue('Two');
    fireEvent.click(screen.getByRole('button', {name: 'Undo'}));
    fireEvent.change(name(), {target: {value: 'Three'}});
    expect(screen.getByRole('button', {name: 'Redo'})).toBeDisabled();
  });
});

describe('chart types the host draws', () => {
  const {CHART_TYPES, displayFromState, stateFromDisplay} = require('sources/cdeadmin_ui/modules/bi_jobs/jobModel');
  it('offers combo, waterfall, pareto and bubble, and keeps the size and series columns of a mapping', () => {
    const values = CHART_TYPES.map((t) => t.value);
    ['combo', 'waterfall', 'pareto', 'bubble', 'donut', 'gauge', 'progress', 'number', 'trend', 'row', 'heatmap', 'boxplot', 'treemap', 'funnel'].forEach((t) => expect(values).toContain(t));
    const display = {name: 'B', datasources: ['o'], chart_type: 'bubble', mapping: {x: 'a', y: 'b', size: 'n', series: 's'}};
    expect(displayFromState(stateFromDisplay(display)).mapping).toEqual({x: 'a', y: 'b', size: 'n', series: 's'});
  });
});
