/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// A per-module command bus for the icon bar and menus. A screen that can do something registers it by name while it is shown and unregisters it when it
// goes; the icon bar enables a control only while its command is registered, so a button never claims something the open screen cannot do. A per-window
// convenience; nothing here is stored. Each module makes its own bus, so one module's commands never light up another's controls.

import {useEffect, useRef, useSyncExternalStore} from 'react';
import PropTypes from 'prop-types';

export function createCommandBus() {
  const handlers = new Map();
  const listeners = new Set();
  let names = Object.freeze([]);
  const emit = () => {
    names = Object.freeze([...handlers.keys()].sort());
    listeners.forEach((listener) => listener());
  };
  const commands = {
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
  const useCommands = () => useSyncExternalStore(commands.subscribe, commands.names);
  // Renders nothing; registers each command whose value is a function, and drops it when the value becomes null or the screen unmounts.
  function CommandBinder({commands: wanted}) {
    const ref = useRef(wanted);
    ref.current = wanted;
    const key = Object.keys(wanted).filter((name) => typeof wanted[name] === 'function').sort().join('|');
    useEffect(() => {
      const offs = key ? key.split('|').map((name) => commands.register(name, (...args) => ref.current[name]?.(...args))) : [];
      return () => offs.forEach((off) => off());
    }, [key]);
    return null;
  }
  CommandBinder.propTypes = {commands: PropTypes.object.isRequired};
  return {commands, useCommands, CommandBinder};
}
