/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {
  USER_DASHBOARD_TILES as TILES, UserDashboard, UserDashboardHost,
  connectionsHealth, dashboardStartMode, dashboardTileView as tileView,
  reduceDashboardMode as reduce, validateDashboardTile as validate,
} from 'sources/cdeadmin_ui';
import {
  allowsActions, allowsEditing, refreshSeconds, showsChrome,
} from 'sources/cdeadmin_ui/user_dashboard/modes';
import {pollSeconds} from 'sources/cdeadmin_ui/user_dashboard/UserDashboardHost';

const AS_OF = '2026-12-03T12:00:00.000000Z';
const tile = (id) => TILES.find((t) => t.id === id);

const connections = (over = {}) => ({
  status: 'ok', as_of: AS_OF, reason: null,
  data: {
    defined: 12, connected: 9, dropped: 1, failed: 0, not_connected: 1,
    needs_verification: 1, engines_in_use: 6, needs_attention: 2,
    by_engine: {mysql: {dropped: 1}},
    items: [{
      id: 'connection:billing', severity: 'warning', message: 'Billing dropped its connection',
      engine: 'mysql', environment_tag: 'Staging', last_error: 'server closed the connection',
      since: '2026-12-03T11:56:00.000000Z', reconnecting: true,
    }],
    ...over,
  },
});

const payload = (over = {}) => ({
  as_of: AS_OF,
  tiles: {
    session: {status: 'ok', as_of: AS_OF, reason: null, data: {
      name: 'D. Calford', session_seconds: 11520, last_sign_in: '2026-12-01T18:00:00.000000Z'}},
    connections: connections(),
    quick_starts: {status: 'ok', as_of: AS_OF, reason: null, data: {actions: [
      {id: 'new_query', title: 'New query', detail: 'In any connection'},
      {id: 'connect', title: 'Connect', detail: 'To a database'}]}},
    my_work: {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'Recent work is not connected to this dashboard yet.'},
    ...over,
  },
});

describe('user dashboard modes', () => {
  it('opens on sign-in and comes back locked after a restart', () => {
    expect(dashboardStartMode({resumed: false})).toBe('open');
    expect(dashboardStartMode({resumed: true})).toBe('locked');
  });

  it('follows rest, lock, minimise and restore', () => {
    let state = {mode: 'open', before: 'open'};
    state = reduce(state, 'rest');
    expect(state.mode).toBe('resting');
    expect(reduce(state, 'activity').mode).toBe('open');
    state = reduce(state, 'lock');
    expect(state.mode).toBe('locked');
    expect(reduce(state, 'rest').mode).toBe('locked');       // only open rests
    expect(reduce(state, 'activity').mode).toBe('locked');   // activity does not unlock
    state = reduce(state, 'minimise');
    expect(state.mode).toBe('minimised');
    expect(reduce(state, 'restore').mode).toBe('locked');    // back to what it was
    expect(reduce({mode: 'open', before: 'open'}, 'minimise').before).toBe('open');
    expect(reduce(reduce({mode: 'open', before: 'open'}, 'minimise'), 'lock').before).toBe('locked');
    expect(reduce({mode: 'locked', before: 'open'}, 'unlock').mode).toBe('open');
    expect(reduce({mode: 'open', before: 'open'}, 'whatever').mode).toBe('open');
  });

  it('allows editing and chrome only when open, and actions not while locked or minimised', () => {
    expect(['open', 'resting', 'locked', 'minimised'].filter(allowsEditing)).toEqual(['open']);
    expect(['open', 'resting', 'locked', 'minimised'].filter(showsChrome)).toEqual(['open']);
    expect(['open', 'resting', 'locked', 'minimised'].filter(allowsActions)).toEqual(['open', 'resting']);
  });

  it('refreshes more slowly the less the window is used', () => {
    const c = tile('connections');
    expect([refreshSeconds(c, 'open'), refreshSeconds(c, 'resting'),
      refreshSeconds(c, 'locked'), refreshSeconds(c, 'minimised')]).toEqual([10, 30, 30, 120]);
    expect(refreshSeconds(c, 'nonsense')).toBeNull();
    expect(pollSeconds('open')).toBe(10);
    expect(pollSeconds('minimised')).toBe(120);
  });
});

describe('the tile contract', () => {
  it('refuses a tile that does not follow it', () => {
    const good = {id: 't', scope: 'local', source: 's', locked: 'full', cost: {openSeconds: 5}};
    expect(validate(good)).toBe(good);
    expect(() => validate({...good, id: undefined})).toThrow(/id/);
    expect(() => validate({...good, scope: 'cloud'})).toThrow(/scope/);
    expect(() => validate({...good, locked: 'visible'})).toThrow(/locked/);
    expect(() => validate({...good, cost: {openSeconds: 0}})).toThrow(/refresh/);
    expect(() => validate({...good, source: undefined})).toThrow(/source/);
  });

  it('starts with the four tiles and the locked defaults of the specification', () => {
    expect(TILES.map((t) => t.id)).toEqual(['session', 'connections', 'quick_starts', 'my_work']);
    expect(Object.fromEntries(TILES.map((t) => [t.id, t.locked]))).toEqual({
      session: 'hidden', connections: 'status', quick_starts: 'hidden', my_work: 'hidden'});
  });

  it('shows a tile as loading, ok, stale or unavailable', () => {
    const c = tile('connections');
    expect(tileView(c, undefined).state).toBe('loading');
    const ok = tileView(c, connections());
    expect([ok.state, ok.asOf, ok.data.defined]).toEqual(['ok', AS_OF, 12]);
    const down = {status: 'unavailable', as_of: '2026-12-03T12:05:00.000000Z', reason: 'down'};
    const stale = tileView(c, down, {lastGood: connections()});
    expect(stale.state).toBe('stale');
    expect(stale.data.defined).toBe(12);                   // the last value, not zero
    expect(stale.asOf).toBe(AS_OF);                        // and when it was true
    const none = tileView(c, down);
    expect([none.state, none.reason, none.data]).toEqual(['unavailable', 'down', undefined]);
  });

  it('leaves out a tile the user may not see, and one that is hidden while locked', () => {
    const guarded = {...tile('my_work'), permission: 'work.view'};
    expect(tileView(guarded, payload().tiles.my_work, {permissions: []})).toBeNull();
    expect(tileView(guarded, payload().tiles.my_work, {permissions: ['work.view']})).not.toBeNull();
    expect(tileView(tile('session'), payload().tiles.session, {mode: 'locked'})).toBeNull();
    expect(tileView(tile('session'), payload().tiles.session, {mode: 'open'})).not.toBeNull();
    // the user may choose to show a hidden tile while locked
    expect(tileView(tile('session'), payload().tiles.session,
      {mode: 'locked', lockedOverride: {session: 'full'}}).data.name).toBe('D. Calford');
  });

  it('keeps only counts and a colour in the locked status view', () => {
    const view = tileView(tile('connections'), connections(), {mode: 'locked'});
    expect(view.locked).toBe(true);
    expect(view.data.items).toEqual([]);
    expect(view.data.by_engine).toBeUndefined();
    expect(JSON.stringify(view.data)).not.toMatch(/Billing|mysql|server closed/);
    expect([view.data.defined, view.data.connected, view.data.health]).toEqual([12, 9, 'warning']);
  });

  it('names the health of the connections from the counts and the items', () => {
    expect(connectionsHealth(null)).toBe('unknown');
    expect(connectionsHealth({defined: 0})).toBe('unknown');
    expect(connectionsHealth({defined: 3, dropped: 0, failed: 0, needs_verification: 0, items: []})).toBe('ok');
    expect(connectionsHealth({defined: 3, dropped: 1, failed: 0, needs_verification: 0, items: []})).toBe('warning');
    expect(connectionsHealth({defined: 3, dropped: 1, items: [{severity: 'critical'}]})).toBe('failed');
  });
});

describe('the user dashboard page', () => {
  const Page = withTheme(UserDashboard);

  it('shows the tiles with their data, attention and the time they were read', () => {
    render(<Page payload={payload()} />);
    expect(screen.getByText('D. Calford')).toBeInTheDocument();
    expect(screen.getByText('3 h 12 m')).toBeInTheDocument();
    expect(screen.getByText('Connections at a glance')).toBeInTheDocument();
    expect(screen.getByText('Billing dropped its connection')).toBeInTheDocument();
    expect(screen.getByText(/server closed the connection/)).toBeInTheDocument();
    expect(screen.getByText(/reconnecting/)).toBeInTheDocument();
    expect(screen.getAllByText(/as of/).length).toBeGreaterThanOrEqual(3);
    // the attention item carries a word and a glyph, not a colour alone
    expect(screen.getByText('WARNING')).toBeInTheDocument();
  });

  it('says a tile is unavailable instead of showing zero or an empty list', () => {
    render(<Page payload={payload()} />);
    expect(screen.getByText(/Recent work is not connected/)).toBeInTheDocument();
    expect(screen.getByText('not available', {exact: false})).toBeInTheDocument();
    expect(screen.queryByText('Nothing recent yet.')).not.toBeInTheDocument();
  });

  it('keeps the last value of a dead source and marks it stale', () => {
    const dead = {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'The connection state could not be read.'};
    render(<Page payload={payload({connections: dead})} lastGood={{connections: connections()}} />);
    expect(screen.getByText('STALE')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
  });

  it('runs a quick start only when the mode allows actions', () => {
    const onAction = jest.fn();
    const {rerender} = render(<Page payload={payload()} onAction={onAction} />);
    fireEvent.click(screen.getByText('New query'));
    expect(onAction).toHaveBeenCalledWith('quick_start', 'new_query');
    rerender(<Page payload={payload()} mode="minimised" onAction={onAction} />);
    expect(screen.getByText('New query').closest('button')).toBeDisabled();
  });

  it('shows the locked view: counts only, no names, and any click asks to unlock', () => {
    const onUnlock = jest.fn();
    render(<Page payload={payload()} mode="locked" onUnlockRequest={onUnlock} />);
    const root = screen.getByRole('button', {name: /Click anywhere to unlock/});
    expect(root).toHaveAttribute('data-mode', 'locked');
    expect(screen.queryByText('D. Calford')).not.toBeInTheDocument();      // the session is hidden
    expect(screen.queryByText('New query')).not.toBeInTheDocument();       // quick starts are hidden
    expect(screen.queryByText(/Billing/)).not.toBeInTheDocument();         // no names
    expect(screen.queryByText(/My work/)).not.toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();                    // the counts stay
    fireEvent.click(root);
    fireEvent.keyDown(root, {key: 'a'});
    expect(onUnlock).toHaveBeenCalledTimes(2);
  });

  it('shows loading before the first answer', () => {
    render(<Page payload={null} />);
    expect(screen.getByText('Loading…')).toBeInTheDocument();
  });
});

describe('the host', () => {
  const Host = withTheme(UserDashboardHost);
  const noTimers = {setIntervalFn: jest.fn(() => 1), clearIntervalFn: jest.fn()};

  it('loads the summary and draws it', async () => {
    const client = {summary: jest.fn().mockResolvedValue(payload())};
    render(<Host client={client} {...noTimers} />);
    expect(await screen.findByText('D. Calford')).toBeInTheDocument();
    expect(client.summary).toHaveBeenCalledTimes(1);
  });

  it('polls at the rate of its mode and stops when it goes away', async () => {
    const client = {summary: jest.fn().mockResolvedValue(payload())};
    const setIntervalFn = jest.fn(() => 7);
    const clearIntervalFn = jest.fn();
    const {unmount} = render(<Host client={client} mode="locked" setIntervalFn={setIntervalFn}
      clearIntervalFn={clearIntervalFn} />);
    await screen.findByText('12');
    expect(setIntervalFn).toHaveBeenCalledWith(expect.any(Function), 30000);
    unmount();
    expect(clearIntervalFn).toHaveBeenCalledWith(7);
  });

  it('keeps the last good data, marked stale, when a later answer fails', async () => {
    const client = {summary: jest.fn()
      .mockResolvedValueOnce(payload())
      .mockRejectedValueOnce(new Error('network'))};
    let tick;
    const setIntervalFn = jest.fn((fn) => { tick = fn; return 1; });
    render(<Host client={client} setIntervalFn={setIntervalFn} clearIntervalFn={jest.fn()} />);
    await screen.findByText('12');
    await act(async () => { await tick(); });
    await waitFor(() => expect(screen.getAllByText('STALE').length).toBeGreaterThan(0));
    expect(screen.getByText('12')).toBeInTheDocument();       // not zero
  });
});

describe('the shell wiring', () => {
  it('passes the dashboard to the shell provider and maps each quick start to an application', () => {
    const fs = require('fs');
    const path = require('path');
    const browser = fs.readFileSync(path.join(__dirname, '../../../pgadmin/static/js/BrowserComponent.jsx'), 'utf8');
    expect(browser).toContain('userDashboard={<ShellUserDashboard />}');
    const {QUICK_START_APPS} = require('sources/cdeadmin_ui/user_dashboard/ShellUserDashboard');
    const shell = fs.readFileSync(path.join(__dirname, '../../../pgadmin/static/js/cdeadmin_ui/shell/ProjectShell.jsx'), 'utf8');
    Object.values(QUICK_START_APPS).forEach((appId) => {
      expect(shell).toContain(`id: '${appId}'`);
    });
  });
});
