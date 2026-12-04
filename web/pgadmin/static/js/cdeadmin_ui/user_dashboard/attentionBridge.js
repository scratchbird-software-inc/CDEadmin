/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Carries the attention feed to the desktop shell: the tray colour and unread count in
// every mode, and a notification for each new warning or critical item while the window is
// minimised or the dashboard is locked (docs/USER_DASHBOARD.md section 6). The shell is
// Electron; where it is absent (a browser) this does nothing and the page is unchanged.
// What to say is decided in notifications.js; this only keeps the state between answers.

import {useEffect, useRef} from 'react';
import {notificationPlan, trayStatus} from './notifications';

export function desktopAttention(win = typeof window === 'undefined' ? null : window) {
  const bridge = win?.electronUI?.attention;
  return bridge && typeof bridge.setStatus === 'function' ? bridge : null;
}

export function useAttentionBridge({payload, mode, layout, bridge = null, now = () => new Date()}) {
  const announced = useRef(null);
  useEffect(() => {
    const desktop = bridge || desktopAttention();
    const tile = payload?.tiles?.attention;
    if (!desktop || !tile || tile.status !== 'ok') return;
    const items = tile.data?.items || [];
    const view = mode === 'locked' ? (layout?.locked?.attention || 'status') : 'full';
    desktop.setStatus(trayStatus(tile.data?.summary, {view}));
    if (announced.current === null) {
      // What was already there when this Robin started is not news.
      announced.current = new Set(items.map((item) => item.id));
      return;
    }
    const plan = notificationPlan({
      items, announced: announced.current, mode, view, alerts: layout?.alerts || {}, now: now(),
    });
    announced.current = plan.announced;
    plan.notifications.forEach((notification) => desktop.notify(notification));
  }, [payload, mode, layout, bridge, now]);
}
