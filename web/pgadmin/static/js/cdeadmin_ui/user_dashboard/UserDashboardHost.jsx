/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Asks the host for the dashboard as it should look in the current mode, on the interval the host
// names, and draws it. The host decides everything about the content: which tiles, their order, what
// each may show while locked, which values are stale, how often to ask again, the tray and the
// notifications (web/pgadmin/cdeadmin/user_dashboard/view.py, docs/ENGINEERING_CONSTRAINTS.md EC-3).
// This holds only interaction state: the view it was given, whether Customise is open, and the layout
// being edited.

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import UserDashboard from './UserDashboard';
import CustomiseDashboard from './CustomiseDashboard';
import {UserDashboardClient} from './userDashboardClient';
import {allowsEditing} from './modes';
import {desktopAttention, useAttentionBridge} from './attentionBridge';

const FIRST_ASK_SECONDS = 10;
const UNREACHABLE = 'The dashboard could not be reached.';

// The host cannot be asked at all: what was shown stays, marked stale, never turned into zero.
function markUnreachable(view) {
  if (!view) return view;
  return {
    ...view,
    tiles: view.tiles.map((tile) => (tile.state === 'ok' ? {...tile, state: 'stale', reason: UNREACHABLE} : tile)),
  };
}

export default function UserDashboardHost({
  client = null, mode = 'open', onAction, onUnlockRequest,
  setIntervalFn = setInterval, clearIntervalFn = clearInterval, bridge = null,
}) {
  const api = useRef(client || new UserDashboardClient());
  const [view, setView] = useState(null);
  const [unreachable, setUnreachable] = useState(false);
  const [layoutAnswer, setLayoutAnswer] = useState(null);       // {layout, catalog} from the host
  const [customising, setCustomising] = useState(false);

  const load = useCallback(async () => {
    try {
      const next = await api.current.summary(mode, {
        notify: Boolean(bridge || desktopAttention()),
        tzOffset: new Date().getTimezoneOffset(),
      });
      if (next) {
        setView(next);
        setUnreachable(false);
      }
    } catch {
      setUnreachable(true);
      setView(markUnreachable);
    }
  }, [mode, bridge]);
  const loadRef = useRef(load);
  loadRef.current = load;

  useEffect(() => { load(); }, [load]);

  const pollSeconds = view?.poll_seconds || FIRST_ASK_SECONDS;
  useEffect(() => {
    const timer = setIntervalFn(() => loadRef.current(), pollSeconds * 1000);
    return () => clearIntervalFn(timer);
  }, [pollSeconds, setIntervalFn, clearIntervalFn]);

  // The user's layout and the catalog of tiles, for Customise; a failure to read it only means
  // Customise is not offered.
  useEffect(() => {
    let live = true;
    Promise.resolve(api.current.layout?.())
      .then((answer) => { if (live && answer?.layout) setLayoutAnswer(answer); })
      .catch(() => {});
    return () => { live = false; };
  }, []);

  // Only the open mode edits: leaving it closes Customise.
  useEffect(() => {
    if (!allowsEditing(mode)) setCustomising(false);
  }, [mode]);

  useAttentionBridge({view, bridge});

  const markSeen = useCallback(async () => {
    try { await api.current.markAttentionSeen(); } catch (error) { /* the next refresh shows the truth */ }
    load();
  }, [load]);

  const acknowledge = useCallback(async (id) => {
    try {
      await api.current.acknowledge(id);
    } finally {
      load();
    }
  }, [load]);

  const save = useCallback(async (next) => {
    const stored = await api.current.saveLayout(next);
    if (stored?.layout) setLayoutAnswer(stored);
    load();
  }, [load]);

  const reset = useCallback(async () => {
    const stored = await api.current.resetLayout();
    if (stored?.layout) setLayoutAnswer(stored);
    load();
  }, [load]);

  // Offered only when the client can read and set the journal's retention (a client without those methods hides the row).
  const journalSettings = useMemo(() => (
    typeof api.current.retention === 'function' && typeof api.current.setRetention === 'function'
      ? {get: () => api.current.retention(), set: (days) => api.current.setRetention(days)} : undefined
  ), []);

  if (customising && allowsEditing(mode) && layoutAnswer) {
    return <CustomiseDashboard catalog={layoutAnswer.catalog} layout={layoutAnswer.layout}
      onSave={save} onReset={reset} onClose={() => setCustomising(false)}
      journal={journalSettings} />;
  }
  return <UserDashboard view={view} mode={mode} unreachable={unreachable}
    onAction={onAction} onUnlockRequest={onUnlockRequest}
    onCustomise={layoutAnswer ? () => setCustomising(true) : undefined}
    onAcknowledge={acknowledge}
    onMarkSeen={typeof api.current.markAttentionSeen === 'function' ? markSeen : undefined} />;
}

UserDashboardHost.propTypes = {
  client: PropTypes.object, mode: PropTypes.string,
  onAction: PropTypes.func, onUnlockRequest: PropTypes.func,
  setIntervalFn: PropTypes.func, clearIntervalFn: PropTypes.func, bridge: PropTypes.object,
};
