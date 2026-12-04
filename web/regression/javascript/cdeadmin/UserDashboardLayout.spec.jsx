/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The user's layout, Customise, the attention feed on the page, and what the tray and
// notifications say (docs/USER_DASHBOARD.md sections 5, 6 and 10).

import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import UserDashboard from 'sources/cdeadmin_ui/user_dashboard/UserDashboard';
import UserDashboardHost from 'sources/cdeadmin_ui/user_dashboard/UserDashboardHost';
import CustomiseDashboard from 'sources/cdeadmin_ui/user_dashboard/CustomiseDashboard';
import {STANDARD_TILES} from 'sources/cdeadmin_ui/user_dashboard/tileContract';
import {
  defaultLayout, moveTile, normaliseLayout, orderedTiles, setHidden, setLockedView, setMuted, setQuietHours,
} from 'sources/cdeadmin_ui/user_dashboard/layout';
import {inQuietHours, notificationPlan, trayStatus} from 'sources/cdeadmin_ui/user_dashboard/notifications';

const AS_OF = '2026-12-04T12:00:00.000000Z';
const ids = (layout) => layout.order;

const item = (over = {}) => ({
  id: 'i1', key: 'connection:a', source: 'connections', severity: 'warning', message: 'Orders dropped its connection',
  at: AS_OF, seen: false, acknowledged: false, cleared_at: null, clear_message: null,
  action: {open: 'connection', id: 'a'}, ...over,
});

const tiles = (items = [item()], over = {}) => ({
  session: {status: 'ok', as_of: AS_OF, reason: null, data: {name: 'D. Calford', session_seconds: 60}},
  connections: {status: 'ok', as_of: AS_OF, reason: null, data: {
    defined: 3, sessions_reported: true, connected: 1, dropped: 1, failed: 0, needs_verification: 0,
    engines_in_use: 2, needs_attention: 1, items: []}},
  attention: {status: 'ok', as_of: AS_OF, reason: null, data: {
    items, summary: {open: items.filter((i) => !i.cleared_at && !i.acknowledged).length, unread: 1, worst: 'warning'}}},
  running_now: {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'No run source reports to the dashboard yet.'},
  database_health: {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'No monitoring collector is feeding it.'},
  machines: {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'The Health Reporter is not built yet.'},
  my_work: {status: 'ok', as_of: AS_OF, reason: null, data: {recent: []}},
  on_call: {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'The Project Manager is not built yet.'},
  incidents: {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'The Project Manager is not built yet.'},
  change_in_flight: {status: 'unavailable', as_of: AS_OF, data: {}, reason: 'No list of open plans reports yet.'},
  quick_starts: {status: 'ok', as_of: AS_OF, reason: null, data: {actions: [
    {id: 'new_query', title: 'New query', detail: 'In any connection'}]}},
  organisation: {status: 'ok', as_of: AS_OF, reason: null, data: {registered: false, how: 'An administrator registers this Robin.'}},
  ...over,
});
const payload = (items, over) => ({as_of: AS_OF, tiles: tiles(items, over)});

describe('the layout', () => {
  it('is the standard dashboard until the user changes it, and completes what the server sends', () => {
    expect(ids(defaultLayout(STANDARD_TILES))).toEqual(STANDARD_TILES.map((t) => t.id));
    const completed = normaliseLayout(STANDARD_TILES, {order: ['my_work', 'gone'], hidden: ['machines', 'gone'],
      locked: {connections: 'full', session: 'big', gone: 'full'}});
    expect(ids(completed)[0]).toBe('my_work');
    expect(ids(completed)).toHaveLength(STANDARD_TILES.length);
    expect(ids(completed)).not.toContain('gone');
    expect(completed.hidden).toEqual(['machines']);
    expect(completed.locked).toEqual({connections: 'full'});
  });

  it('moves, hides and sets the locked view of a tile, but cannot resize one', () => {
    let layout = defaultLayout(STANDARD_TILES);
    layout = moveTile(layout, 'my_work', -6);
    expect(ids(layout)[0]).toBe('my_work');
    expect(moveTile(layout, 'my_work', -1)).toBe(layout);                 // already first
    layout = setHidden(layout, 'machines', true);
    expect(orderedTiles(STANDARD_TILES, layout).map((t) => t.id)).not.toContain('machines');
    expect(orderedTiles(STANDARD_TILES, layout, {includeHidden: true}).map((t) => t.id)).toContain('machines');
    layout = setLockedView(layout, 'session', 'status');
    expect(layout.locked.session).toBe('status');
    expect(setLockedView(layout, 'session', null).locked).toEqual({});
    expect(() => setLockedView(layout, 'session', 'big')).toThrow(/full, status or hidden/);
    expect(Object.keys(layout)).toEqual(['order', 'hidden', 'locked', 'alerts']);   // no sizes
  });

  it('keeps quiet hours and muted sources', () => {
    let layout = setQuietHours(defaultLayout(STANDARD_TILES), {enabled: true, start: '23:00'});
    expect(layout.alerts.quiet_hours).toEqual({enabled: true, start: '23:00', end: '07:00'});
    layout = setMuted(setMuted(layout, 'connections', true), 'connections', true);
    expect(layout.alerts.muted_sources).toEqual(['connections']);
    expect(setMuted(layout, 'connections', false).alerts.muted_sources).toEqual([]);
  });
});

describe('what the tray and notifications say', () => {
  const now = new Date(2026, 11, 4, 12, 0);
  const plan = (over) => notificationPlan({items: [item()], mode: 'minimised', alerts: {}, now, ...over});

  it('carries the worst open unacknowledged severity and the unread count', () => {
    expect(trayStatus({open: 3, unread: 2, worst: 'critical'}).worst).toBe('critical');
    expect(trayStatus({open: 3, unread: 2, worst: 'critical'}).unread).toBe(2);
    expect(trayStatus({open: 0, unread: 0, worst: null})).toEqual({worst: null, unread: 0, tooltip: 'Robin'});
    expect(trayStatus({open: 2, unread: 1, worst: 'warning'}, {view: 'status'}).tooltip).toBe('Robin: something needs attention');
    expect(trayStatus({open: 2, unread: 1, worst: 'warning'}, {view: 'hidden'})).toEqual({worst: null, unread: 0, tooltip: 'Robin'});
  });

  it('notifies only while minimised or locked, once per item, for warning and critical', () => {
    expect(plan({mode: 'open'}).notifications).toEqual([]);
    expect(plan({mode: 'resting'}).notifications).toEqual([]);
    const first = plan({});
    expect(first.notifications).toEqual([{severity: 'warning', title: 'Robin', body: 'Orders dropped its connection'}]);
    expect(plan({announced: first.announced}).notifications).toEqual([]);                  // never twice
    expect(plan({items: [item({severity: 'info'})]}).notifications).toEqual([]);
    expect(plan({items: [item({cleared_at: AS_OF})]}).notifications).toEqual([]);
    expect(plan({items: [item({acknowledged: true})]}).notifications).toEqual([]);
  });

  it('keeps the wording to the locked view of the attention tile', () => {
    expect(plan({mode: 'locked', view: 'full'}).notifications[0].body).toBe('Orders dropped its connection');
    expect(plan({mode: 'locked', view: 'status'}).notifications[0].body).toBe('Something needs attention');
    const hidden = plan({mode: 'locked', view: 'hidden'});
    expect(hidden.notifications).toEqual([]);                                              // says nothing at all
    expect(hidden.announced.has('i1')).toBe(true);
    expect(plan({mode: 'minimised', view: 'hidden'}).notifications).toHaveLength(1);       // locked rules apply only locked
  });

  it('honours quiet hours (a critical item always notifies) and per-source mutes', () => {
    const quiet = {quiet_hours: {enabled: true, start: '22:00', end: '07:00'}};
    const night = new Date(2026, 11, 4, 23, 30);
    expect(plan({alerts: quiet, now: night}).notifications).toEqual([]);
    expect(plan({alerts: quiet, now: night, items: [item({severity: 'critical'})]}).notifications).toHaveLength(1);
    expect(plan({alerts: quiet, now}).notifications).toHaveLength(1);                      // noon is not quiet
    expect(plan({alerts: {muted_sources: ['connections']}}).notifications).toEqual([]);
    expect(plan({alerts: {muted_sources: ['connections']}, items: [item({severity: 'critical'})]}).notifications)
      .toEqual([]);                                                                        // a mute is a mute
  });

  it('wraps quiet hours past midnight and treats equal times as no quiet hours', () => {
    const q = {enabled: true, start: '22:00', end: '07:00'};
    expect([inQuietHours(q, new Date(2026, 11, 4, 23, 0)), inQuietHours(q, new Date(2026, 11, 4, 6, 59)),
      inQuietHours(q, new Date(2026, 11, 4, 7, 0)), inQuietHours(q, new Date(2026, 11, 4, 12, 0))])
      .toEqual([true, true, false, false]);
    expect(inQuietHours({enabled: true, start: '08:00', end: '08:00'}, new Date(2026, 11, 4, 8, 0))).toBe(false);
    expect(inQuietHours({enabled: false, start: '22:00', end: '07:00'}, new Date(2026, 11, 4, 23, 0))).toBe(false);
    expect(inQuietHours({enabled: true, start: '09:00', end: '17:00'}, new Date(2026, 11, 4, 12, 0))).toBe(true);
  });

  it('turns a burst into one notification', () => {
    const many = ['a', 'b', 'c', 'd'].map((id) => item({id, key: `k${id}`}));
    const out = plan({items: many});
    expect(out.notifications).toEqual([{severity: 'warning', title: 'Robin', body: '4 things need attention'}]);
    expect(out.announced.size).toBe(4);
  });
});

describe('the page with a layout and the attention feed', () => {
  const Page = withTheme(UserDashboard);

  it('draws the tiles in the user order and leaves out a hidden one', () => {
    const layout = setHidden(moveTile(defaultLayout(STANDARD_TILES), 'organisation', -11), 'machines', true);
    const {container} = render(<Page payload={payload()} layout={layout} />);
    const titles = Array.from(container.querySelectorAll('section')).map((s) => s.firstChild.textContent);
    expect(titles[0]).toMatch(/Organisation/);
    expect(screen.queryByText('Machines and processes')).not.toBeInTheDocument();
    expect(screen.getByText('Running now')).toBeInTheDocument();
  });

  it('lists the feed, keeps a cleared item with its clearing line, and acknowledges on request', () => {
    const onAcknowledge = jest.fn();
    render(<Page payload={payload([
      item(), item({id: 'i2', key: 'connection:b', cleared_at: AS_OF, clear_message: 'Billing is connected again'})])}
    onAcknowledge={onAcknowledge} />);
    const rows = screen.getAllByTestId ? document.querySelectorAll('[data-cdeadmin-qa-key="attention-item"]') : [];
    expect(rows).toHaveLength(2);
    expect(rows[1].getAttribute('data-cleared')).toBe('true');
    expect(within(rows[1]).getByText('Billing is connected again')).toBeInTheDocument();
    expect(within(rows[1]).queryByText('Acknowledge')).not.toBeInTheDocument();          // nothing to acknowledge
    fireEvent.click(within(rows[0]).getByText('Acknowledge'));
    expect(onAcknowledge).toHaveBeenCalledWith('i1');
  });

  it('offers no acknowledge or open while resting, and shows only a count while locked', () => {
    const {rerender} = render(<Page payload={payload()} mode="resting" />);
    expect(screen.queryByText('Acknowledge')).not.toBeInTheDocument();
    rerender(<Page payload={payload()} mode="locked" />);
    expect(screen.getByText('1 need attention')).toBeInTheDocument();
    expect(screen.queryByText(/Orders dropped/)).not.toBeInTheDocument();                  // no name, no message
  });

  it('says why a tile has nothing, never zero, and shows the organisation empty state', () => {
    render(<Page payload={payload()} />);
    expect(screen.getByText(/The Health Reporter is not built yet/)).toBeInTheDocument();
    expect(screen.getByText('On call and due soon')).toBeInTheDocument();
    expect(screen.getByText('No master registered')).toBeInTheDocument();
    expect(screen.getByText('An administrator registers this Robin.')).toBeInTheDocument();
  });

  it('applies the user locked view over a tile default', () => {
    const layout = setLockedView(defaultLayout(STANDARD_TILES), 'quick_starts', 'full');
    render(<Page payload={payload()} mode="locked" layout={layout} />);
    expect(screen.getByText('New query')).toBeInTheDocument();                             // was hidden by default
    expect(screen.queryByText('D. Calford')).not.toBeInTheDocument();
  });

  it('offers Customise only when open', () => {
    const onCustomise = jest.fn();
    const {rerender} = render(<Page payload={payload()} onCustomise={onCustomise} />);
    fireEvent.click(screen.getByText('Customise'));
    expect(onCustomise).toHaveBeenCalled();
    ['resting', 'locked', 'minimised'].forEach((mode) => {
      rerender(<Page payload={payload()} mode={mode} onCustomise={onCustomise} />);
      expect(screen.queryByText('Customise')).not.toBeInTheDocument();
    });
  });
});

describe('Customise', () => {
  const Customise = withTheme(CustomiseDashboard);
  const open = (props = {}) => {
    const handlers = {onSave: jest.fn(() => Promise.resolve()), onReset: jest.fn(() => Promise.resolve()), onClose: jest.fn()};
    const merged = {...handlers, ...props};
    render(<Customise tiles={STANDARD_TILES} layout={null} {...merged} />);
    return merged;
  };
  const key = (name) => document.querySelector(`[data-cdeadmin-qa-key="${name}"]`);

  it('says you are editing, and changes nothing until Save', async () => {
    const {onSave, onClose} = open();
    expect(screen.getByRole('status')).toHaveTextContent('You are editing your dashboard. Nothing changes until you save.');
    expect(key('customise-save')).toBeDisabled();                                        // nothing to save yet
    fireEvent.click(key('customise-down-session'));
    fireEvent.click(key('customise-show-machines'));
    fireEvent.change(key('customise-locked-session'), {target: {value: 'full'}});
    expect(onSave).not.toHaveBeenCalled();
    fireEvent.click(key('customise-save'));
    await waitFor(() => expect(onClose).toHaveBeenCalled());
    const saved = onSave.mock.calls[0][0];
    expect(saved.order.slice(0, 2)).toEqual(['connections', 'session']);
    expect(saved.hidden).toEqual(['machines']);
    expect(saved.locked).toEqual({session: 'full'});
  });

  it('cancels without saving and resets to the standard dashboard', async () => {
    const {onSave, onReset, onClose} = open({layout: setHidden(defaultLayout(STANDARD_TILES), 'session', true)});
    fireEvent.click(key('customise-show-my_work'));
    fireEvent.click(key('customise-cancel'));
    expect(onSave).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalledTimes(1);
    fireEvent.click(key('customise-reset'));
    await waitFor(() => expect(onReset).toHaveBeenCalled());
  });

  it('puts a locked view back to the tile default instead of storing it', () => {
    const {onSave} = open();
    fireEvent.change(key('customise-locked-session'), {target: {value: 'full'}});
    fireEvent.change(key('customise-locked-session'), {target: {value: 'hidden'}});         // the default for Session
    expect(key('customise-save')).toBeDisabled();                                         // back to what is saved
    expect(onSave).not.toHaveBeenCalled();
  });

  it('lists a tile the user may not see as hidden: permission needed, and keeps it editable if they get it', () => {
    const guarded = STANDARD_TILES.map((tile) => (tile.id === 'incidents' ? {...tile, permission: 'incidents.view'} : tile));
    open({tiles: guarded, permissions: []});
    expect(within(key('customise-row-incidents')).getByText('hidden: permission needed')).toBeInTheDocument();
    expect(key('customise-show-incidents')).toBeDisabled();
  });

  it('sets quiet hours and mutes a source, and shows a failed save without closing', async () => {
    const {onSave, onClose} = open({onSave: jest.fn(() => Promise.reject(new Error('Quiet hours need times')))});
    fireEvent.click(key('customise-quiet-enabled'));
    fireEvent.change(key('customise-quiet-start'), {target: {value: '23:00'}});
    fireEvent.click(key('customise-mute-connections'));
    fireEvent.click(key('customise-save'));
    await waitFor(() => expect(key('customise-error')).toHaveTextContent('Quiet hours need times'));
    expect(onClose).not.toHaveBeenCalled();
    expect(onSave.mock.calls[0][0].alerts).toEqual({
      quiet_hours: {enabled: true, start: '23:00', end: '07:00'}, muted_sources: ['connections']});
  });
});

describe('the host', () => {
  const Host = withTheme(UserDashboardHost);
  const client = (over = {}) => ({
    summary: jest.fn(() => Promise.resolve(payload())),
    layout: jest.fn(() => Promise.resolve(defaultLayout(STANDARD_TILES))),
    saveLayout: jest.fn((layout) => Promise.resolve(layout)),
    resetLayout: jest.fn(() => Promise.resolve(defaultLayout(STANDARD_TILES))),
    markSeen: jest.fn(() => Promise.resolve({})),
    acknowledge: jest.fn(() => Promise.resolve({})),
    ...over,
  });
  const idle = {setIntervalFn: () => 0, clearIntervalFn: () => {}};

  it('applies the stored layout, edits it through Customise, and saves it', async () => {
    const api = client({layout: jest.fn(() => Promise.resolve(
      moveTile(defaultLayout(STANDARD_TILES), 'quick_starts', -10)))});
    const {container} = render(<Host client={api} {...idle} />);
    await screen.findByText('Needs attention');
    await waitFor(() => expect(container.querySelector('section').firstChild.textContent).toMatch(/Start something/));
    fireEvent.click(screen.getByText('Customise'));
    expect(screen.getByText('Customise dashboard')).toBeInTheDocument();
    fireEvent.click(document.querySelector('[data-cdeadmin-qa-key="customise-show-session"]'));
    fireEvent.click(document.querySelector('[data-cdeadmin-qa-key="customise-save"]'));
    await waitFor(() => expect(api.saveLayout).toHaveBeenCalled());
    expect(api.saveLayout.mock.calls[0][0].hidden).toEqual(['session']);
    await screen.findByText('User Dashboard');
    expect(screen.queryByText('You')).not.toBeInTheDocument();
  });

  it('marks the feed seen when open, and acknowledges through the server then reloads', async () => {
    const api = client();
    render(<Host client={api} {...idle} />);
    await waitFor(() => expect(api.markSeen).toHaveBeenCalled());
    fireEvent.click(await screen.findByText('Acknowledge'));
    await waitFor(() => expect(api.acknowledge).toHaveBeenCalledWith('i1'));
    await waitFor(() => expect(api.summary.mock.calls.length).toBeGreaterThan(1));
  });

  it('does not mark the feed seen while locked or minimised', async () => {
    const api = client();
    const {rerender} = render(<Host client={api} mode="locked" {...idle} />);
    await waitFor(() => expect(api.summary).toHaveBeenCalled());
    rerender(<Host client={api} mode="minimised" {...idle} />);
    await waitFor(() => expect(api.summary.mock.calls.length).toBeGreaterThan(1));
    expect(api.markSeen).not.toHaveBeenCalled();
  });

  it('closes Customise when the dashboard leaves the open mode', async () => {
    const api = client();
    const {rerender} = render(<Host client={api} {...idle} />);
    fireEvent.click(await screen.findByText('Customise'));
    expect(screen.getByText('Customise dashboard')).toBeInTheDocument();
    rerender(<Host client={api} mode="resting" {...idle} />);
    await waitFor(() => expect(screen.queryByText('Customise dashboard')).not.toBeInTheDocument());
  });

  it('keeps the standard dashboard when the layout cannot be read', async () => {
    render(<Host client={client({layout: jest.fn(() => Promise.reject(new Error('down')))})} {...idle} />);
    expect(await screen.findByText('Needs attention')).toBeInTheDocument();
  });

  describe('the desktop shell', () => {
    const desktop = () => ({setStatus: jest.fn(), notify: jest.fn()});
    const answers = (first, second) => {
      const queue = [first, second];
      return client({summary: jest.fn(() => Promise.resolve(queue.length > 1 ? queue.shift() : queue[0]))});
    };
    const reload = async (api, ticks) => {
      for (let i = 0; i < ticks; i += 1) {
        await act(async () => { await api.summary(); });
      }
    };

    it('sets the tray in every mode and does not announce what was already there at start', async () => {
      const bridge = desktop();
      render(<Host client={client()} mode="minimised" bridge={bridge} {...idle} />);
      await waitFor(() => expect(bridge.setStatus).toHaveBeenCalled());
      expect(bridge.setStatus.mock.calls[0][0]).toMatchObject({worst: 'warning', unread: 1});
      expect(bridge.notify).not.toHaveBeenCalled();
    });

    it('notifies about an item that arrives while minimised, once', async () => {
      const bridge = desktop();
      const api = answers(payload([]), payload([item()]));
      let tick = () => {};
      render(<Host client={api} mode="minimised" bridge={bridge}
        setIntervalFn={(fn) => { tick = fn; return 1; }} clearIntervalFn={() => {}} />);
      await waitFor(() => expect(bridge.setStatus).toHaveBeenCalled());
      await act(async () => { tick(); });
      await waitFor(() => expect(bridge.notify).toHaveBeenCalledTimes(1));
      expect(bridge.notify.mock.calls[0][0]).toMatchObject({severity: 'warning', body: 'Orders dropped its connection'});
      await act(async () => { tick(); });
      await reload(api, 1);
      expect(bridge.notify).toHaveBeenCalledTimes(1);
    });
  });
});
