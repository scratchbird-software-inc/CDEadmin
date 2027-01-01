/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Customise, the attention feed on the page, and what the page hands to the desktop shell
// (docs/USER_DASHBOARD.md sections 5, 6 and 10). The decisions (order, hidden tiles, locked views,
// tray, notifications) are the host's and are tested in tools/tests/test_user_dashboard_view.py.

import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import UserDashboard from 'sources/cdeadmin_ui/user_dashboard/UserDashboard';
import UserDashboardHost from 'sources/cdeadmin_ui/user_dashboard/UserDashboardHost';
import CustomiseDashboard from 'sources/cdeadmin_ui/user_dashboard/CustomiseDashboard';
import {
  moveTile, sameLayout, setHidden, setLockedView, setMuted, setQuietHours,
} from 'sources/cdeadmin_ui/user_dashboard/layout';

const AS_OF = '2026-12-04T12:00:00.000000Z';
const IDS = ['session', 'connections', 'attention', 'running_now', 'database_health', 'machines', 'my_work', 'on_call',
  'incidents', 'change_in_flight', 'quick_starts', 'organisation'];
const DEFAULT_LOCKED = {
  session: 'hidden', connections: 'status', attention: 'status', running_now: 'status', database_health: 'status',
  machines: 'status', my_work: 'hidden', on_call: 'hidden', incidents: 'hidden', change_in_flight: 'hidden',
  quick_starts: 'hidden', organisation: 'status'};
const catalog = () => IDS.map((id) => ({id, locked: DEFAULT_LOCKED[id], permission: null, permitted: true}));
const layout = (over = {}) => ({
  order: [...IDS], hidden: [], locked: {},
  alerts: {quiet_hours: {enabled: false, start: '22:00', end: '07:00'}, muted_sources: []}, ...over,
});
const answer = (over = {}) => ({layout: layout(over), catalog: catalog()});

const item = (over = {}) => ({
  id: 'i1', key: 'connection:a', source: 'connections', severity: 'warning', message: 'Orders dropped its connection',
  at: AS_OF, seen: false, acknowledged: false, cleared_at: null, clear_message: null,
  action: {open: 'connection', id: 'a'}, ...over,
});
const tile = (id, state, data, extra = {}) => ({
  id, state, as_of: AS_OF, locked: false, refresh_seconds: 10, ...(data === undefined ? {} : {data}), ...extra,
});
const attentionTile = (items = [item()], extra = {}) => tile('attention', 'ok', {
  items, summary: {open: items.filter((i) => !i.cleared_at && !i.acknowledged).length, unread: 1, worst: 'warning'}}, extra);
const waiting = (id, reason) => tile(id, 'unavailable', undefined, {reason});
const viewOf = (tiles, over = {}) => ({
  as_of: AS_OF, mode: 'open', poll_seconds: 10, tray: null, notifications: [], tiles, ...over});
const fullView = (over = {}) => viewOf([
  tile('session', 'ok', {name: 'D. Calford', session_seconds: 60}),
  tile('connections', 'ok', {defined: 3, sessions_reported: true, connected: 1, dropped: 1, failed: 0,
    needs_verification: 0, engines_in_use: 2, needs_attention: 1, items: []}),
  attentionTile(),
  waiting('machines', 'The Health Reporter is not built yet.'),
  waiting('on_call', 'The Project Manager is not built yet.'),
  tile('quick_starts', 'ok', {actions: [{id: 'new_query', title: 'New query', detail: 'In any connection'}]}),
  tile('organisation', 'ok', {registered: false, how: 'An administrator registers this Studio.'}),
], over);

describe('editing the layout draft', () => {
  it('moves, hides and sets the locked view of a tile, but cannot resize one', () => {
    let draft = layout();
    draft = moveTile(draft, 'my_work', -6);
    expect(draft.order[0]).toBe('my_work');
    expect(moveTile(draft, 'my_work', -1)).toBe(draft);                     // already first
    draft = setHidden(draft, 'machines', true);
    expect(draft.hidden).toEqual(['machines']);
    expect(setHidden(draft, 'machines', false).hidden).toEqual([]);
    draft = setLockedView(draft, 'session', 'status');
    expect(draft.locked.session).toBe('status');
    expect(setLockedView(draft, 'session', null).locked).toEqual({});
    expect(() => setLockedView(draft, 'session', 'big')).toThrow(/full, status or hidden/);
    expect(Object.keys(draft)).toEqual(['order', 'hidden', 'locked', 'alerts']);   // no sizes
  });

  it('keeps quiet hours and muted sources, and tells an edited draft from the saved one', () => {
    let draft = setQuietHours(layout(), {enabled: true, start: '23:00'});
    expect(draft.alerts.quiet_hours).toEqual({enabled: true, start: '23:00', end: '07:00'});
    draft = setMuted(setMuted(draft, 'connections', true), 'connections', true);
    expect(draft.alerts.muted_sources).toEqual(['connections']);
    expect(setMuted(draft, 'connections', false).alerts.muted_sources).toEqual([]);
    expect(sameLayout(layout(), layout())).toBe(true);
    expect(sameLayout(layout(), draft)).toBe(false);
  });
});

describe('the page with the attention feed', () => {
  const Page = withTheme(UserDashboard);

  it('draws the tiles in the order of the view and nothing the host left out', () => {
    const view = viewOf([
      tile('organisation', 'ok', {registered: false, how: 'ask'}), waiting('running_now', 'No run source reports.')]);
    const {container} = render(<Page view={view} />);
    const titles = Array.from(container.querySelectorAll('section')).map((s) => s.firstChild.textContent);
    expect(titles[0]).toMatch(/Organisation/);
    expect(titles[1]).toMatch(/Running now/);
    expect(screen.queryByText('Machines and processes')).not.toBeInTheDocument();
  });

  it('lists the feed, keeps a cleared item with its clearing line, and acknowledges on request', () => {
    const onAcknowledge = jest.fn();
    const items = [item(), item({id: 'i2', key: 'connection:b', cleared_at: AS_OF, clear_message: 'Billing is connected again'})];
    render(<Page view={viewOf([attentionTile(items)])} onAcknowledge={onAcknowledge} />);
    const rows = document.querySelectorAll('[data-cdeadmin-qa-key="attention-item"]');
    expect(rows).toHaveLength(2);
    expect(rows[1].getAttribute('data-cleared')).toBe('true');
    expect(within(rows[1]).getByText('Billing is connected again')).toBeInTheDocument();
    expect(within(rows[1]).queryByText('Acknowledge')).not.toBeInTheDocument();          // nothing to acknowledge
    fireEvent.click(within(rows[0]).getByText('Acknowledge'));
    expect(onAcknowledge).toHaveBeenCalledWith('i1');
  });

  it('opens an item the host linked, and offers no acknowledge or open while resting', () => {
    const onAction = jest.fn();
    const {rerender} = render(<Page view={viewOf([attentionTile()])} onAction={onAction} />);
    fireEvent.click(screen.getByText('Open'));
    expect(onAction).toHaveBeenCalledWith('open_attention_item', expect.objectContaining({id: 'i1'}));
    rerender(<Page view={viewOf([attentionTile()])} mode="resting" onAction={onAction} />);
    expect(screen.queryByText('Acknowledge')).not.toBeInTheDocument();
    expect(screen.queryByText('Open')).not.toBeInTheDocument();
  });

  it('draws the locked count the host reduced it to, without the message', () => {
    const reduced = tile('attention', 'ok', {items: [], hidden: true, summary: {open: 1, unread: 1, worst: 'warning'}},
      {locked: true});
    render(<Page view={viewOf([reduced])} mode="locked" />);
    expect(screen.getByText('1 need attention')).toBeInTheDocument();
    expect(screen.queryByText(/Orders dropped/)).not.toBeInTheDocument();
  });

  it('says why a tile has nothing, never zero, and shows the organisation empty state', () => {
    render(<Page view={fullView()} />);
    expect(screen.getByText(/The Health Reporter is not built yet/)).toBeInTheDocument();
    expect(screen.getByText('On call and due soon')).toBeInTheDocument();
    expect(screen.getByText('No master registered')).toBeInTheDocument();
    expect(screen.getByText('An administrator registers this Studio.')).toBeInTheDocument();
  });

  it('offers Customise only when open and the host gave a layout to edit', () => {
    const onCustomise = jest.fn();
    const {rerender} = render(<Page view={fullView()} onCustomise={onCustomise} />);
    fireEvent.click(screen.getByText('Customise'));
    expect(onCustomise).toHaveBeenCalled();
    ['resting', 'locked', 'minimised'].forEach((mode) => {
      rerender(<Page view={fullView()} mode={mode} onCustomise={onCustomise} />);
      expect(screen.queryByText('Customise')).not.toBeInTheDocument();
    });
    rerender(<Page view={fullView()} />);
    expect(screen.queryByText('Customise')).not.toBeInTheDocument();
  });
});

describe('Customise', () => {
  const Customise = withTheme(CustomiseDashboard);
  const open = (props = {}) => {
    const handlers = {onSave: jest.fn(() => Promise.resolve()), onReset: jest.fn(() => Promise.resolve()), onClose: jest.fn()};
    const merged = {...handlers, ...props};
    render(<Customise catalog={catalog()} layout={layout()} {...merged} />);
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
    const {onSave, onReset, onClose} = open({layout: layout({hidden: ['session']})});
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

  it('lists a tile the host says the user may not see as hidden: permission needed', () => {
    const guarded = catalog().map((c) => (c.id === 'incidents' ? {...c, permission: 'incidents.view', permitted: false} : c));
    open({catalog: guarded});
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

  it('sets how long the activity journal is kept, on its own and not through the layout Save', async () => {
    const journal = {get: jest.fn(() => Promise.resolve({days: 90, maximum: 365})),
      set: jest.fn((days) => Promise.resolve({days, maximum: 365}))};
    const {onSave} = open({journal});
    const days = await waitFor(() => { const el = key('customise-journal-days'); expect(el).not.toBeNull(); return el; });
    expect(days).toHaveValue(90);
    expect(key('customise-journal-save')).toBeDisabled();                             // nothing changed yet
    fireEvent.change(days, {target: {value: '30'}});
    fireEvent.click(key('customise-journal-save'));
    await waitFor(() => expect(journal.set).toHaveBeenCalledWith(30));
    await waitFor(() => expect(key('customise-journal-note')).toHaveTextContent('Saved'));
    expect(onSave).not.toHaveBeenCalled();
  });

  it('shows the host\'s refusal of a retention it will not keep, and offers no row without a journal client', async () => {
    const journal = {get: jest.fn(() => Promise.resolve({days: 90, maximum: 365})),
      set: jest.fn(() => Promise.reject({response: {data: {errormsg: 'The journal is kept for 1 to 365 days.'}}}))};
    open({journal});
    const days = await waitFor(() => { const el = key('customise-journal-days'); expect(el).not.toBeNull(); return el; });
    fireEvent.change(days, {target: {value: '999'}});
    fireEvent.click(key('customise-journal-save'));
    await waitFor(() => expect(key('customise-journal-note')).toHaveTextContent('1 to 365 days'));
  });

  it('has no journal row when no client was given', () => {
    open();
    expect(key('customise-journal-retention')).toBeNull();
  });
});

describe('the host', () => {
  const Host = withTheme(UserDashboardHost);
  const client = (over = {}) => ({
    summary: jest.fn(() => Promise.resolve(fullView())),
    layout: jest.fn(() => Promise.resolve(answer())),
    saveLayout: jest.fn((saved) => Promise.resolve({layout: saved, catalog: catalog()})),
    resetLayout: jest.fn(() => Promise.resolve(answer())),
    acknowledge: jest.fn(() => Promise.resolve({})),
    ...over,
  });
  const idle = {setIntervalFn: () => 0, clearIntervalFn: () => {}};

  it('edits the layout through Customise, saves it through the host, and asks again', async () => {
    const api = client();
    render(<Host client={api} {...idle} />);
    await screen.findByText('Needs attention');
    fireEvent.click(await screen.findByText('Customise'));
    expect(screen.getByText('Customise dashboard')).toBeInTheDocument();
    fireEvent.click(document.querySelector('[data-cdeadmin-qa-key="customise-show-session"]'));
    fireEvent.click(document.querySelector('[data-cdeadmin-qa-key="customise-save"]'));
    await waitFor(() => expect(api.saveLayout).toHaveBeenCalled());
    expect(api.saveLayout.mock.calls[0][0].hidden).toEqual(['session']);
    await screen.findByText('User Dashboard');
    await waitFor(() => expect(api.summary.mock.calls.length).toBeGreaterThan(1));
  });

  it('does not offer Customise when the layout could not be read', async () => {
    render(<Host client={client({layout: jest.fn(() => Promise.reject(new Error('down')))})} {...idle} />);
    expect(await screen.findByText('Needs attention')).toBeInTheDocument();
    expect(screen.queryByText('Customise')).not.toBeInTheDocument();
  });

  it('acknowledges through the host then asks again', async () => {
    const api = client();
    render(<Host client={api} {...idle} />);
    fireEvent.click(await screen.findByText('Acknowledge'));
    await waitFor(() => expect(api.acknowledge).toHaveBeenCalledWith('i1'));
    await waitFor(() => expect(api.summary.mock.calls.length).toBeGreaterThan(1));
  });

  it('closes Customise when the dashboard leaves the open mode', async () => {
    const api = client();
    const {rerender} = render(<Host client={api} {...idle} />);
    fireEvent.click(await screen.findByText('Customise'));
    expect(screen.getByText('Customise dashboard')).toBeInTheDocument();
    rerender(<Host client={api} mode="resting" {...idle} />);
    await waitFor(() => expect(screen.queryByText('Customise dashboard')).not.toBeInTheDocument());
  });

  describe('the desktop shell', () => {
    const desktop = () => ({setStatus: jest.fn(), notify: jest.fn()});
    const tray = {worst: 'warning', unread: 2, tooltip: 'Studio: 2 need attention'};

    it('hands the shell the tray and notifications exactly as the host decided them, and asks for notifications', async () => {
      const bridge = desktop();
      const api = client({summary: jest.fn(() => Promise.resolve(fullView({
        tray, notifications: [{severity: 'warning', title: 'Studio', body: 'Orders dropped its connection'}]})))});
      render(<Host client={api} mode="minimised" bridge={bridge} {...idle} />);
      await waitFor(() => expect(bridge.setStatus).toHaveBeenCalledWith(tray));
      expect(bridge.notify).toHaveBeenCalledWith({severity: 'warning', title: 'Studio', body: 'Orders dropped its connection'});
      expect(api.summary).toHaveBeenCalledWith('minimised', expect.objectContaining({notify: true}));
    });

    it('sends nothing without a tray from the host, and does not ask for notifications without a shell', async () => {
      const bridge = desktop();
      const api = client();
      const {unmount} = render(<Host client={api} bridge={bridge} {...idle} />);
      await screen.findByText('Needs attention');
      expect(bridge.setStatus).not.toHaveBeenCalled();
      expect(bridge.notify).not.toHaveBeenCalled();
      unmount();
      const plain = client();
      render(<Host client={plain} {...idle} />);
      await screen.findByText('Needs attention');
      expect(plain.summary).toHaveBeenCalledWith('open', expect.objectContaining({notify: false}));
    });

    it('does not decide anything itself: a later view with no notifications sends none', async () => {
      const bridge = desktop();
      const queue = [fullView({tray, notifications: [{severity: 'warning', title: 'Studio', body: 'x'}]}), fullView({tray})];
      const api = client({summary: jest.fn(() => Promise.resolve(queue.length > 1 ? queue.shift() : queue[0]))});
      let tick = () => {};
      render(<Host client={api} mode="minimised" bridge={bridge}
        setIntervalFn={(fn) => { tick = fn; return 1; }} clearIntervalFn={() => {}} />);
      await waitFor(() => expect(bridge.notify).toHaveBeenCalledTimes(1));
      await act(async () => { tick(); });
      await waitFor(() => expect(bridge.setStatus).toHaveBeenCalledTimes(2));
      expect(bridge.notify).toHaveBeenCalledTimes(1);
    });
  });
});
