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
// last value marked stale instead of zero (docs/USER_DASHBOARD.md section 4).

import {useCallback, useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import UserDashboard from './UserDashboard';
import {UserDashboardClient} from './userDashboardClient';
import {STANDARD_TILES} from './tileContract';
import {refreshSeconds} from './modes';

// The fastest interval any tile asks for in this mode.
export function pollSeconds(mode) {
  const intervals = STANDARD_TILES
    .map((tile) => refreshSeconds(tile, mode)).filter(Boolean);
  return intervals.length ? Math.min(...intervals) : 60;
}

export default function UserDashboardHost({
  client = null, mode = 'open', permissions = [], onAction, onUnlockRequest,
  setIntervalFn = setInterval, clearIntervalFn = clearInterval,
}) {
  const api = useRef(client || new UserDashboardClient());
  const [payload, setPayload] = useState(null);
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

  return <UserDashboard payload={payload} mode={mode} permissions={permissions}
    lastGood={lastGood.current} onAction={onAction}
    onUnlockRequest={onUnlockRequest} />;
}

UserDashboardHost.propTypes = {
  client: PropTypes.object, mode: PropTypes.string, permissions: PropTypes.array,
  onAction: PropTypes.func, onUnlockRequest: PropTypes.func,
  setIntervalFn: PropTypes.func, clearIntervalFn: PropTypes.func,
};
