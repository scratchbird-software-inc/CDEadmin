/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Registers a module's icon bar, menus and status line with its window in the shell (docs/UI_PATTERNS.md sections 5 and 6), and keeps them current: rebuilt when the
// screen (stateKey) or the commands the screen offers (available) change. build({pfx, available, handlers}) returns {actions, ribbonTabs, menus}; handlers are
// stable wrappers so a control always calls the latest closure.

import {useEffect, useRef} from 'react';
import {useProjectInstanceScope, useProjectShell} from '../../shell/ProjectShell';

export function useModuleChrome({prefix, handlers, available, stateKey, build, status}) {
  const shell = useProjectShell();
  const shellRef = useRef(shell);
  shellRef.current = shell;
  const instId = useProjectInstanceScope()?.instanceId || '';
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;
  const buildRef = useRef(build);
  buildRef.current = build;
  const statusRef = useRef(status);
  statusRef.current = status;
  const availableKey = available.join('|');
  useEffect(() => {
    const current = shellRef.current;
    if (!current?.updateInstance || !instId) return;
    const proxy = Object.fromEntries(Object.keys(handlersRef.current).map((name) => [name, (...args) => handlersRef.current[name](...args)]));
    const {actions, ribbonTabs, menus} = buildRef.current({pfx: `${prefix}.${instId}`, available: new Set(available), handlers: proxy});
    current.updateInstance(instId, {actions, ribbonTabs, menus, ribbonMode: 'ms-grouped', useUnderTabs: true, renderStatus: () => <span>{statusRef.current}</span>});
  }, [instId, stateKey, availableKey]);
}
