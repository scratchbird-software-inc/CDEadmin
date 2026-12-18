/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* The one SQL history (data_navigator_surfaces.rst HIS-01..HIS-05) for a host that talks to the scoped store through `post`
   (the provider-workspace SQL console). It is the editor's SqlHistoryPanel over the same `query_history_*` actions. */

import {useCallback, useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {Banner} from '../feedback/Indicators';
import SqlHistoryPanel from './SqlHistoryPanel';

export function historyEntry(entry) {
  return {
    id: entry.entry_id,
    timestamp: new Date(Number(entry.created_at || 0) * 1000).toISOString(),
    mode: entry.kind || 'statement',
    sql: entry.source,
    omitted: entry.source_omitted_reason,
    status: entry.status || (entry.request_state === 'request-error' ? 'error' : ''),
    elapsed_ms: entry.elapsed_ms,
    rows: entry.rows,
    rows_affected: entry.rows_affected,
    statements: entry.statements,
  };
}

export default function SqlStoredHistory({post, databaseTargetId, dialect, onLoad, onInsert, disabled = false, notice = ''}) {
  const [open, setOpen] = useState(false);
  const [entries, setEntries] = useState([]);
  const [policy, setPolicy] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const token = useRef(0);
  const scope = {database_target_id: databaseTargetId, ...(dialect !== undefined ? {client_sql_dialect: dialect} : {})};
  const scopeKey = JSON.stringify(scope);

  const call = useCallback(async (action, extra = {}) => {
    const id = ++token.current;
    setBusy(true); setError('');
    try {
      if (action) await post({action, request: {...JSON.parse(scopeKey), ...extra}});
      const response = await post({action: 'query_history_read', request: {...JSON.parse(scopeKey), search: ''}});
      if (token.current !== id) return;
      setEntries((response.entries || []).map(historyEntry));
      setPolicy(response.policy || null);
    } catch (err) {
      if (token.current === id) setError(err.response?.data?.errormsg || err.message);
    } finally {
      if (token.current === id) setBusy(false);
    }
  }, [post, scopeKey]);

  useEffect(() => {
    token.current++;
    setEntries([]); setPolicy(null); setError(''); setBusy(false); setOpen(false);
    return () => { token.current++; };
  }, [post, scopeKey]);

  return <Box style={{marginTop: 8}}>
    {notice && <Banner status="warning">{notice}</Banner>}
    <Button disabled={disabled || busy} onClick={() => { setOpen(!open); if (!open) call(); }}>{gettext('SQL history')}</Button>
    {open && <Box style={{border: '1px solid var(--sr-border-subtle)', padding: 8}}>
      {error && <Banner status="error">{error}</Banner>}
      <Button size="small" disabled={disabled || busy} onClick={() => call()}>{gettext('Refresh history')}</Button>
      <SqlHistoryPanel entries={entries} policy={policy} disabled={disabled || busy}
        onConfigure={(next) => call('query_history_configure', {policy: next})}
        onReplace={onLoad} onInsert={onInsert || onLoad}
        onRemove={(id) => call('query_history_remove', {entry_id: id})}
        onClear={() => call('query_history_clear', {confirmed: true})} />
    </Box>}
  </Box>;
}
SqlStoredHistory.propTypes = {post: PropTypes.func.isRequired, databaseTargetId: PropTypes.string, dialect: PropTypes.number,
  onLoad: PropTypes.func.isRequired, onInsert: PropTypes.func, disabled: PropTypes.bool, notice: PropTypes.string};
