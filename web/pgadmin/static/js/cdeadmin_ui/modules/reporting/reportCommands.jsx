/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The commands the Reporting screens offer the icon bar and menus (docs/UI_REPORTING_SCREENS.md). A screen that can do something registers it by name while it is
// shown and unregisters it when it goes; the icon bar enables a control only while its command is registered, so a button never claims something the open screen
// cannot do. A per-window convenience; nothing here is stored.

import {useEffect, useRef, useSyncExternalStore} from 'react';
import PropTypes from 'prop-types';

const handlers = new Map();
const listeners = new Set();
let names = Object.freeze([]);

function emit() {
  names = Object.freeze([...handlers.keys()].sort());
  listeners.forEach((listener) => listener());
}

export const reportCommands = {
  register(name, fn) {
    handlers.set(name, fn);
    emit();
    return () => { if (handlers.get(name) === fn) { handlers.delete(name); emit(); } };
  },
  run(name, ...args) {
    const fn = handlers.get(name);
    if (!fn) return false;
    fn(...args);
    return true;
  },
  has: (name) => handlers.has(name),
  names: () => names,
  subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); },
};

export function useReportCommands() {
  return useSyncExternalStore(reportCommands.subscribe, reportCommands.names);
}

// Renders nothing; registers each command whose value is a function, and drops it when the value becomes null or the screen unmounts.
export function CommandBinder({commands}) {
  const ref = useRef(commands);
  ref.current = commands;
  const key = Object.keys(commands).filter((name) => typeof commands[name] === 'function').sort().join('|');
  useEffect(() => {
    const offs = key ? key.split('|').map((name) => reportCommands.register(name, (...args) => ref.current[name]?.(...args))) : [];
    return () => offs.forEach((off) => off());
  }, [key]);
  return null;
}
CommandBinder.propTypes = {commands: PropTypes.object.isRequired};
