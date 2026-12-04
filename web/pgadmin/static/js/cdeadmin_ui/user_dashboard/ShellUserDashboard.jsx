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

import {useCallback} from 'react';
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

// `mode` forces a mode (the resting cover passes 'resting'); otherwise the page
// follows the shell's session lock.
export default function ShellUserDashboard({mode: forced = null}) {
  const shell = useProjectShell();
  const mode = forced || (shell?.locked ? 'locked' : 'open');
  const onAction = useCallback((kind, id) => {
    // A connection chosen from My work opens where connections are browsed.
    const appId = kind === 'open_connection' ? QUICK_START_APPS.connect
      : kind === 'quick_start' ? QUICK_START_APPS[id] : null;
    if (appId) shell?.openApplication?.(appId);
  }, [shell]);
  return <UserDashboardHost mode={mode} onAction={onAction} />;
}

ShellUserDashboard.propTypes = {mode: PropTypes.string};
