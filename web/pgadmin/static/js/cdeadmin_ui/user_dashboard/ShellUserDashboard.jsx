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
import {workSelection} from '../modules/project_manager/workSelection';
import {healthSelection} from '../modules/health_reporter/healthSelection';
import {developerSelection} from '../modules/data_developer/developerSelection';

// The application each quick start opens (ids as the shell registers them).
// The Data Developer panel an attention item names, as the Streams list calls it.
const DEVELOPER_PANELS = Object.freeze({pipeline: 'pipelines', capture: 'capture', replication: 'replication'});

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
    if (kind === 'open_module') { shell?.openApplication?.(id); return; }
    if (kind === 'open_attention_item') {
      // The item says where it belongs (`action.open`): an asset, a health check, a Data Developer panel or a connection.
      const target = id?.action;
      const where = target && typeof target === 'object' ? target.open : null;
      if (where === 'asset') { workSelection.set({tab: 'home', asset: target.id || null}); shell?.openApplication?.('project-manager'); return; }
      if (where === 'health') { healthSelection.set({view: 'problems', key: target.key || null}); shell?.openApplication?.('health-reporter'); return; }
      if (where === 'data_developer') { developerSelection.showStatus(DEVELOPER_PANELS[target.panel] || target.panel); shell?.openApplication?.('data-developer'); return; }
      shell?.openApplication?.(QUICK_START_APPS.connect);                                   // a connection, or an item with no other place
      return;
    }
    // A connection chosen from My work opens where connections are browsed.
    const appId = kind === 'open_connection' ? QUICK_START_APPS.connect : kind === 'quick_start' ? QUICK_START_APPS[id] : null;
    if (appId) shell?.openApplication?.(appId);
  }, [shell]);
  return <UserDashboardHost mode={mode} onAction={onAction} onUnlockRequest={onUnlockRequest} />;
}

ShellUserDashboard.propTypes = {mode: PropTypes.string, onUnlockRequest: PropTypes.func};
