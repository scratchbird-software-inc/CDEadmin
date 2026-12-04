/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Hands what the host decided to the desktop shell: the tray status (colour, unread count, tooltip) and
// the notifications to raise (docs/USER_DASHBOARD.md section 6). The host decides all of it - what is
// worth a notification, quiet hours, mutes, what a locked dashboard may say, never twice
// (web/pgadmin/cdeadmin/user_dashboard/alerts.py) - so this only forwards. The shell is Electron; in a
// browser there is no bridge and this does nothing.

import {useEffect} from 'react';

export function desktopAttention(win = typeof window === 'undefined' ? null : window) {
  const bridge = win?.electronUI?.attention;
  return bridge && typeof bridge.setStatus === 'function' ? bridge : null;
}

export function useAttentionBridge({view, bridge = null}) {
  useEffect(() => {
    const desktop = bridge || desktopAttention();
    if (!desktop || !view?.tray) return;
    desktop.setStatus(view.tray);
    (view.notifications || []).forEach((notification) => desktop.notify(notification));
  }, [view, bridge]);
}
