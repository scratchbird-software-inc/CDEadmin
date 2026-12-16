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
import {filterHistory, formatElapsed, groupByDay} from './sqlHistory';

export default function SqlHistoryPanel({entries, onReplace, onInsert, onRemove, onClear, disabled}) {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [confirmClear, setConfirmClear] = useState(false);
  const shown = useMemo(() => filterHistory(entries, search, status), [entries, search, status]);
  const groups = useMemo(() => groupByDay(shown), [shown]);
  return <Box data-cdeadmin-qa-key="sql-surface-history-list" sx={{display: 'grid', gap: 1}}>
    <strong>{gettext('SQL History')}</strong>
    <TextField label={gettext('Search history')} value={search} onChange={(e) => setSearch(e.target.value)} />
    <Select label={gettext('Outcome')} value={status} onChange={setStatus} options={[
      {value: '', label: gettext('Any')}, {value: 'ok', label: gettext('Succeeded')},
      {value: 'error', label: gettext('Failed')}, {value: 'cancelled', label: gettext('Cancelled')}]} />
    {(entries || []).length === 0 && <div style={{fontSize: '0.78rem', opacity: 0.75}}>
      {gettext('Statements run against this database are kept here.')}</div>}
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
            {item.rows ? ` · ${item.rows} ${gettext('rows')}` : ''}</span>
        </div>
        <pre style={{margin: 0, fontSize: '0.75rem', whiteSpace: 'pre-wrap', maxHeight: 90, overflow: 'auto'}}>{item.sql}</pre>
        <div style={{display: 'flex', gap: 6}}>
          <Button size="small" onClick={() => onReplace(item.sql)}>{gettext('Replace Editor')}</Button>
          <Button size="small" onClick={() => onInsert(item.sql)}>{gettext('Insert')}</Button>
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

SqlHistoryPanel.propTypes = {entries: PropTypes.array, onReplace: PropTypes.func.isRequired, onInsert: PropTypes.func.isRequired,
  onRemove: PropTypes.func.isRequired, onClear: PropTypes.func.isRequired, disabled: PropTypes.bool};
