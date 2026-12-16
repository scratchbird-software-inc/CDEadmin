/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* Manage macros: the SQL Editor's right-drawer view (data_navigator_surfaces.rst MAC-04). */

import PropTypes from 'prop-types';
import {useMemo, useState} from 'react';
import gettext from 'sources/gettext';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {TextArea, TextField} from '../primitives/Field';
import {Checkbox, Select} from '../primitives/Choice';
import {Banner} from '../feedback/Indicators';
import {freeChords, macroEntries} from './sqlMacros';

const NO_CHORD = '';

function Editor({draft, macros, onChange, onSave, onCancel, error, busy}) {
  const chords = freeChords(macros, draft.id);
  const options = [{value: NO_CHORD, label: gettext('No key yet')}, ...(draft.chord && !chords.includes(draft.chord) ?
    [{value: draft.chord, label: draft.chord}] : []), ...chords.map((chord) => ({value: chord, label: chord}))];
  return <Box sx={{display: 'grid', gap: 1}}>
    <TextField label={gettext('Name')} value={draft.title} onChange={(e) => onChange({title: e.target.value})} />
    <Select label={gettext('Key')} value={draft.chord} options={options} onChange={(value) => onChange({chord: value})} />
    <TextArea rows={5} label={gettext('SQL')} value={draft.sql} onChange={(e) => onChange({sql: e.target.value})}
      helperText={gettext('$SELECTION$ is replaced by the text selected in the editor.')} />
    <Checkbox label={gettext('Run when the key is pressed (otherwise insert the SQL)')} checked={draft.run}
      onChange={(value) => onChange({run: Boolean(value)})} />
    {error && <Banner status="error">{error}</Banner>}
    <div style={{display: 'flex', gap: 6}}>
      <Button intent="primary" onClick={onSave} disabled={busy || !draft.title.trim() || !draft.sql.trim()}>{gettext('Save')}</Button>
      <Button onClick={onCancel}>{gettext('Cancel')}</Button>
    </div>
  </Box>;
}
Editor.propTypes = {draft: PropTypes.object, macros: PropTypes.array, onChange: PropTypes.func, onSave: PropTypes.func,
  onCancel: PropTypes.func, error: PropTypes.string, busy: PropTypes.bool};

/**
 * ``snippets`` is the Snippets store's list; ``current`` is what the editor holds now ({sql, selection}). ``onSave(snippet)`` and
 * ``onDelete(id)`` return a promise and reject with the host's message; ``onRun(macro)`` runs or inserts it.
 */
export default function SqlMacrosPanel({snippets, current, engineId, onSave, onDelete, onRun, disabled}) {
  const macros = useMemo(() => macroEntries(snippets), [snippets]);
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const start = (macro) => {
    setError('');
    if (macro) {
      setDraft({id: macro.id, title: macro.title, chord: macro.chord, sql: macro.sql, run: macro.run, raw: macro.raw});
      return;
    }
    const text = (current?.selection || '').trim() ? current.selection : (current?.sql || '');
    setDraft({id: '', title: '', chord: freeChords(macros)[0] || NO_CHORD, sql: text, run: true, raw: null});
  };
  const save = async () => {
    setBusy(true); setError('');
    try {
      await onSave({...(draft.raw || {}), ...(draft.id ? {snippet_id: draft.id} : {}), title: draft.title.trim(),
        sql_text: draft.sql, engine_id: draft.raw?.engine_id || engineId || 'ansi',
        macro: {chord: draft.chord, run: draft.run}});
      setDraft(null);
    } catch (e) {
      setError(e?.response?.data?.errormsg || e?.message || gettext('The macro could not be saved.'));
    }
    setBusy(false);
  };
  const remove = async (macro) => {
    setError('');
    try { await onDelete(macro.id); } catch (e) { setError(e?.response?.data?.errormsg || e?.message || gettext('The macro could not be deleted.')); }
  };

  return <Box data-cdeadmin-qa-key="sql-surface-macros" sx={{p: 1.5, display: 'grid', gap: 1.25}}>
    <strong>{gettext('Macros')}</strong>
    {draft ? <Editor draft={draft} macros={macros} error={error} busy={busy} onSave={save} onCancel={() => setDraft(null)}
      onChange={(patch) => setDraft((cur) => ({...cur, ...patch}))} /> : <>
      <div style={{display: 'flex', gap: 6}}>
        <Button intent="primary" onClick={() => start(null)} disabled={disabled}>{gettext('New from editor')}</Button>
      </div>
      {error && <Banner status="error">{error}</Banner>}
      {macros.length === 0 && <div style={{fontSize: '0.78rem', opacity: 0.75}}>
        {gettext('A macro runs a saved query from a key. Select SQL in the editor and choose New from editor.')}</div>}
      {macros.map((macro) => <div key={macro.id} style={{padding: 8, borderRadius: 6, border: '1px solid var(--sr-border-subtle)',
        display: 'grid', gap: 4}}>
        <div style={{display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: '0.78rem'}}>
          <strong>{macro.title}</strong>
          <code>{macro.chord || gettext('No key yet')}</code>
        </div>
        <pre style={{margin: 0, fontSize: '0.72rem', whiteSpace: 'pre-wrap', maxHeight: 70, overflow: 'auto'}}>{macro.sql}</pre>
        <div style={{display: 'flex', gap: 6}}>
          <Button size="small" onClick={() => onRun(macro)} disabled={disabled}>{macro.run ? gettext('Run') : gettext('Insert')}</Button>
          {!macro.builtin && <Button size="small" onClick={() => start(macro)}>{gettext('Edit')}</Button>}
          {!macro.builtin && <Button size="small" onClick={() => remove(macro)}>{gettext('Delete')}</Button>}
        </div>
      </div>)}
    </>}
  </Box>;
}

SqlMacrosPanel.propTypes = {snippets: PropTypes.array, current: PropTypes.object, engineId: PropTypes.string,
  onSave: PropTypes.func.isRequired, onDelete: PropTypes.func.isRequired, onRun: PropTypes.func.isRequired, disabled: PropTypes.bool};
