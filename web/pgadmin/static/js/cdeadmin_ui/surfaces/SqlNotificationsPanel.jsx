/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* Notifications received by the editor's retained session (sql_editor_notifications.rst NTF-11). Shown only when the
 * engine declares the sql_notifications capability. Payloads are data from other sessions: rendered as text, never as
 * markup, never offered to the editor as SQL. */

import PropTypes from 'prop-types';
import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import gettext from 'sources/gettext';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {TextField} from '../primitives/Field';
import {Banner} from '../feedback/Indicators';

export const FAST_MS = 2000;
export const SLOW_MS = 10000;
export const IDLE_READS_BEFORE_BACKOFF = 5;
const MAX_SHOWN = 500;

/** Reads every 2 seconds, and every 10 after 5 reads with no change. */
export function nextDelay(unchangedReads) {
  return unchangedReads >= IDLE_READS_BEFORE_BACKOFF ? SLOW_MS : FAST_MS;
}

/** Newest first; ``channel`` and ``text`` are case-insensitive substring filters. */
export function filterEntries(entries, channel, text) {
  const c = (channel || '').trim().toLowerCase();
  const t = (text || '').trim().toLowerCase();
  return [...entries].filter((e) => (!c || e.channel.toLowerCase().includes(c)) &&
    (!t || e.payload.toLowerCase().includes(t))).sort((a, b) => b.sequence - a.sequence);
}

/** Merge a read into the held entries, keeping at most the buffer's own size. */
export function mergeEntries(held, incoming) {
  if (!incoming.length) return held;
  const seen = new Set(held.map((e) => e.sequence));
  return [...held, ...incoming.filter((e) => !seen.has(e.sequence))].slice(-MAX_SHOWN);
}

function reason(error, fallback) {
  return error?.response?.data?.errormsg || error?.message || fallback;
}

function when(seconds) {
  try { return new Date(seconds * 1000).toLocaleTimeString(); } catch { return ''; }
}

/**
 * ``read(afterSequence)`` and ``clear()`` call the host; ``command(kind, channel, payload)`` runs LISTEN, UNLISTEN or
 * send through the editor's session. ``autocommit`` and ``uncommitted`` come from the editor's transaction state.
 */
export default function SqlNotificationsPanel({read, clear, command, autocommit, uncommitted}) {
  const [entries, setEntries] = useState([]);
  const [channels, setChannels] = useState([]);
  const [dropped, setDropped] = useState(0);
  const [sessionState, setSessionState] = useState('none');
  const [error, setError] = useState('');
  const [commandError, setCommandError] = useState('');
  const [notice, setNotice] = useState(null);
  const [pending, setPending] = useState([]);
  const [channelFilter, setChannelFilter] = useState('');
  const [textFilter, setTextFilter] = useState('');
  const [listenTo, setListenTo] = useState('');
  const [sendChannel, setSendChannel] = useState('');
  const [sendPayload, setSendPayload] = useState('');
  const after = useRef(0);
  const sessionRef = useRef(null);
  const channelsRef = useRef([]);
  const unchanged = useRef(0);
  const timer = useRef(null);
  const alive = useRef(true);

  const apply = useCallback((response) => {
    const previous = sessionRef.current;
    const current = response.session_id || null;
    const lost = response.session_state === 'lost';
    if ((previous && previous !== current) || lost) {
      // NTF-10: nothing is re-listened for the person; the old listens are offered back.
      setNotice({reason: lost ? gettext('The session was lost.') : gettext('The session was replaced, so its listens are gone.'),
        channels: channelsRef.current});
      after.current = 0;
      setEntries([]);
    }
    sessionRef.current = current;
    const sequence = response.last_sequence || 0;
    const grew = sequence > after.current;
    const fresh = (response.entries || []);
    if (grew) setEntries((held) => mergeEntries(held, fresh));
    if (sequence > after.current) after.current = sequence;
    const nextChannels = response.channels_known ? response.channels : channelsRef.current;
    const changedChannels = JSON.stringify(nextChannels) !== JSON.stringify(channelsRef.current);
    channelsRef.current = nextChannels;
    setChannels(nextChannels);
    setDropped(response.dropped || 0);
    setSessionState(response.session_state || 'none');
    unchanged.current = grew || changedChannels || lost ? 0 : unchanged.current + 1;
  }, []);

  const tick = useCallback(async () => {
    try {
      const response = await read(after.current);
      if (!alive.current) return;
      if (response) apply(response);
      setError('');
    } catch (e) {
      // NTF-12: a failed read reports itself and leaves what is held.
      if (alive.current) setError(reason(e, gettext('Notifications could not be read.')));
      unchanged.current += 1;
    }
    if (alive.current) timer.current = setTimeout(tick, nextDelay(unchanged.current));
  }, [read, apply]);

  useEffect(() => {
    alive.current = true;
    tick();
    return () => { alive.current = false; clearTimeout(timer.current); };
  }, [tick]);

  useEffect(() => { if (!uncommitted) setPending([]); }, [uncommitted]);

  const refreshNow = () => { clearTimeout(timer.current); unchanged.current = 0; tick(); };

  const run = async (kind, channel, payload) => {
    setCommandError('');
    try {
      const outcome = await command(kind, channel, payload);
      if (outcome?.outcome === 'unknown') {
        setCommandError(gettext('The outcome is unknown: the connection was lost during the statement. It was not retried.'));
      } else if (!autocommit) {
        setPending((cur) => [...cur, {id: `${Date.now()}-${cur.length}`, kind, channel}]);
      }
    } catch (e) {
      setCommandError(reason(e, gettext('The command failed.')));
    }
    refreshNow();
  };

  const shown = useMemo(() => filterEntries(entries, channelFilter, textFilter), [entries, channelFilter, textFilter]);
  const label = {listen: gettext('Listen'), unlisten: gettext('Stop listening'), send: gettext('Send')};

  return <Box data-cdeadmin-qa-key="sql-surface-notifications" sx={{p: 1.5, display: 'grid', gap: 1}}>
    <strong>{gettext('Notifications')}</strong>
    <div style={{fontSize: '0.74rem', opacity: 0.75}}>
      {gettext('A notification is delivered to listeners only when the sending transaction commits. LISTEN and UNLISTEN inside a transaction take effect at its commit and are undone by a rollback. A session does not receive its own notifications unless it listens on the channel. Notifications are kept in memory for this session only.')}
    </div>
    {sessionState === 'none' && <div style={{fontSize: '0.78rem', opacity: 0.75}}>
      {gettext('This editor has no open session yet. Listen to a channel to open one.')}</div>}
    {notice && <Banner status="warning">
      {notice.reason} {gettext('Notifications received before this point are gone.')}
      {notice.channels.length > 0 && <span> {gettext('Channels that were active:')} {notice.channels.join(', ')}.{' '}
        <Button size="small" onClick={() => { notice.channels.forEach((c) => run('listen', c)); setNotice(null); }}>
          {gettext('Listen again')}</Button></span>}
      {' '}<Button size="small" onClick={() => setNotice(null)}>{gettext('Dismiss')}</Button>
    </Banner>}
    {error && <Banner status="error">{error}</Banner>}
    {commandError && <Banner status="error">{commandError}</Banner>}
    {dropped > 0 && <Banner status="warning">
      {gettext('The oldest notifications were dropped to keep the buffer bounded. Dropped so far:')} {dropped}</Banner>}
    {pending.length > 0 && <div style={{fontSize: '0.74rem'}}>
      {pending.map((p) => <div key={p.id}>{label[p.kind]} {p.channel}: {gettext('Uncommitted')}</div>)}</div>}

    <div style={{fontSize: '0.72rem', fontWeight: 600, opacity: 0.8}}>{gettext('Listening to')}</div>
    {channels.length === 0 && <div style={{fontSize: '0.78rem', opacity: 0.75}}>{gettext('No channels.')}</div>}
    {channels.map((c) => <div key={c} style={{display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center'}}>
      <span style={{overflowWrap: 'anywhere'}}>{c}</span>
      <Button size="small" onClick={() => run('unlisten', c)}>{gettext('Stop listening')}</Button>
    </div>)}
    <div style={{display: 'flex', gap: 6, alignItems: 'flex-end'}}>
      <TextField label={gettext('Channel to listen to')} value={listenTo} onChange={(e) => setListenTo(e.target.value)} />
      <Button size="small" disabled={!listenTo.trim()} onClick={() => { run('listen', listenTo); setListenTo(''); }}>
        {gettext('Listen')}</Button>
    </div>

    <div style={{fontSize: '0.72rem', fontWeight: 600, opacity: 0.8}}>{gettext('Send')}</div>
    <TextField label={gettext('Channel')} value={sendChannel} onChange={(e) => setSendChannel(e.target.value)} />
    <TextField label={gettext('Payload')} value={sendPayload} onChange={(e) => setSendPayload(e.target.value)} />
    <Button size="small" disabled={!sendChannel.trim()} onClick={() => run('send', sendChannel, sendPayload)}>
      {gettext('Send')}</Button>

    <div style={{fontSize: '0.72rem', fontWeight: 600, opacity: 0.8}}>{gettext('Received')}</div>
    <TextField label={gettext('Filter by channel')} value={channelFilter} onChange={(e) => setChannelFilter(e.target.value)} />
    <TextField label={gettext('Filter by payload')} value={textFilter} onChange={(e) => setTextFilter(e.target.value)} />
    <Button size="small" disabled={entries.length === 0} onClick={async () => {
      try { await clear(); setEntries([]); } catch (e) { setCommandError(reason(e, gettext('The buffer could not be cleared.'))); }
    }}>{gettext('Clear')}</Button>
    {entries.length === 0 && <div style={{fontSize: '0.78rem', opacity: 0.75}}>{gettext('Nothing received yet.')}</div>}
    {entries.length > 0 && shown.length === 0 && <div style={{fontSize: '0.78rem', opacity: 0.75}}>
      {gettext('No notification matches.')}</div>}
    {shown.map((e) => <div key={e.sequence} data-notification-sequence={e.sequence} style={{
      padding: 8, borderRadius: 6, border: '1px solid var(--sr-border-subtle)', display: 'grid', gap: 4}}>
      <div style={{display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: '0.72rem', opacity: 0.85}}>
        <span>{when(e.received_at)}</span>
        <span>{gettext('Process')} {e.sender_pid}</span>
      </div>
      <div style={{fontWeight: 600, overflowWrap: 'anywhere'}}>{e.channel}</div>
      <div style={{whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', fontSize: '0.8rem'}}>{e.payload}</div>
    </div>)}
  </Box>;
}

SqlNotificationsPanel.propTypes = {read: PropTypes.func.isRequired, clear: PropTypes.func.isRequired,
  command: PropTypes.func.isRequired, autocommit: PropTypes.bool, uncommitted: PropTypes.bool};

/** Binds the panel to the editor's host actions with stable callbacks, so the read loop is not restarted by re-renders. */
export function SqlNotificationsDrawer({callHost, autocommit, uncommitted}) {
  const host = useRef(callHost);
  host.current = callHost;
  const read = useCallback((afterSequence) => host.current('notifications_read', {after_sequence: afterSequence}), []);
  const clear = useCallback(() => host.current('notifications_clear'), []);
  const command = useCallback(
    (kind, channel, payload) => host.current('notifications_command', {command: kind, channel, payload}), []);
  return <SqlNotificationsPanel read={read} clear={clear} command={command}
    autocommit={Boolean(autocommit)} uncommitted={Boolean(uncommitted)} />;
}

SqlNotificationsDrawer.propTypes = {callHost: PropTypes.func.isRequired, autocommit: PropTypes.bool, uncommitted: PropTypes.bool};
