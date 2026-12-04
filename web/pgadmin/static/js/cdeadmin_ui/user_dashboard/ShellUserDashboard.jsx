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
import {useProjectShell} from '../shell/ProjectShell';
import UserDashboardHost from './UserDashboardHost';

// The application each quick start opens (ids as the shell registers them).
export const QUICK_START_APPS = Object.freeze({
  new_query: 'sql-editor',
  new_job: 'analytics',
  connect: 'data-navigator',
  open_last_project: 'project-explorer',
});

export default function ShellUserDashboard() {
  const shell = useProjectShell();
  const mode = shell?.locked ? 'locked' : 'open';
  const onAction = useCallback((kind, id) => {
    if (kind !== 'quick_start') return;
    const appId = QUICK_START_APPS[id];
    if (appId) shell?.openApplication?.(appId);
  }, [shell]);
  return <UserDashboardHost mode={mode} onAction={onAction} />;
}
