/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The page draws what the host decided (the rules themselves are tested in
// tools/tests/test_user_dashboard_view.py): these tests give it a view the way the host builds one and
// check what is drawn, what a click does, and how the host is asked.

import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {
  UserDashboard, UserDashboardHost, dashboardStartMode, reduceDashboardMode as reduce,
} from 'sources/cdeadmin_ui';
import {allowsActions, allowsEditing, showsChrome} from 'sources/cdeadmin_ui/user_dashboard/modes';

const AS_OF = '2026-12-03T12:00:00.000000Z';
const tile = (id, state, data, extra = {}) => ({
  id, state, as_of: AS_OF, locked: false, refresh_seconds: 10, ...(data === undefined ? {} : {data}), ...extra,
});

const connectionsData = (over = {}) => ({
  defined: 12, sessions_reported: true, connected: 9, dropped: 1, failed: 0, not_connected: 1,
  needs_verification: 1, engines_in_use: 6, needs_attention: 2,
  by_engine: {mysql: {dropped: 1}},
  items: [{
    id: 'connection:billing', severity: 'warning', message: 'Billing dropped its connection',
    engine: 'mysql', environment_tag: 'Staging', last_error: 'server closed the connection',
    since: '2026-12-03T11:56:00.000000Z', reconnecting: true,
  }],
  ...over,
});

const standardTiles = (over = {}) => ({
  session: tile('session', 'ok', {name: 'D. Calford', session_seconds: 11520, last_sign_in: '2026-12-01T18:00:00.000000Z'}),
  connections: tile('connections', 'ok', connectionsData()),
  quick_starts: tile('quick_starts', 'ok', {actions: [
    {id: 'new_query', title: 'New query', detail: 'In any connection'},
    {id: 'connect', title: 'Connect', detail: 'To a database'}]}),
  my_work: tile('my_work', 'unavailable', undefined, {reason: 'Recent work is not connected to this dashboard yet.'}),
  ...over,
});
// The host's answer: the tiles in the order to draw, plus what it decided about tray and polling.
const viewOf = (tiles = standardTiles(), over = {}) => ({
  as_of: AS_OF, mode: 'open', poll_seconds: 10, tiles: Object.values(tiles), tray: null, notifications: [], ...over,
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
});

describe('the user dashboard page', () => {
  const Page = withTheme(UserDashboard);

  it('draws the tiles in the order the host gave, with their data and the time they were read', () => {
    const {container} = render(<Page view={viewOf(standardTiles({
      quick_starts: standardTiles().quick_starts, session: standardTiles().session}))} />);
    expect(screen.getByText('D. Calford')).toBeInTheDocument();
    expect(screen.getByText('3 h 12 m')).toBeInTheDocument();
    expect(screen.getByText('Connections at a glance')).toBeInTheDocument();
    expect(screen.getAllByText(/as of/).length).toBeGreaterThanOrEqual(3);
    const titles = Array.from(container.querySelectorAll('section')).map((s) => s.firstChild.firstChild.textContent);
    expect(titles.indexOf('You')).toBeLessThan(titles.indexOf('Connections at a glance'));
  });

  it('lists each monitored connection with its state and never shows an unread one as well', () => {
    const health = tile('database_health', 'ok', {monitored: 2, counts: {ok: 1, stale: 1, failed: 0}, rows: [
      {server_id: 1, name: 'ledger', database: 'main', engine: 'firebird', status: 'stale', findings: null, observed_at: null},
      {server_id: 2, name: 'shop', database: null, engine: 'mysql', status: 'ok', findings: 2, observed_at: AS_OF},
    ]});
    render(<Page view={viewOf({database_health: health})} />);
    expect(screen.getByText('ledger / main')).toBeInTheDocument();
    expect(screen.getByText('firebird · Stale')).toBeInTheDocument();
    expect(screen.getByText('STALE')).toBeInTheDocument();
    expect(screen.getByText('mysql · Reporting · 2 findings')).toBeInTheDocument();
    expect(screen.getByText('never')).toBeInTheDocument();
    expect(screen.queryByText('Failed')).not.toBeInTheDocument();
  });

  it('draws a tile the host left out of the view as absent, not blank', () => {
    const tiles = standardTiles();
    delete tiles.session;
    render(<Page view={viewOf(tiles)} />);
    expect(screen.queryByText('You')).not.toBeInTheDocument();
    expect(screen.queryByText('D. Calford')).not.toBeInTheDocument();
  });

  it('lists favourites and recently used connections, and opens one on a click', () => {
    const work = tile('my_work', 'ok', {recent: [
      {kind: 'favourite_connection', title: 'Main ledger', engine: 'firebird', connection_id: 'c1'},
      {kind: 'recent_connection', title: 'Local demo', engine: 'sqlite', connection_id: 'c2'},
    ]});
    const onAction = jest.fn();
    render(<Page view={viewOf(standardTiles({my_work: work}))} onAction={onAction} />);
    expect(screen.getByText('Favourites')).toBeInTheDocument();
    expect(screen.getByText('Recently used')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Local demo'));
    expect(onAction).toHaveBeenCalledWith('open_connection', 'c2');
  });

  it('does not open a connection from a resting page', () => {
    const work = tile('my_work', 'ok', {recent: [
      {kind: 'recent_connection', title: 'Local demo', engine: 'sqlite', connection_id: 'c2'}]});
    render(<Page view={viewOf(standardTiles({my_work: work}))} mode="resting" onAction={jest.fn()} />);
    expect(screen.queryByRole('button', {name: 'Local demo'})).not.toBeInTheDocument();
  });

  it('says a tile is unavailable instead of showing zero or an empty list', () => {
    render(<Page view={viewOf()} />);
    expect(screen.getByText(/Recent work is not connected/)).toBeInTheDocument();
    expect(screen.getByText('not available', {exact: false})).toBeInTheDocument();
    expect(screen.queryByText('Nothing recent yet.')).not.toBeInTheDocument();
  });

  it('draws a stale tile with its last value marked stale, not zero', () => {
    const stale = tile('connections', 'stale', connectionsData(), {reason: 'The connection state could not be read.'});
    render(<Page view={viewOf(standardTiles({connections: stale}))} />);
    expect(screen.getByText('STALE')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
  });

  it('draws the attention items of the connections tile with a word and a glyph', () => {
    render(<Page view={viewOf()} />);
    expect(screen.getByText('Billing dropped its connection')).toBeInTheDocument();
    expect(screen.getByText(/server closed the connection/)).toBeInTheDocument();
    expect(screen.getByText(/reconnecting/)).toBeInTheDocument();
    expect(screen.getByText('WARNING')).toBeInTheDocument();
  });

  it('runs a quick start only when the mode allows actions', () => {
    const onAction = jest.fn();
    const {rerender} = render(<Page view={viewOf()} onAction={onAction} />);
    fireEvent.click(screen.getByText('New query'));
    expect(onAction).toHaveBeenCalledWith('quick_start', 'new_query');
    rerender(<Page view={viewOf()} mode="resting" onAction={onAction} />);
    expect(screen.getByText('New query').closest('button')).toBeDisabled();
  });

  it('draws the locked view the host reduced: counts only, no names, and any click asks to unlock', () => {
    // The host left out session, quick starts and my work, and reduced connections to counts and a colour.
    const reduced = tile('connections', 'ok', {
      defined: 12, connected: 9, dropped: 1, failed: 0, needs_verification: 1, engines_in_use: 6,
      sessions_reported: true, items: [], hidden: true, health: 'warning'}, {locked: true});
    const onUnlock = jest.fn();
    render(<Page view={viewOf({connections: reduced})} mode="locked" onUnlockRequest={onUnlock} />);
    const root = screen.getByRole('button', {name: /Click anywhere to unlock/});
    expect(root).toHaveAttribute('data-mode', 'locked');
    expect(screen.queryByText('D. Calford')).not.toBeInTheDocument();
    expect(screen.queryByText(/Billing/)).not.toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();                    // the counts stay
    fireEvent.click(root);
    fireEvent.keyDown(root, {key: 'a'});
    expect(onUnlock).toHaveBeenCalledTimes(2);
  });

  it('does not claim zero connected until the session layer has reported', () => {
    const untracked = tile('connections', 'ok', connectionsData({
      sessions_reported: false, connected: 0, dropped: 0, failed: 0, items: []}));
    render(<Page view={viewOf(standardTiles({connections: untracked}))} />);
    expect(screen.getAllByText('not tracked yet', {exact: false})).toHaveLength(3);
    ['figure-Connected', 'figure-Dropped', 'figure-Failed'].forEach((key) => {
      expect(document.querySelector(`[data-cdeadmin-qa-key="${key}"]`).textContent).toBe('—');
    });
    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getByText('Need verification')).toBeInTheDocument();
  });

  it('rests: fills the area, shows the figures larger, runs no action, says how to leave', () => {
    const onAction = jest.fn();
    render(<Page view={viewOf()} mode="resting" onAction={onAction} />);
    const root = document.querySelector('[data-cdeadmin-qa-key="user-dashboard"]');
    expect(root).toHaveAttribute('data-mode', 'resting');
    expect(screen.getByText('D. Calford')).toBeInTheDocument();
    expect(screen.getByText('Click or press a key to return to your work.')).toBeInTheDocument();
    fireEvent.click(screen.getByText('New query'));
    expect(onAction).not.toHaveBeenCalled();
  });

  it('shows loading before the first answer, and says when the host cannot be reached at all', () => {
    const {rerender} = render(<Page view={null} />);
    expect(screen.getByText('Loading…')).toBeInTheDocument();
    rerender(<Page view={null} unreachable />);
    expect(screen.getByText('The dashboard could not be reached.')).toBeInTheDocument();
    expect(screen.queryByText('Loading…')).not.toBeInTheDocument();
  });
});

describe('the host', () => {
  const Host = withTheme(UserDashboardHost);
  const noTimers = {setIntervalFn: jest.fn(() => 1), clearIntervalFn: jest.fn()};

  it('asks the host for the mode it is in and draws the answer', async () => {
    const client = {summary: jest.fn().mockResolvedValue(viewOf())};
    render(<Host client={client} {...noTimers} />);
    expect(await screen.findByText('D. Calford')).toBeInTheDocument();
    expect(client.summary).toHaveBeenCalledTimes(1);
    expect(client.summary).toHaveBeenCalledWith('open', expect.objectContaining({notify: false, tzOffset: expect.any(Number)}));
  });

  it('polls at the rate the host names and stops when it goes away', async () => {
    const client = {summary: jest.fn().mockResolvedValue(viewOf(standardTiles(), {mode: 'locked', poll_seconds: 30}))};
    const setIntervalFn = jest.fn(() => 7);
    const clearIntervalFn = jest.fn();
    const {unmount} = render(<Host client={client} mode="locked" setIntervalFn={setIntervalFn}
      clearIntervalFn={clearIntervalFn} />);
    await screen.findByText('12');
    await waitFor(() => expect(setIntervalFn).toHaveBeenCalledWith(expect.any(Function), 30000));
    expect(client.summary).toHaveBeenCalledWith('locked', expect.any(Object));
    unmount();
    expect(clearIntervalFn).toHaveBeenCalledWith(7);
  });

  it('asks again in the new mode when the mode changes', async () => {
    const client = {summary: jest.fn().mockResolvedValue(viewOf())};
    const {rerender} = render(<Host client={client} {...noTimers} />);
    await screen.findByText('12');
    rerender(<Host client={client} mode="minimised" {...noTimers} />);
    await waitFor(() => expect(client.summary).toHaveBeenCalledWith('minimised', expect.any(Object)));
  });

  it('keeps what was shown, marked stale, when the host cannot be reached', async () => {
    const client = {summary: jest.fn().mockResolvedValueOnce(viewOf()).mockRejectedValueOnce(new Error('network'))};
    let tick;
    const setIntervalFn = jest.fn((fn) => { tick = fn; return 1; });
    render(<Host client={client} setIntervalFn={setIntervalFn} clearIntervalFn={jest.fn()} />);
    await screen.findByText('12');
    await act(async () => { await tick(); });
    await waitFor(() => expect(screen.getAllByText('STALE').length).toBeGreaterThan(0));
    expect(screen.getByText('12')).toBeInTheDocument();       // not zero
  });

  it('says it cannot reach the host when there is nothing to keep', async () => {
    const client = {summary: jest.fn().mockRejectedValue(new Error('network'))};
    render(<Host client={client} {...noTimers} />);
    expect(await screen.findByText('The dashboard could not be reached.')).toBeInTheDocument();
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
    expect(shell).toContain('{resting && !locked && userDashboard && (');
    // The cover must be the themed (MUI) Box: the design system's own Box ignores inset,
    // zIndex and the theme colour, which left the cover zero-sized in the browser.
    const cover = shell.slice(shell.indexOf('data-cdeadmin-qa-key="user-dashboard-resting"') - 40);
    expect(cover.slice(0, 40)).toContain('<ThemedBox');
    expect(shell).toContain('import {Box as ThemedBox} from \'@mui/material\';');
    expect(shell).toContain('onPointerDown={leaveRest}');
    expect(shell).toContain('onKeyDown={leaveRest}');
    expect(shell).toContain('cloneElement(userDashboard, {mode: \'resting\'})');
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
      // The page draws with the design-system primitives (the Box passes plain CSS such as inset on); nothing comes from MUI (ui_unified_design rule 9).
      expect(source).toContain('from \'../primitives/Layout\'');
      expect(source).not.toContain('@mui/');
    });
  });
});
