/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, fireEvent, render, screen} from '@testing-library/react';
import '@testing-library/jest-dom';
import {withTheme} from '../fake_theme';
import SqlNotificationsPanel, {
  FAST_MS, SLOW_MS, filterEntries, mergeEntries, nextDelay,
} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlNotificationsPanel';

const Panel = withTheme(SqlNotificationsPanel);
const entry = (sequence, channel, payload, pid = 7) => ({sequence, received_at: 1700000000, channel, payload, sender_pid: pid});
const answer = (over = {}) => ({entries: [], last_sequence: 0, dropped: 0, channels: [], channels_known: true,
  session_state: 'idle', session_id: 's1', ...over});
const flush = async (ms = 0) => { await act(async () => { jest.advanceTimersByTime(ms); }); };

describe('notification helpers', () => {
  it('reads every 2 seconds and backs off to 10 after 5 reads without change', () => {
    expect([0, 4].map(nextDelay)).toEqual([FAST_MS, FAST_MS]);
    expect([5, 9].map(nextDelay)).toEqual([SLOW_MS, SLOW_MS]);
    expect([FAST_MS, SLOW_MS]).toEqual([2000, 10000]);
  });

  it('lists newest first and filters by channel and payload text', () => {
    const all = [entry(1, 'jobs', 'alpha'), entry(2, 'orders', 'Beta'), entry(3, 'jobs', 'gamma')];
    expect(filterEntries(all, '', '').map((e) => e.sequence)).toEqual([3, 2, 1]);
    expect(filterEntries(all, 'JOBS', '').map((e) => e.sequence)).toEqual([3, 1]);
    expect(filterEntries(all, '', 'beta').map((e) => e.sequence)).toEqual([2]);
  });

  it('merges without repeating a sequence and keeps at most 500', () => {
    const held = [entry(1, 'a', 'x')];
    expect(mergeEntries(held, [entry(1, 'a', 'x'), entry(2, 'a', 'y')]).map((e) => e.sequence)).toEqual([1, 2]);
    const many = Array.from({length: 600}, (_, i) => entry(i + 1, 'a', String(i)));
    expect(mergeEntries([], many)).toHaveLength(500);
  });
});

describe('Notifications panel', () => {
  beforeEach(() => jest.useFakeTimers());
  afterEach(() => jest.useRealTimers());
  const props = (read, extra = {}) => ({read, clear: jest.fn().mockResolvedValue({}),
    command: jest.fn().mockResolvedValue({outcome: 'done'}), autocommit: true, uncommitted: false, ...extra});

  it('shows received entries as text only, with channel, process id and payload', async () => {
    const read = jest.fn().mockResolvedValue(answer({last_sequence: 1, channels: ['orders'],
      entries: [entry(1, 'orders', '<img src=x onerror=alert(1)>', 4242)]}));
    const {container} = render(<Panel {...props(read)} />);
    await flush();
    expect(screen.getAllByText('orders').length).toBeGreaterThan(0);
    expect(screen.getByText('<img src=x onerror=alert(1)>')).toBeInTheDocument();
    expect(container.querySelector('img')).toBeNull();
    expect(screen.getByText(/Process 4242/)).toBeInTheDocument();
    expect(screen.queryByText('Insert')).toBeNull();           // payloads are data: no editor-load action
    expect(read).toHaveBeenCalledWith(0);
  });

  it('asks only for what is newer than it holds', async () => {
    const read = jest.fn().mockResolvedValue(answer({last_sequence: 3, entries: [entry(3, 'c', 'p')]}));
    render(<Panel {...props(read)} />);
    await flush();
    await flush(FAST_MS);
    expect(read.mock.calls.map(([after]) => after)).toEqual([0, 3]);
  });

  it('polls at 2 seconds, backs off to 10 after 5 unchanged reads and stops when closed', async () => {
    const read = jest.fn().mockResolvedValue(answer());
    const {unmount} = render(<Panel {...props(read)} />);
    await flush();
    for (let i = 0; i < 4; i += 1) await flush(FAST_MS);
    const settled = read.mock.calls.length;
    expect(settled).toBe(5);               // five reads with no change
    await flush(FAST_MS);
    expect(read.mock.calls.length).toBe(settled);              // the next read is 10 seconds away
    await flush(SLOW_MS - FAST_MS);
    expect(read.mock.calls.length).toBe(settled + 1);
    unmount();
    await flush(SLOW_MS * 3);
    expect(read.mock.calls.length).toBe(settled + 1);
  });

  it('filters by channel and payload', async () => {
    const read = jest.fn().mockResolvedValue(answer({last_sequence: 2,
      entries: [entry(1, 'jobs', 'alpha'), entry(2, 'orders', 'beta')]}));
    render(<Panel {...props(read)} />);
    await flush();
    fireEvent.change(screen.getByLabelText('Filter by channel'), {target: {value: 'jobs'}});
    expect(screen.queryByText('beta')).toBeNull();
    expect(screen.getByText('alpha')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Filter by channel'), {target: {value: ''}});
    fireEvent.change(screen.getByLabelText('Filter by payload'), {target: {value: 'BET'}});
    expect(screen.getByText('beta')).toBeInTheDocument();
    expect(screen.queryByText('alpha')).toBeNull();
  });

  it('listens, stops listening and sends through the command seam', async () => {
    const read = jest.fn().mockResolvedValue(answer({channels: ['jobs']}));
    const p = props(read);
    render(<Panel {...p} />);
    await flush();
    fireEvent.change(screen.getByLabelText('Channel to listen to'), {target: {value: 'orders'}});
    await act(async () => { fireEvent.click(screen.getAllByText('Listen')[0]); });
    expect(p.command).toHaveBeenCalledWith('listen', 'orders', undefined);
    await act(async () => { fireEvent.click(screen.getByText('Stop listening')); });
    expect(p.command).toHaveBeenCalledWith('unlisten', 'jobs', undefined);
    fireEvent.change(screen.getByLabelText('Channel'), {target: {value: 'orders'}});
    fireEvent.change(screen.getByLabelText('Payload'), {target: {value: 'hi'}});
    await act(async () => { fireEvent.click(screen.getAllByText('Send')[1]); });
    expect(p.command).toHaveBeenCalledWith('send', 'orders', 'hi');
  });

  it('marks a listen or send Uncommitted while Auto-Commit is off, until the transaction ends', async () => {
    const read = jest.fn().mockResolvedValue(answer());
    const p = props(read, {autocommit: false, uncommitted: true});
    const {rerender} = render(<Panel {...p} />);
    await flush();
    fireEvent.change(screen.getByLabelText('Channel to listen to'), {target: {value: 'orders'}});
    await act(async () => { fireEvent.click(screen.getAllByText('Listen')[0]); });
    expect(screen.getByText(/orders: Uncommitted/)).toBeInTheDocument();
    rerender(<Panel {...p} uncommitted={false} />);
    expect(screen.queryByText(/Uncommitted/)).toBeNull();
  });

  it('shows the server message for a refused command and an unknown outcome as unknown', async () => {
    const read = jest.fn().mockResolvedValue(answer());
    const p = props(read);
    p.command = jest.fn().mockRejectedValueOnce({response: {data: {errormsg: 'permission denied'}}})
      .mockResolvedValueOnce({outcome: 'unknown'});
    render(<Panel {...p} />);
    await flush();
    fireEvent.change(screen.getByLabelText('Channel to listen to'), {target: {value: 'x'}});
    await act(async () => { fireEvent.click(screen.getAllByText('Listen')[0]); });
    expect(screen.getByText('permission denied')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Channel to listen to'), {target: {value: 'x'}});
    await act(async () => { fireEvent.click(screen.getAllByText('Listen')[0]); });
    expect(screen.getByText(/outcome is unknown/)).toBeInTheDocument();
    expect(p.command).toHaveBeenCalledTimes(2);                 // never retried by the panel
  });

  it('reports a failed read and keeps what it held', async () => {
    const read = jest.fn().mockResolvedValueOnce(answer({last_sequence: 1, entries: [entry(1, 'c', 'kept')]}))
      .mockRejectedValue({response: {data: {errormsg: 'could not be read'}}});
    render(<Panel {...props(read)} />);
    await flush();
    await flush(FAST_MS);
    expect(screen.getByText('could not be read')).toBeInTheDocument();
    expect(screen.getByText('kept')).toBeInTheDocument();
  });

  it('says when the session was replaced, clears the old entries, and offers the old channels without re-listening', async () => {
    const read = jest.fn()
      .mockResolvedValueOnce(answer({last_sequence: 1, channels: ['orders'], entries: [entry(1, 'orders', 'old')]}))
      .mockResolvedValue(answer({session_id: 's2', channels: [], last_sequence: 0}));
    const p = props(read);
    render(<Panel {...p} />);
    await flush();
    expect(screen.getByText('old')).toBeInTheDocument();
    await flush(FAST_MS);
    expect(screen.queryByText('old')).toBeNull();
    expect(screen.getByText(/session was replaced/)).toBeInTheDocument();
    expect(screen.getByText(/Channels that were active:/)).toBeInTheDocument();
    expect(p.command).not.toHaveBeenCalled();                   // no silent re-listen
    await act(async () => { fireEvent.click(screen.getByText('Listen again')); });
    expect(p.command).toHaveBeenCalledWith('listen', 'orders', undefined);
  });

  it('shows how many were dropped when the buffer overflowed', async () => {
    const read = jest.fn().mockResolvedValue(answer({dropped: 12}));
    render(<Panel {...props(read)} />);
    await flush();
    expect(screen.getByText(/Dropped so far:/)).toHaveTextContent('12');
  });

  it('clears the held entries through the host', async () => {
    const read = jest.fn().mockResolvedValue(answer({last_sequence: 1, entries: [entry(1, 'c', 'gone')]}));
    const p = props(read);
    render(<Panel {...p} />);
    await flush();
    await act(async () => { fireEvent.click(screen.getByText('Clear')); });
    expect(p.clear).toHaveBeenCalled();
    expect(screen.queryByText('gone')).toBeNull();
  });
});
