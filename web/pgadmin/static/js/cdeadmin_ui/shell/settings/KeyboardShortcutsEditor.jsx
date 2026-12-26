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
import {SearchField} from '../../primitives/AdvancedControls';
import {Banner} from '../../feedback/Indicators';
import {
  comboFromEvent,
  effectiveKeys,
  keyConflicts,
  keyRejection,
  loadUserKeys,
  saveUserKeys,
} from '../../commands/KeyboardDispatcher';

const KEYBINDINGS_URL = '/cdeadmin/api/ui/keybindings';

const SCOPE_LABELS = Object.freeze({
  global: 'Everywhere', tree: 'Object tree', editor: 'SQL editor', grid: 'Data grid', form: 'Forms and dialogs', debugger: 'Debugger',
});

/**
 * Keyboard Shortcuts (G-2): the shared key table with each user's own keys on top. A row's key is changed by pressing the
 * new combination; a combination another command already uses in an overlapping scope is refused, naming that command.
 * Changes are kept in this browser (loadUserKeys/saveUserKeys) and reach every open dispatcher at once.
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
      const binding = table.bindings.find((entry) => entry.id === capturing);
      const rejected = keyRejection(text);
      if(rejected) {
        setMessage({intent: 'warning', text: gettext('%s cannot be used: %s', text, gettext(rejected))});
        return;
      }
      const clash = keyConflicts(table, overridesRef.current, capturing, text);
      if(clash.length) {
        setMessage({intent: 'warning', text: gettext('%s is already used by "%s". Choose another key.', text, gettext(clash[0].label))});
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
  }, [capturing, table, persist]);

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
        {gettext('Choose Change, then press the new key. A key must include Ctrl or Alt (the function keys can stand alone). Escape cancels. Your keys are kept in this browser and apply at once.')}
      </div>
      {loadError && <Banner intent="warning">{loadError}</Banner>}
      {message && <Banner intent={message.intent}>{message.text}</Banner>}
      <div style={{display: 'flex', gap: 8, alignItems: 'flex-end'}}>
        <div style={{flex: 1}}>
          <SearchField label={gettext('Find a command or key')} value={filter} onChange={(event) => setFilter(event.target.value)} />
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
              const changed = Boolean(overrides[binding.id]);
              const waiting = capturing === binding.id;
              return (
                <tr key={binding.id} data-binding={binding.id}>
                  <td>{gettext(binding.label)}</td>
                  <td>{gettext(SCOPE_LABELS[binding.scope] ?? binding.scope)}</td>
                  <td style={{fontFamily: 'var(--sr-font-mono, monospace)'}} data-test="binding-key">
                    {waiting ? gettext('Press the new key…') : keys.join(' / ')}
                    {changed && !waiting && <span style={{opacity: 0.7}}> {gettext('(yours; default %s)', binding.key)}</span>}
                  </td>
                  <td style={{whiteSpace: 'nowrap'}}>
                    <Button onClick={() => {
                      setMessage(null);
                      setCapturing(waiting ? null : binding.id);
                    }}>{waiting ? gettext('Cancel') : gettext('Change')}</Button>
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
    </div>
  );
}

KeyboardShortcutsEditor.propTypes = {
  fetchImpl: PropTypes.func,
};
