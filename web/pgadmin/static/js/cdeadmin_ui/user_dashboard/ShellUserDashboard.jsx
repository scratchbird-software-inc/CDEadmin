/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The dashboard as the shell shows it: the mode follows the shell's session lock,
// and a quick start opens the application it names. It is not exported from the
// package index because it reads the shell, which the index also exports.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import {useProjectShell} from '../shell/ProjectShell';
import UserDashboardHost from './UserDashboardHost';

// The application each quick start opens (ids as the shell registers them).
export const QUICK_START_APPS = Object.freeze({
  new_query: 'sql-editor',
  new_job: 'analytics',
  connect: 'data-navigator',
  open_last_project: 'project-explorer',
});

// The window is minimised (or its tab is hidden): the dashboard slows its refresh to the
// minimised rate and the tray carries the status (docs/USER_DASHBOARD.md section 3).
export function useWindowHidden(doc = typeof document === 'undefined' ? null : document) {
  const [hidden, setHidden] = useState(Boolean(doc?.hidden));
  useEffect(() => {
    if (!doc) return undefined;
    const update = () => setHidden(Boolean(doc.hidden));
    doc.addEventListener('visibilitychange', update);
    return () => doc.removeEventListener('visibilitychange', update);
  }, [doc]);
  return hidden;
}

// `mode` forces a mode (the resting cover passes 'resting'); otherwise the page
// follows the shell's session lock.
export default function ShellUserDashboard({mode: forced = null, onUnlockRequest = undefined}) {
  const shell = useProjectShell();
  const hidden = useWindowHidden();
  // Locked stays locked (it is a stricter mode); otherwise a hidden window is minimised.
  const base = shell?.locked ? 'locked' : 'open';
  const mode = forced || (hidden && base !== 'locked' ? 'minimised' : base);
  const onAction = useCallback((kind, id) => {
    // A connection chosen from My work, or an attention item about one, opens where
    // connections are browsed.
    const appId = kind === 'open_connection' || kind === 'open_attention_item' ? QUICK_START_APPS.connect
      : kind === 'quick_start' ? QUICK_START_APPS[id] : null;
    if (appId) shell?.openApplication?.(appId);
  }, [shell]);
  return <UserDashboardHost mode={mode} onAction={onAction} onUnlockRequest={onUnlockRequest} />;
}

ShellUserDashboard.propTypes = {mode: PropTypes.string, onUnlockRequest: PropTypes.func};
