/*
 * The asset registry grid (docs/PROJECT_MANAGER.md PM-AST-03). The server decides every rule (tools/tests/test_work_store_assets.py);
 * these tests check what the person sees and which calls the grid makes.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import AssetGrid from 'sources/cdeadmin_ui/modules/project_manager/AssetGrid';

const TYPES = [
  {id: 't1', name: 'Server', asset_count: 3, fields: [
    {key: 'owner', label: 'Owner', type: 'person'}, {key: 'expires', label: 'Expires', type: 'date', date_role: 'expiry'}]},
  {id: 't2', name: 'Domain', asset_count: 0, fields: [{key: 'registrar', label: 'Registrar', type: 'text'}]},
];
const asset = (id, name, values = {}, version = 1, state = 'not_tracked') => ({id, name, values, version, status: {state}});

function makeClient(assets) {
  return {
    types: jest.fn().mockResolvedValue(TYPES),
    assets: jest.fn().mockResolvedValue({total: assets.length, limit: 100, offset: 0, assets}),
    update: jest.fn().mockResolvedValue({}), create: jest.fn().mockResolvedValue({}), remove: jest.fn().mockResolvedValue({}),
    bulkPreview: jest.fn().mockResolvedValue({changed: 1, unchanged: 1, assets: [
      {id: 'a1', name: 'alpha', version: 1, changes: {}}, {id: 'a2', name: 'beta', version: 4, changes: {owner: [null, 'ann']}}]}),
    bulkApply: jest.fn().mockResolvedValue({changed: 1, unchanged: 1}),
    exportUrl: (id) => `/cdeadmin/work/asset_types/${id}/export.csv`,
  };
}

const Grid = withTheme(AssetGrid);
const ROWS = () => [asset('a1', 'alpha', {owner: 'ann'}, 1, 'ok'), asset('a2', 'beta', {}, 4, 'expired'), asset('a3', 'gamma', {owner: 'bob'}, 2)];

describe('AssetGrid', () => {
  it('lists the first type with unknown shown as unknown and the status in words', async () => {
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    const table = await screen.findByRole('table', {name: 'Server assets'});
    expect(client.assets).toHaveBeenCalledWith('t1', expect.objectContaining({sort: 'name', offset: 0}));
    expect(within(table).getByText('alpha')).toBeInTheDocument();
    expect(within(table).getByText('Expired')).toBeInTheDocument();
    expect(within(table).getAllByText('Unknown').length).toBeGreaterThan(0);
    expect(screen.getByRole('link', {name: 'Export CSV'})).toHaveAttribute('href', '/cdeadmin/work/asset_types/t1/export.csv');
  });

  it('sorts by a column through the server and flips the direction on a second click', async () => {
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(within(screen.getByRole('columnheader', {name: /^Owner/})).getByRole('button'));
    await waitFor(() => expect(client.assets).toHaveBeenLastCalledWith('t1', expect.objectContaining({sort: 'owner', descending: false})));
    fireEvent.click(within(screen.getByRole('columnheader', {name: /^Owner/})).getByRole('button'));
    await waitFor(() => expect(client.assets).toHaveBeenLastCalledWith('t1', expect.objectContaining({sort: 'owner', descending: true})));
  });

  it('edits a cell and sends the version it read, so a moved asset is refused by the server', async () => {
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(screen.getByRole('button', {name: 'Owner of beta'}));
    const input = screen.getByLabelText('Edit Owner of beta');
    fireEvent.change(input, {target: {value: 'cy'}});
    fireEvent.keyDown(input, {key: 'Enter'});
    await waitFor(() => expect(client.update).toHaveBeenCalledWith('a2', {values: {owner: 'cy'}, expectedVersion: 4}));
  });

  it('shows the server\'s refusal as written when the asset moved', async () => {
    const client = makeClient(ROWS());
    client.update.mockRejectedValue({response: {data: {errormsg: 'This asset changed since you read it (now version 5).'}}});
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(screen.getByRole('button', {name: 'Owner of beta'}));
    const input = screen.getByLabelText('Edit Owner of beta');
    fireEvent.change(input, {target: {value: 'cy'}});
    fireEvent.keyDown(input, {key: 'Enter'});
    expect(await screen.findByRole('alert')).toHaveTextContent('now version 5');
  });

  it('does not call the server when a cell is left unchanged', async () => {
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(screen.getByRole('button', {name: 'Owner of alpha'}));
    fireEvent.keyDown(screen.getByLabelText('Edit Owner of alpha'), {key: 'Enter'});
    expect(client.update).not.toHaveBeenCalled();
  });

  it('pastes a column of lines down the rows from the edited cell', async () => {
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(screen.getByRole('button', {name: 'Owner of alpha'}));
    fireEvent.paste(screen.getByLabelText('Edit Owner of alpha'), {clipboardData: {getData: () => 'x\ny\n'}});
    await waitFor(() => expect(client.update).toHaveBeenCalledTimes(2));
    expect(client.update).toHaveBeenNthCalledWith(1, 'a1', {values: {owner: 'x'}, expectedVersion: 1});
    expect(client.update).toHaveBeenNthCalledWith(2, 'a2', {values: {owner: 'y'}, expectedVersion: 4});
    expect(await screen.findByRole('status')).toHaveTextContent('Pasted 2 values');
  });

  it('previews a fill down before anything is written and applies it with the versions it read', async () => {
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(screen.getByRole('checkbox', {name: 'Select alpha'}));
    fireEvent.click(screen.getByRole('checkbox', {name: 'Select beta'}));
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Fill down'}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    fireEvent.click(within(popup).getByRole('option', {name: 'Owner'}));
    const preview = await screen.findByRole('region', {name: 'Bulk change preview'});
    expect(client.bulkPreview).toHaveBeenCalledWith('t1', ['a1', 'a2'], {owner: 'ann'});
    expect(preview).toHaveTextContent('1 would change');
    expect(client.bulkApply).not.toHaveBeenCalled();
    fireEvent.click(within(preview).getByRole('button', {name: 'Apply to all'}));
    await waitFor(() => expect(client.bulkApply).toHaveBeenCalledWith('t1', ['a1', 'a2'], {owner: 'ann'}, {a1: 1, a2: 4}));
  });

  it('adds an asset by name and deletes the selected ones with the versions read', async () => {
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.change(screen.getByLabelText('New asset name'), {target: {value: 'delta'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add asset'}));
    await waitFor(() => expect(client.create).toHaveBeenCalledWith('t1', 'delta', {}));
    fireEvent.click(screen.getByRole('checkbox', {name: 'Select gamma'}));
    fireEvent.click(screen.getByRole('button', {name: 'Delete selected (1)'}));
    await waitFor(() => expect(client.remove).toHaveBeenCalledWith('a3', 2));
  });

  it('groups the page by status and keeps a saved view in the browser', async () => {
    window.localStorage.clear();
    const client = makeClient(ROWS());
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Group by'}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    fireEvent.click(within(popup).getByRole('option', {name: 'Status'}));
    expect(await screen.findByText('Expired (1)')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Save this view as'), {target: {value: 'by status'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save view'}));
    expect(JSON.parse(window.localStorage.getItem('cdeadmin.assets.views'))['by status']).toMatchObject({typeId: 't1', groupBy: 'status'});
  });

  it('switches type chips and asks for that type', async () => {
    const client = makeClient([]);
    render(<Grid client={client} />);
    await screen.findByRole('table', {name: 'Server assets'});
    fireEvent.click(screen.getByRole('tab', {name: 'Domain (0)'}));
    await waitFor(() => expect(client.assets).toHaveBeenLastCalledWith('t2', expect.anything()));
    expect(await screen.findByText('No assets match.')).toBeInTheDocument();
  });
});

describe('ProjectManagerSurface', () => {
  it('opens on Home, first, and Assets shows the grid', async () => {
    // eslint-disable-next-line global-require
    const ProjectManagerSurface = require('sources/cdeadmin_ui/modules/project_manager/ProjectManagerSurface').default;
    // eslint-disable-next-line global-require
    const {workSelection} = require('sources/cdeadmin_ui/modules/project_manager/workSelection');
    workSelection.reset();
    const Surface = withTheme(ProjectManagerSurface);
    render(<Surface client={makeClient(ROWS())} />);
    expect(await screen.findByTestId('module-home-project-manager')).toBeInTheDocument();
    expect(screen.getAllByRole('tab')[0]).toHaveTextContent('Home');
    expect(screen.getByRole('tab', {name: 'Home'})).toHaveAttribute('aria-selected', 'true');
    fireEvent.click(screen.getByRole('tab', {name: 'Assets'}));
    expect(await screen.findByRole('table', {name: 'Server assets'})).toBeInTheDocument();
    expect(screen.getByRole('tab', {name: 'Assets'})).toHaveAttribute('aria-selected', 'true');
  });
});
