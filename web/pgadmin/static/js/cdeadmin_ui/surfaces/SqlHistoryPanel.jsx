/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* SQL history of this database: persisted by the host, grouped by day, filterable, removable (data_navigator_surfaces.rst HIS-01..HIS-03). */

import PropTypes from 'prop-types';
import {useMemo, useState} from 'react';
import gettext from 'sources/gettext';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {TextField} from '../primitives/Field';
import {Checkbox, Select} from '../primitives/Choice';
import {Banner} from '../feedback/Indicators';
import {filterHistory, formatElapsed, groupByDay} from './sqlHistory';

function PolicyEditor({policy, onSave, disabled}) {
  const [draft, setDraft] = useState(policy);
  const set = (patch) => setDraft((cur) => ({...cur, ...patch}));
  const number = (key) => (e) => set({[key]: Number(e?.target ? e.target.value : e) || 0});
  return <Box sx={{display: 'grid', gap: 0.75}} data-cdeadmin-qa-key="sql-surface-history-policy">
    <Checkbox label={gettext('Keep the SQL I run in history')} checked={Boolean(draft.capture_source)}
      onChange={(value) => set({capture_source: Boolean(value)})} />
    <TextField label={gettext('Keep for (days)')} type="number" value={String(draft.retention_days)} onChange={number('retention_days')} />
    <TextField label={gettext('Most entries kept')} type="number" value={String(draft.max_records)} onChange={number('max_records')} />
    <Button size="small" disabled={disabled} onClick={() => onSave(draft)}>{gettext('Save history settings')}</Button>
  </Box>;
}
PolicyEditor.propTypes = {policy: PropTypes.object.isRequired, onSave: PropTypes.func.isRequired, disabled: PropTypes.bool};

export default function SqlHistoryPanel({entries, policy, onConfigure, onReplace, onInsert, onRemove, onClear, disabled}) {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [confirmClear, setConfirmClear] = useState(false);
  const shown = useMemo(() => filterHistory(entries, search, status), [entries, search, status]);
  const groups = useMemo(() => groupByDay(shown), [shown]);
  return <Box data-cdeadmin-qa-key="sql-surface-history-list" sx={{display: 'grid', gap: 1}}>
    <strong>{gettext('SQL History')}</strong>
    {policy && !policy.capture_source && <Banner status="info">
      {gettext('SQL history is off. Turn on "Keep the SQL I run in history" below to keep what you run on this database.')}</Banner>}
    {policy && <PolicyEditor key={JSON.stringify(policy)} policy={policy} onSave={onConfigure} disabled={disabled} />}
    <TextField label={gettext('Search history')} value={search} onChange={(e) => setSearch(e.target.value)} />
    <Select label={gettext('Outcome')} value={status} onChange={setStatus} options={[
      {value: '', label: gettext('Any')}, {value: 'ok', label: gettext('Succeeded')},
      {value: 'error', label: gettext('Failed')}, {value: 'cancelled', label: gettext('Cancelled')}]} />
    {(entries || []).length === 0 && <div style={{fontSize: '0.78rem', opacity: 0.75}}>
      {gettext('Statements run against this database are listed here when history is on.')}</div>}
    {(entries || []).length > 0 && shown.length === 0 && <div style={{fontSize: '0.78rem', opacity: 0.75}}>
      {gettext('No history matches.')}</div>}
    {groups.map((group) => <div key={group.day || 'unknown'} style={{display: 'grid', gap: 6}}>
      <div style={{fontSize: '0.72rem', fontWeight: 600, opacity: 0.8}}>{group.day || gettext('Unknown date')}</div>
      {group.entries.map((item) => <div key={item.id} data-history-status={item.status || 'ok'} style={{
        padding: 8, borderRadius: 6, border: '1px solid var(--sr-border-subtle)', display: 'grid', gap: 4}}>
        <div style={{display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: '0.72rem', opacity: 0.85}}>
          <span>{String(item.mode || '').toUpperCase()} · {item.status === 'error' ? gettext('Failed') :
            item.status === 'cancelled' ? gettext('Cancelled') : gettext('Succeeded')}</span>
          <span>{String(item.timestamp || '').slice(11, 19)} · {formatElapsed(item.elapsed_ms)}
            {item.rows ? ` · ${item.rows} ${gettext('rows')}` : ''}
            {Number.isInteger(item.rows_affected) ? ` · ${item.rows_affected} ${gettext('rows affected')}` : ''}</span>
        </div>
        {typeof item.sql === 'string' ?
          <pre style={{margin: 0, fontSize: '0.75rem', whiteSpace: 'pre-wrap', maxHeight: 90, overflow: 'auto'}}>{item.sql}</pre> :
          <div style={{fontSize: '0.75rem', fontStyle: 'italic'}}>{gettext('SQL not kept')}{item.omitted ? ` (${item.omitted})` : ''}</div>}
        <div style={{display: 'flex', gap: 6}}>
          {typeof item.sql === 'string' && <Button size="small" onClick={() => onReplace(item.sql)}>{gettext('Replace Editor')}</Button>}
          {typeof item.sql === 'string' && <Button size="small" onClick={() => onInsert(item.sql)}>{gettext('Insert')}</Button>}
          <Button size="small" disabled={disabled} onClick={() => onRemove(item.id)}>{gettext('Remove')}</Button>
        </div>
      </div>)}
    </div>)}
    {(entries || []).length > 0 && <div style={{display: 'grid', gap: 4}}>
      <Checkbox label={gettext('Confirm removing all history of this database')} checked={confirmClear}
        onChange={(value) => setConfirmClear(Boolean(value))} />
      <Button size="small" intent="destructive" disabled={disabled || !confirmClear}
        onClick={() => { setConfirmClear(false); onClear(); }}>{gettext('Remove all history')}</Button>
    </div>}
  </Box>;
}

SqlHistoryPanel.propTypes = {entries: PropTypes.array, policy: PropTypes.object, onConfigure: PropTypes.func, onReplace: PropTypes.func.isRequired, onInsert: PropTypes.func.isRequired,
  onRemove: PropTypes.func.isRequired, onClear: PropTypes.func.isRequired, disabled: PropTypes.bool};
