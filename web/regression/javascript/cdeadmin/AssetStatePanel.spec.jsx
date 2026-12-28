/*
 * A database asset's connection and its live state (work_store/asset_state.py decides; mocked here).
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import AssetStatePanel from 'sources/cdeadmin_ui/modules/project_manager/AssetStatePanel';

jest.mock('sources/cdeadmin_ui/primitives/Choice', () => ({
  __esModule: true,
  Select: ({label, value, options, onChange}) => (
    <label>{label}<select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>),
}));

const Panel = withTheme(AssetStatePanel);
const linked = {asset_id: 'a1', linked: true, connection_id: 'c1', connection_name: 'Orders PG', engine: 'postgresql', environment: 'Production', state: 'dropped',
  last_check: {at: '2026-12-28T10:00:00Z', up: false, state: 'dropped', message: 'The connection did not start: OperationalError'}};
const client = (over = {}) => ({
  assetState: jest.fn().mockResolvedValue(linked),
  assetConnections: jest.fn().mockResolvedValue([{connectionId: 'c1', name: 'Orders PG', engine: 'postgresql'}, {connectionId: 'c2', name: 'Ledger', engine: 'firebird'}]),
  linkConnection: jest.fn().mockResolvedValue({...linked, connection_id: 'c2', connection_name: 'Ledger', state: 'connected', last_check: null}),
  unlinkConnection: jest.fn().mockResolvedValue({}), checkAsset: jest.fn().mockResolvedValue({...linked, state: 'connected', last_check: {at: 'now', up: true, state: 'connected', message: ''}}),
  ...over,
});

describe('AssetStatePanel', () => {
  it('shows the connection, its live state and the last check with why it was not up', async () => {
    render(<Panel client={client()} assetId="a1" />);
    const line = await screen.findByRole('status');
    expect(line).toHaveTextContent('Orders PG · postgresql · Production · Dropped');
    expect(line).toHaveTextContent('not up (The connection did not start: OperationalError)');
  });

  it('checks now and shows the new state', async () => {
    const c = client();
    render(<Panel client={c} assetId="a1" />);
    fireEvent.click(await screen.findByRole('button', {name: 'Check now'}));
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Connected'));
    expect(c.checkAsset).toHaveBeenCalledWith('a1');
  });

  it('says not linked, offers the person\'s connections, and links the one chosen', async () => {
    const c = client({assetState: jest.fn().mockResolvedValue({asset_id: 'a1', linked: false, state: 'unlinked', last_check: null})});
    render(<Panel client={c} assetId="a1" />);
    expect(await screen.findByRole('status')).toHaveTextContent('Not linked');
    expect(screen.queryByRole('button', {name: 'Check now'})).toBeNull();
    fireEvent.change(await screen.findByLabelText('Link to a connection'), {target: {value: 'c2'}});
    fireEvent.click(screen.getByRole('button', {name: 'Link'}));
    await waitFor(() => expect(c.linkConnection).toHaveBeenCalledWith('a1', 'c2'));
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Ledger'));
  });

  it('shows a refusal as the host wrote it', async () => {
    const c = client({checkAsset: jest.fn().mockRejectedValue({response: {data: {errormsg: 'That asset is not linked to a connection.'}}})});
    render(<Panel client={c} assetId="a1" />);
    fireEvent.click(await screen.findByRole('button', {name: 'Check now'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('not linked');
  });
});
