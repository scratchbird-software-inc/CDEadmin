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
    defined: 12, sessions_reported: true, connected: 9, dropped: 1, failed: 0, not_connected: 1,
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

  it('allows editing, chrome and actions only when open', () => {
    expect(['open', 'resting', 'locked', 'minimised'].filter(allowsEditing)).toEqual(['open']);
    expect(['open', 'resting', 'locked', 'minimised'].filter(showsChrome)).toEqual(['open']);
    expect(['open', 'resting', 'locked', 'minimised'].filter(allowsActions)).toEqual(['open']);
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

  it('starts with the standard tiles, in order, and the locked defaults of the specification', () => {
    expect(TILES.map((t) => t.id)).toEqual([
      'session', 'connections', 'attention', 'running_now', 'database_health', 'machines', 'my_work', 'on_call',
      'incidents', 'change_in_flight', 'quick_starts', 'organisation']);
    expect(Object.fromEntries(TILES.map((t) => [t.id, t.locked]))).toEqual({
      session: 'hidden', connections: 'status', attention: 'status', running_now: 'status', database_health: 'status',
      machines: 'status', my_work: 'hidden', on_call: 'hidden', incidents: 'hidden', change_in_flight: 'hidden',
      quick_starts: 'hidden', organisation: 'status'});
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

  it('lists favourites and recently used connections, and opens one on a click', () => {
    const base = payload();
    const withWork = {...base, tiles: {...base.tiles, my_work: {
      status: 'ok', as_of: AS_OF, data: {recent: [
        {kind: 'favourite_connection', title: 'Main ledger', engine: 'firebird', connection_id: 'c1'},
        {kind: 'recent_connection', title: 'Local demo', engine: 'sqlite', connection_id: 'c2'},
      ]}}}};
    const onAction = jest.fn();
    render(<Page payload={withWork} onAction={onAction} />);
    expect(screen.getByText('Favourites')).toBeInTheDocument();
    expect(screen.getByText('Recently used')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Local demo'));
    expect(onAction).toHaveBeenCalledWith('open_connection', 'c2');
  });

  it('does not open a connection from a resting page', () => {
    const base = payload();
    const withWork = {...base, tiles: {...base.tiles, my_work: {
      status: 'ok', as_of: AS_OF, data: {recent: [
        {kind: 'recent_connection', title: 'Local demo', engine: 'sqlite', connection_id: 'c2'}]}}}};
    const onAction = jest.fn();
    render(<Page payload={withWork} mode="resting" onAction={onAction} />);
    expect(screen.queryByRole('button', {name: 'Local demo'})).not.toBeInTheDocument();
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
    rerender(<Page payload={payload()} mode="resting" onAction={onAction} />);
    expect(screen.getByText('New query').closest('button')).toBeDisabled();
    // Minimised shows status only (decision 9): the quick starts are not drawn at all.
    rerender(<Page payload={payload()} mode="minimised" onAction={onAction} />);
    expect(screen.queryByText('New query')).not.toBeInTheDocument();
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

  it('does not claim zero connected until the session layer has reported', () => {
    const untracked = connections({sessions_reported: false, connected: 0, dropped: 0, failed: 0, items: []});
    render(<Page payload={payload({connections: untracked})} />);
    expect(screen.getAllByText('not tracked yet', {exact: false})).toHaveLength(3);
    ['figure-Connected', 'figure-Dropped', 'figure-Failed'].forEach((key) => {
      expect(document.querySelector(`[data-cdeadmin-qa-key="${key}"]`).textContent).toBe('—');
    });
    // what the dashboard does know stays
    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getByText('Need verification')).toBeInTheDocument();
  });

  it('rests: fills the area, shows the figures larger, runs no action, says how to leave', () => {
    const onAction = jest.fn();
    render(<Page payload={payload()} mode="resting" onAction={onAction} />);
    const root = document.querySelector('[data-cdeadmin-qa-key="user-dashboard"]');
    expect(root).toHaveAttribute('data-mode', 'resting');
    expect(screen.getByText('D. Calford')).toBeInTheDocument();          // unlike locked, nothing is hidden
    expect(screen.getByText('Billing dropped its connection')).toBeInTheDocument();
    expect(screen.getByText('Click or press a key to return to your work.')).toBeInTheDocument();
    expect(screen.getByText('New query').closest('button')).toBeDisabled();
    fireEvent.click(screen.getByText('New query'));
    expect(onAction).not.toHaveBeenCalled();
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

describe('resting after idle', () => {
  const {isIdle, idleRestMinutes, useIdleRest, DEFAULT_IDLE_REST_MINUTES} =
    require('sources/cdeadmin_ui/user_dashboard/idleRest');

  it('is idle only after the minutes have passed and only when switched on', () => {
    expect(DEFAULT_IDLE_REST_MINUTES).toBe(10);
    expect(isIdle(0, 9 * 60000 + 59999, 10)).toBe(false);
    expect(isIdle(0, 10 * 60000, 10)).toBe(true);
    expect(isIdle(0, 99 * 60000, 0)).toBe(false);          // zero turns it off
    expect(isIdle(0, 99 * 60000, -5)).toBe(false);
    expect(isIdle(0, 99 * 60000, NaN)).toBe(false);
  });

  it('reads the minutes from the settings, ten when not set', () => {
    expect(idleRestMinutes(undefined)).toBe(10);
    expect(idleRestMinutes({global: {}})).toBe(10);
    expect(idleRestMinutes({global: {idle_rest_minutes: 3}})).toBe(3);
    expect(idleRestMinutes({global: {idle_rest_minutes: '0'}})).toBe(0);
    expect(idleRestMinutes({global: {idle_rest_minutes: 'abc'}})).toBe(10);
  });

  function Probe({onIdle, enabled = true, minutes = 10, clock, hooks}) {
    useIdleRest({enabled, minutes, onIdle, target: window, now: clock,
      setIntervalFn: hooks.set, clearIntervalFn: hooks.clear, checkMilliseconds: 1000});
    return null;
  }

  function harness() {
    let tick = null;
    const state = {now: 1000000, idleCalls: 0};
    const hooks = {set: jest.fn((fn) => { tick = fn; return 9; }), clear: jest.fn()};
    return {state, hooks, clock: () => state.now, run: () => tick && tick()};
  }

  it('rests once after the idle time and again only after fresh activity', () => {
    const h = harness();
    const onIdle = jest.fn();
    render(<Probe onIdle={onIdle} clock={h.clock} hooks={h.hooks} />);
    h.state.now += 9 * 60000; h.run();
    expect(onIdle).not.toHaveBeenCalled();
    h.state.now += 61000; h.run();
    expect(onIdle).toHaveBeenCalledTimes(1);
    h.state.now += 5 * 60000; h.run();
    expect(onIdle).toHaveBeenCalledTimes(1);               // once per idle spell
    fireEvent.keyDown(window, {key: 'a'});                  // the user is back
    h.state.now += 11 * 60000; h.run();
    expect(onIdle).toHaveBeenCalledTimes(2);
  });

  it('counts a press, a key, a wheel turn or a touch as activity', () => {
    ['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach((name) => {
      const h = harness();
      const onIdle = jest.fn();
      const {unmount} = render(<Probe onIdle={onIdle} clock={h.clock} hooks={h.hooks} />);
      h.state.now += 9 * 60000;
      window.dispatchEvent(new Event(name));
      h.state.now += 9 * 60000; h.run();
      expect(onIdle).not.toHaveBeenCalled();
      unmount();
    });
  });

  it('does nothing when switched off, and cleans up', () => {
    const h = harness();
    const onIdle = jest.fn();
    render(<Probe onIdle={onIdle} enabled={false} clock={h.clock} hooks={h.hooks} />);
    h.state.now += 99 * 60000; h.run();
    expect(onIdle).not.toHaveBeenCalled();
    expect(h.hooks.set).not.toHaveBeenCalled();
    const live = harness();
    const {unmount} = render(<Probe onIdle={onIdle} clock={live.clock} hooks={live.hooks} />);
    unmount();
    expect(live.hooks.clear).toHaveBeenCalledWith(9);
  });
});

describe('resting in the shell', () => {
  const fs = require('fs');
  const path = require('path');
  const read = (rel) => fs.readFileSync(path.join(__dirname, '../../../pgadmin/static/js/cdeadmin_ui', rel), 'utf8');

  it('covers the whole area, leaves on any press, and is offered from the session dialog', () => {
    const shell = read('shell/ProjectShell.jsx');
    expect(shell).toContain("{resting && !locked && userDashboard && (");
    // The cover must be the themed (MUI) Box: the design system's own Box ignores inset,
    // zIndex and the theme colour, which left the cover zero-sized in the browser.
    const cover = shell.slice(shell.indexOf('data-cdeadmin-qa-key="user-dashboard-resting"') - 40);
    expect(cover.slice(0, 40)).toContain('<ThemedBox');
    expect(shell).toContain("import {Box as ThemedBox} from '@mui/material';");
    expect(shell).toContain('onPointerDown={leaveRest}');
    expect(shell).toContain('onKeyDown={leaveRest}');
    expect(shell).toContain("cloneElement(userDashboard, {mode: 'resting'})");
    expect(shell).toContain('onRest={userDashboard ? restOnDashboard : undefined}');
    expect(shell).toContain('enabled: Boolean(userDashboard) && !locked && !resting');
    // locking ends resting
    expect(shell).toMatch(/setLockError\(''\);\s+setResting\(false\);\s+setLocked\(true\);/);
  });

  it('adds Rest on dashboard to the session dialog only when it can be done', () => {
    const {ProjectSessionLogoutDialog} = require('sources/cdeadmin_ui/shell/ProjectShellDialogs');
    const Dialog = withTheme(ProjectSessionLogoutDialog);
    const onRest = jest.fn();
    const onClose = jest.fn();
    const {unmount} = render(<Dialog open onClose={onClose} onRest={onRest} onLockScreen={jest.fn()} onLogout={jest.fn()} />);
    fireEvent.click(screen.getByText('Rest on dashboard'));
    expect(onRest).toHaveBeenCalledTimes(1);
    expect(onClose).toHaveBeenCalled();
    unmount();
    render(<Dialog open onClose={onClose} onLockScreen={jest.fn()} onLogout={jest.fn()} />);
    expect(screen.queryByText('Rest on dashboard')).not.toBeInTheDocument();
  });
});

describe('layout keys the dashboard relies on', () => {
  it('never uses a style key the design-system Box ignores', () => {
    const fs = require('fs');
    const path = require('path');
    const dir = path.join(__dirname, '../../../pgadmin/static/js/cdeadmin_ui/user_dashboard');
    ['UserDashboard.jsx'].forEach((file) => {
      const source = fs.readFileSync(path.join(dir, file), 'utf8');
      // It imports the MUI Box, so inset and zIndex work; guard the import itself.
      expect(source).toContain("from '@mui/material'");
      expect(source).not.toContain("from '../primitives/Layout'");
    });
  });
});
