/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Select} from '../../primitives/Choice';
import {SearchField} from '../../primitives/AdvancedControls';
import {Banner} from '../../feedback/Indicators';
import {
  KEYS_CHANGED_EVENT,
  comboFromEvent,
  effectiveKeys,
  keyConflicts,
  keyRejection,
  loadUserKeys,
  saveUserKeys,
} from '../../commands/KeyboardDispatcher';
import {commandRegistry} from '../../commands/CommandRegistry';
import {KEYS_SYNC_EVENT} from '../../commands/userKeysSync';

const NEW_KEY = '__new__';
const MAX_COMMANDS_SHOWN = 200;
const KEYBINDINGS_URL = '/cdeadmin/api/ui/keybindings';

const SCOPE_LABELS = Object.freeze({
  global: 'Everywhere', tree: 'Object tree', editor: 'SQL editor', grid: 'Data grid', form: 'Forms and dialogs', debugger: 'Debugger',
});

/**
 * Keyboard Shortcuts (G-2): the shared key table with each user's own keys on top. A row's key is changed by pressing the
 * new combination; a combination another command already uses in an overlapping scope is refused, naming that command.
 * Below the table a user can put a key on any registered command (their own keys). Changes are kept with the user on the server and in this browser (loadUserKeys/saveUserKeys), and reach every open dispatcher at once.
 */
export function KeyboardShortcutsEditor({fetchImpl = null}) {
  const [table, setTable] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [overrides, setOverrides] = useState(() => loadUserKeys().overrides);
  const [capturing, setCapturing] = useState(null);
  const [message, setMessage] = useState(null);
  const [filter, setFilter] = useState('');
  const overridesRef = useRef(overrides);
  overridesRef.current = overrides;
  const [userBindings, setUserBindings] = useState(() => loadUserKeys().userBindings);
  const userBindingsRef = useRef(userBindings);
  userBindingsRef.current = userBindings;
  const [newCommand, setNewCommand] = useState('');
  const [newScope, setNewScope] = useState('global');
  const [commandFilter, setCommandFilter] = useState('');
  const [syncFailed, setSyncFailed] = useState(false);
  const newRef = useRef({command: '', scope: 'global'});
  newRef.current = {command: newCommand, scope: newScope};
  const commandOptions = useMemo(() => commandRegistry.list()
    .map((command) => ({value: command.id, label: command.label || command.id}))
    .sort((a, b) => String(a.label).localeCompare(String(b.label))), []);
  // Over a thousand commands are registered, so the list is narrowed by what the user types (the chosen one always stays in it).
  const shownCommands = useMemo(() => {
    const needle = commandFilter.trim().toLowerCase();
    if(!needle) return commandOptions.slice(0, MAX_COMMANDS_SHOWN);
    const hits = commandOptions.filter((option) => `${option.label} ${option.value}`.toLowerCase().includes(needle));
    const chosen = commandOptions.find((option) => option.value === newCommand);
    return [...(chosen && !hits.includes(chosen) ? [chosen] : []), ...hits.slice(0, MAX_COMMANDS_SHOWN)];
  }, [commandOptions, commandFilter, newCommand]);

  // The user's keys arrive from the server after this editor opened (or change in another window): show what is stored now.
  // Heard also after this editor's own save, which stored what is already shown.
  useEffect(() => {
    const reread = () => {
      const stored = loadUserKeys();
      setOverrides(stored.overrides);
      setUserBindings(stored.userBindings);
    };
    const onSync = (event) => setSyncFailed(event.detail?.ok === false);
    window.addEventListener(KEYS_CHANGED_EVENT, reread);
    window.addEventListener(KEYS_SYNC_EVENT, onSync);
    return () => {
      window.removeEventListener(KEYS_CHANGED_EVENT, reread);
      window.removeEventListener(KEYS_SYNC_EVENT, onSync);
    };
  }, []);

  useEffect(() => {
    const runFetch = fetchImpl || (typeof fetch === 'function' ? fetch : null);
    if(!runFetch) {
      setLoadError(gettext('The key table could not be loaded.'));
      return undefined;
    }
    let active = true;
    Promise.resolve(runFetch(KEYBINDINGS_URL, {credentials: 'same-origin'}))
      .then((res) => (res?.ok ? res.json() : null))
      .then((json) => {
        if(!active) return;
        if(json?.success === 1 && Array.isArray(json.data?.bindings)) setTable(json.data);
        else setLoadError(gettext('The key table could not be loaded.'));
      })
      .catch(() => active && setLoadError(gettext('The key table could not be loaded.')));
    return () => {
      active = false;
    };
  }, [fetchImpl]);

  const persist = useCallback((next) => {
    setOverrides(next);
    saveUserKeys({...loadUserKeys(), overrides: next});
  }, []);

  const persistUser = useCallback((next) => {
    setUserBindings(next);
    saveUserKeys({...loadUserKeys(), userBindings: next});
  }, []);

  useEffect(() => {
    if(!capturing || !table) return undefined;
    const onKeyDown = (event) => {
      // While a key is being chosen nothing else may act on it (including the dialog's own Escape).
      event.preventDefault();
      event.stopPropagation();
      if(event.key === 'Escape' && !event.ctrlKey && !event.altKey && !event.shiftKey && !event.metaKey) {
        setCapturing(null);
        setMessage(null);
        return;
      }
      const text = comboFromEvent(event);
      if(!text) return;
      const mine = userBindingsRef.current.find((entry) => entry.id === capturing);
      const adding = capturing === NEW_KEY;
      const binding = table.bindings.find((entry) => entry.id === capturing);
      const rejected = keyRejection(text);
      if(rejected) {
        setMessage({intent: 'warning', text: gettext('%s cannot be used: %s', text, gettext(rejected))});
        return;
      }
      // A new key is compared as if it already existed, in the scope chosen for it.
      const probe = adding ? [...userBindingsRef.current, {id: NEW_KEY, scope: newRef.current.scope, key: '', label: ''}] : userBindingsRef.current;
      const clash = keyConflicts(table, overridesRef.current, capturing, text, probe);
      if(clash.length) {
        setMessage({intent: 'warning', text: gettext('%s is already used by "%s". Choose another key.', text, gettext(clash[0].label))});
        return;
      }
      if(adding || mine) {
        const label = adding ? (commandOptions.find((option) => option.value === newRef.current.command)?.label ?? newRef.current.command) : mine.label;
        const next = adding ?
          [...userBindingsRef.current, {id: `user.${Date.now().toString(36)}`, commandId: newRef.current.command, scope: newRef.current.scope, key: text, label}] :
          userBindingsRef.current.map((entry) => (entry.id === capturing ? {...entry, key: text} : entry));
        persistUser(next);
        setCapturing(null);
        setMessage({intent: 'success', text: gettext('"%s" is now %s.', label, text)});
        return;
      }
      const next = {...overridesRef.current};
      if(text === binding.key && !(binding.aliases ?? []).length) delete next[capturing];
      else next[capturing] = text;
      persist(next);
      setCapturing(null);
      setMessage({intent: 'success', text: gettext('"%s" is now %s.', gettext(binding.label), text)});
    };
    window.addEventListener('keydown', onKeyDown, true);
    return () => window.removeEventListener('keydown', onKeyDown, true);
  }, [capturing, table, persist, persistUser, commandOptions]);

  const rows = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    return (table?.bindings ?? [])
      .filter((binding) => binding.status === 'active')
      .filter((binding) => !needle || `${gettext(binding.label)} ${binding.label} ${gettext(SCOPE_LABELS[binding.scope] ?? binding.scope)} ${effectiveKeys(binding, overrides).join(' ')}`.toLowerCase().includes(needle));
  }, [table, filter, overrides]);

  const customised = Object.keys(overrides).length;

  return (
    <div data-test="keyboard-shortcuts-editor" style={{display: 'flex', flexDirection: 'column', gap: 10}}>
      <div style={{fontSize: '0.78rem', color: 'var(--sr-text-secondary)'}}>
        {gettext('Choose Change, then press the new key. A key must include Ctrl or Alt (the function keys can stand alone). Escape cancels. Your keys are kept with your account on the server and apply at once.')}
      </div>
      {loadError && <Banner intent="warning">{loadError}</Banner>}
      {syncFailed && <Banner intent="warning">{gettext('The server did not accept your keys. They are kept in this browser only until it does.')}</Banner>}
      {message && <Banner intent={message.intent}>{message.text}</Banner>}
      <div style={{display: 'flex', gap: 8, alignItems: 'flex-end'}}>
        <div style={{flex: 1}}>
          <SearchField label={gettext('Find a command or key')} value={filter} onChange={(value) => setFilter(value)} />
        </div>
        <Button disabled={!customised} onClick={() => {
          persist({});
          setCapturing(null);
          setMessage({intent: 'success', text: gettext('All keys are back to their defaults.')});
        }}>{gettext('Reset all')}</Button>
      </div>
      <div style={{maxHeight: 420, overflow: 'auto'}}>
        <table style={{width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem'}}>
          <thead>
            <tr style={{textAlign: 'left'}}>
              <th>{gettext('Command')}</th><th>{gettext('Where')}</th><th>{gettext('Key')}</th><th />
            </tr>
          </thead>
          <tbody>
            {rows.map((binding) => {
              const keys = effectiveKeys(binding, overrides);
              const changed = Object.prototype.hasOwnProperty.call(overrides, binding.id);
              const unbound = changed && !overrides[binding.id];
              const waiting = capturing === binding.id;
              return (
                <tr key={binding.id} data-binding={binding.id}>
                  <td>{gettext(binding.label)}</td>
                  <td>{gettext(SCOPE_LABELS[binding.scope] ?? binding.scope)}</td>
                  <td style={{fontFamily: 'var(--sr-font-mono, monospace)'}} data-test="binding-key">
                    {waiting ? gettext('Press the new key…') : (unbound ? gettext('No key') : keys.join(' / '))}
                    {changed && !waiting && <span style={{opacity: 0.7}}> {unbound ? gettext('(removed; default %s)', binding.key) : gettext('(yours; default %s)', binding.key)}</span>}
                  </td>
                  <td style={{whiteSpace: 'nowrap'}}>
                    <Button onClick={() => {
                      setMessage(null);
                      setCapturing(waiting ? null : binding.id);
                    }}>{waiting ? gettext('Cancel') : gettext('Change')}</Button>
                    {!unbound && !waiting && (
                      <Button onClick={() => {
                        persist({...overrides, [binding.id]: ''});
                        setMessage({intent: 'success', text: gettext('"%s" no longer has a key.', gettext(binding.label))});
                      }}>{gettext('Remove key')}</Button>
                    )}
                    {changed && (
                      <Button onClick={() => {
                        const next = {...overrides};
                        delete next[binding.id];
                        persist(next);
                        setMessage({intent: 'success', text: gettext('"%s" is back to %s.', gettext(binding.label), binding.key)});
                      }}>{gettext('Reset')}</Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div data-test="own-keys" style={{display: 'flex', flexDirection: 'column', gap: 8}}>
        <div style={{fontWeight: 600}}>{gettext('Your own keys')}</div>
        <div style={{fontSize: '0.78rem', color: 'var(--sr-text-secondary)'}}>
          {gettext('Put a key on any command that is available to bind. Choose the command and where the key works, then choose Add a key and press it.')}
        </div>
        {commandOptions.length === 0 && <Banner intent="info">{gettext('No commands are available to bind yet.')}</Banner>}
        <SearchField label={gettext('Find a command to bind')} value={commandFilter} onChange={(value) => setCommandFilter(value)} />
        <div style={{display: 'flex', gap: 8, alignItems: 'flex-end'}}>
          <div style={{flex: 2}}>
            <Select label={gettext('Command')} value={newCommand} options={shownCommands} onChange={(value) => setNewCommand(value)} />
          </div>
          <div style={{flex: 1}}>
            <Select
              label={gettext('Where')}
              value={newScope}
              options={Object.entries(SCOPE_LABELS).map(([value, text]) => ({value, label: gettext(text)}))}
              onChange={(value) => setNewScope(value)}
            />
          </div>
          <Button disabled={!newCommand} onClick={() => {
            setMessage(null);
            setCapturing(capturing === NEW_KEY ? null : NEW_KEY);
          }}>{capturing === NEW_KEY ? gettext('Cancel') : gettext('Add a key')}</Button>
        </div>
        {capturing === NEW_KEY && <div>{gettext('Press the new key…')}</div>}
        {userBindings.length > 0 && (
          <table style={{width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem'}}>
            <tbody>
              {userBindings.map((entry) => {
                const waiting = capturing === entry.id;
                return (
                  <tr key={entry.id} data-user-binding={entry.id}>
                    <td>{entry.label ?? entry.commandId}</td>
                    <td>{gettext(SCOPE_LABELS[entry.scope] ?? entry.scope)}</td>
                    <td style={{fontFamily: 'var(--sr-font-mono, monospace)'}} data-test="user-binding-key">{waiting ? gettext('Press the new key…') : entry.key}</td>
                    <td style={{whiteSpace: 'nowrap'}}>
                      <Button onClick={() => {
                        setMessage(null);
                        setCapturing(waiting ? null : entry.id);
                      }}>{waiting ? gettext('Cancel') : gettext('Change')}</Button>
                      <Button onClick={() => {
                        persistUser(userBindings.filter((other) => other.id !== entry.id));
                        if(waiting) setCapturing(null);
                        setMessage({intent: 'success', text: gettext('"%s" no longer has a key of its own.', entry.label ?? entry.commandId)});
                      }}>{gettext('Remove')}</Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

KeyboardShortcutsEditor.propTypes = {
  fetchImpl: PropTypes.func,
};
