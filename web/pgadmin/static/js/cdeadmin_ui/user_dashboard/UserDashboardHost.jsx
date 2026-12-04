/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Fetches the dashboard's data on the refresh interval its mode allows and keeps
// the last good answer of each tile, so a source that stops answering shows its
// last value marked stale instead of zero (docs/USER_DASHBOARD.md section 4). It also
// holds the user's layout, the Customise view, and the attention feed's seen and
// acknowledged acts, and hands the feed to the desktop shell (tray and notifications).

import {useCallback, useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import UserDashboard from './UserDashboard';
import CustomiseDashboard from './CustomiseDashboard';
import {UserDashboardClient} from './userDashboardClient';
import {STANDARD_TILES} from './tileContract';
import {refreshSeconds, allowsEditing} from './modes';
import {defaultLayout, normaliseLayout} from './layout';
import {useAttentionBridge} from './attentionBridge';

// The fastest interval any tile asks for in this mode.
export function pollSeconds(mode) {
  const intervals = STANDARD_TILES
    .map((tile) => refreshSeconds(tile, mode)).filter(Boolean);
  return intervals.length ? Math.min(...intervals) : 60;
}

export default function UserDashboardHost({
  client = null, mode = 'open', permissions = [], onAction, onUnlockRequest,
  setIntervalFn = setInterval, clearIntervalFn = clearInterval, bridge = null,
}) {
  const api = useRef(client || new UserDashboardClient());
  const [payload, setPayload] = useState(null);
  const [layout, setLayout] = useState(() => defaultLayout(STANDARD_TILES));
  const [customising, setCustomising] = useState(false);
  const lastGood = useRef({});

  const load = useCallback(async () => {
    try {
      const next = await api.current.summary();
      if (next?.tiles) {
        Object.entries(next.tiles).forEach(([id, tile]) => {
          if (tile.status === 'ok') lastGood.current[id] = tile;
        });
      }
      setPayload(next);
    } catch {
      // The whole answer failed: every tile keeps its last value, marked stale.
      setPayload((previous) => {
        const tiles = {};
        STANDARD_TILES.forEach(({id}) => {
          tiles[id] = {
            status: 'unavailable', as_of: previous?.as_of || null, data: {},
            reason: 'The dashboard could not be reached.',
          };
        });
        return {as_of: previous?.as_of || null, tiles};
      });
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setIntervalFn(load, pollSeconds(mode) * 1000);
    return () => clearIntervalFn(timer);
  }, [load, mode, setIntervalFn, clearIntervalFn]);

  // The user's layout; a failure to read it leaves the standard dashboard in place.
  useEffect(() => {
    let live = true;
    Promise.resolve(api.current.layout?.())
      .then((stored) => { if (live && stored) setLayout(normaliseLayout(STANDARD_TILES, stored)); })
      .catch(() => {});
    return () => { live = false; };
  }, []);

  // Only the open mode edits: leaving it closes Customise.
  useEffect(() => {
    if (!allowsEditing(mode)) setCustomising(false);
  }, [mode]);

  // Seeing the feed marks it seen (not acknowledged, and nothing is removed).
  useEffect(() => {
    const unseen = (payload?.tiles?.attention?.data?.items || []).some((item) => !item.seen && !item.cleared_at);
    if (mode === 'open' && !customising && unseen) {
      Promise.resolve(api.current.markSeen?.()).catch(() => {});
    }
  }, [payload, mode, customising]);

  useAttentionBridge({payload, mode, layout, bridge});

  const acknowledge = useCallback(async (id) => {
    try {
      await api.current.acknowledge(id);
    } finally {
      load();
    }
  }, [load]);

  const save = useCallback(async (next) => {
    const stored = await api.current.saveLayout(next);
    setLayout(normaliseLayout(STANDARD_TILES, stored || next));
  }, []);

  const reset = useCallback(async () => {
    const stored = await api.current.resetLayout();
    setLayout(normaliseLayout(STANDARD_TILES, stored || defaultLayout(STANDARD_TILES)));
  }, []);

  if (customising && allowsEditing(mode)) {
    return <CustomiseDashboard tiles={STANDARD_TILES} layout={layout} permissions={permissions}
      onSave={save} onReset={reset} onClose={() => setCustomising(false)} />;
  }
  return <UserDashboard payload={payload} mode={mode} permissions={permissions} layout={layout}
    lastGood={lastGood.current} onAction={onAction} onUnlockRequest={onUnlockRequest}
    onCustomise={() => setCustomising(true)} onAcknowledge={acknowledge} />;
}

UserDashboardHost.propTypes = {
  client: PropTypes.object, mode: PropTypes.string, permissions: PropTypes.array,
  onAction: PropTypes.func, onUnlockRequest: PropTypes.func,
  setIntervalFn: PropTypes.func, clearIntervalFn: PropTypes.func, bridge: PropTypes.object,
};
