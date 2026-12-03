/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The datasource dialog (docs/ANALYTICS_JOB_MODEL.md sections 5 to 7; mockups 18 to 21). A datasource is a table, view or
 * selectable procedure on one of the job's connections, with its columns, filter, sort, running identity, mode (live,
 * cached or local) and cache options. The object list comes from the connection's own catalog and the preview runs on the
 * user's open connection, so nothing is typed from memory and no credential is handled here.
 */

import {useCallback, useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {MultiSelect} from '../../primitives/AdvancedControls';
import SqlBuilderDialog from '../../editors/SqlBuilderDialog';
import {Banner} from '../../feedback/Indicators';
import {
  FILTER_OPS, MODES, OBJECT_KINDS, QUERY_RUNS, TRIGGER_KINDS, columnsFromCatalog, datasourceFromState, emptyDatasourceState,
  stateFromDatasource, triggerLabel,
} from './jobModel';

const TABS = [
  {id: 'source', label: gettext('Source')},
  {id: 'columns', label: gettext('Columns')},
  {id: 'filter', label: gettext('Filter & sort')},
  {id: 'account', label: gettext('Account')},
  {id: 'cache', label: gettext('Mode & cache')},
  {id: 'refresh', label: gettext('Refresh')},
  {id: 'security', label: gettext('Security')},
];
const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const num = (set, key) => (e) => set(key, e.target.value.replace(/[^0-9]/g, ''));

function ResultTable({result}) {
  if (!result) return null;
  return (
    <Box sx={{overflow: 'auto', maxHeight: 180, border: '1px solid var(--sr-border-subtle)'}}>
      <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
        <thead><tr>{result.columns.map((c) => <th key={c} style={cell}>{c}</th>)}</tr></thead>
        <tbody>
          {result.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} style={cell}>{v === null ? '' : String(v)}</td>)}</tr>)}
        </tbody>
      </Box>
    </Box>
  );
}
ResultTable.propTypes = {result: PropTypes.object};

export function DatasourceDialog({open, job, datasource, client, onSave, onClose, busy = false, error = ''}) {
  const [s, setS] = useState(() => emptyDatasourceState());
  const [tab, setTab] = useState('source');
  const [objects, setObjects] = useState([]);
  const [search, setSearch] = useState('');
  const [note, setNote] = useState('');
  const [result, setResult] = useState(null);
  const [working, setWorking] = useState(false);

  const connections = job?.connections || [];
  const connection = connections.find((c) => c.connection_ref === s.connectionRef);
  const serverId = connection?.server_id;
  const local = s.mode === 'local';
  const isQuery = s.objectKind === 'query' && !local;
  const queryLocal = isQuery && s.queryRun === 'local';
  const [builderOpen, setBuilderOpen] = useState(false);
  const set = useCallback((key, value) => setS((cur) => ({...cur, [key]: value})), []);
  const setCache = (key, value) => setS((cur) => ({...cur, cache: {...cur.cache, [key]: value}}));

  useEffect(() => {
    if (!open) return;
    setTab('source');
    setNote('');
    setResult(null);
    setSearch('');
    setObjects([]);
    setS(datasource ? stateFromDatasource(datasource) : emptyDatasourceState(connections[0]?.connection_ref || ''));
  }, [open, datasource]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!open || local || isQuery || !serverId) { setObjects([]); return undefined; }
    let live = true;
    setNote('');
    client.catalog(serverId).then((data) => { if (live) setObjects(data.objects || []); })
      .catch((e) => { if (live) { setObjects([]); setNote(e.message); } });
    return () => { live = false; };
  }, [open, local, isQuery, serverId, client]);

  const shown = useMemo(() => objects.filter((o) => o.kind === s.objectKind &&
    o.qualified.toLowerCase().includes(search.toLowerCase())), [objects, s.objectKind, search]);

  const pick = async (qualified) => {
    setWorking(true);
    setNote('');
    try {
      const data = await client.columns(serverId, qualified);
      setS((cur) => ({...cur, objectName: qualified,
        name: cur.name || qualified.split('.').pop().toLowerCase().replace(/[^a-z0-9_]/g, '_'),
        columns: columnsFromCatalog(data.columns, cur.objectName === qualified ? cur.columns : [])}));
    } catch (e) {
      setNote(e.message);
    } finally {
      setWorking(false);
    }
  };

  const preview = async () => {
    setWorking(true);
    setNote('');
    try {
      const ds = datasourceFromState({...s, name: s.name || 'preview', mode: 'live'});
      setResult(await client.preview(serverId, ds, 5));
    } catch (e) {
      setResult(null);
      setNote(e.message);
    } finally {
      setWorking(false);
    }
  };

  const builderPost = useCallback((payload) => (queryLocal ? client.localBuilder(job?.job_id, payload.request) :
    client.remoteBuilder(serverId, payload.request)), [queryLocal, client, job, serverId]);
  const applyQuery = async ({model, source}) => {
    setS((cur) => ({...cur, queryModel: model, querySource: '', writtenSql: source}));
    if (queryLocal || !serverId) return;
    try {                                  // the result's own column names, so the Columns tab and the cache know them
      const written = datasourceFromState({...s, name: s.name || 'preview', mode: 'live', queryModel: model, columns: []});
      const data = await client.preview(serverId, written, 1);
      setS((cur) => ({...cur, columns: data.columns.map((name) => ({name, type: '', use: true, redacted: false, primaryKey: false}))}));
    } catch (e) {
      setNote(e.message);
    }
  };
  const cachedInputs = (job?.datasources || []).filter((d) => ['cached', 'local'].includes(d.mode) && d.name !== s.name);
  const columnNames = s.columns.map((c) => c.name);
  const colOptions = columnNames.map((n) => ({value: n, label: n}));
  const submit = () => onSave(datasourceFromState(s));

  const listEdit = (key, blank) => ({
    add: () => set(key, [...s[key], blank]),
    update: (i, patch) => set(key, s[key].map((x, j) => (j === i ? {...x, ...patch} : x))),
    remove: (i) => set(key, s[key].filter((_, j) => j !== i)),
  });
  const filters = listEdit('filter', {column: '', op: 'eq', value: ''});
  const sorts = listEdit('sort', {column: '', direction: 'asc'});

  const setTrigger = (i, patch) => setCache('triggers', s.cache.triggers.map((t, j) => (j === i ? {...t, ...patch} : t)));

  const sections = {
    source: (
      <Stack gap="standard">
        <TextField label={gettext('Name in this job')} value={s.name} onChange={(e) => set('name', e.target.value)}
          helperText={gettext('Displays and joins refer to this name.')} />
        <Select label={gettext('Mode')} value={s.mode} options={MODES} onChange={(v) => set('mode', v)} />
        {isQuery && (
          <>
            <Select label={gettext('Object type')} value={s.objectKind} options={OBJECT_KINDS} onChange={(v) => set('objectKind', v)} />
            <Select label={gettext('Where the query runs')} value={s.queryRun} options={QUERY_RUNS}
              onChange={(v) => set('queryRun', v)} />
            {!queryLocal && (
              <Select label={gettext('Connection')} value={s.connectionRef} onChange={(v) => set('connectionRef', v)}
                options={connections.map((c) => ({value: c.connection_ref, label: `${c.label} (${c.engine})`}))}
                helperText={connections.length ? '' : gettext('Choose the job\'s connections first.')} />
            )}
            {queryLocal && (
              <MultiSelect label={gettext('Cached datasources the query reads')} size="small"
                options={cachedInputs.map((d) => ({value: d.name, label: d.name}))}
                value={cachedInputs.filter((d) => s.queryInputs.includes(d.name)).map((d) => ({value: d.name, label: d.name}))}
                isOptionEqualToValue={(a, b) => a.value === b.value}
                onChange={(next) => set('queryInputs', next.map((item) => item.value))}
                helperText={gettext('A local query reads cached or local datasources by name, in the local BI database (FirebirdSQL).')} />
            )}
            <Box sx={{display: 'flex', gap: 1, alignItems: 'center'}}>
              <Button disabled={queryLocal ? false : !serverId} onClick={() => setBuilderOpen(true)}>
                {s.queryModel ? gettext('Edit the query...') : gettext('Build the query...')}
              </Button>
              {!queryLocal && <Button disabled={!s.queryModel || !serverId || working} loading={working} onClick={preview}>{gettext('Preview')}</Button>}
              <span style={hint}>{gettext('The query is written for the engine that runs it; filter, sort and limit apply to its result.')}</span>
            </Box>
            {s.writtenSql && <Box component="pre" aria-label={gettext('Query as written')}
              sx={{m: 0, p: 1, fontSize: '0.75rem', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', border: '1px solid var(--sr-border-subtle)'}}>{s.writtenSql}</Box>}
            <ResultTable result={result} />
            <SqlBuilderDialog open={builderOpen} post={builderPost} initialModel={s.queryModel || undefined} title={gettext('Build the query')}
              onApply={applyQuery} onClose={() => setBuilderOpen(false)} />
          </>
        )}
        {!local && !isQuery && (
          <>
            <Select label={gettext('Connection')} value={s.connectionRef} onChange={(v) => { set('connectionRef', v); set('objectName', ''); set('columns', []); }}
              options={connections.map((c) => ({value: c.connection_ref, label: `${c.label} (${c.engine})`}))}
              helperText={connections.length ? '' : gettext('Choose the job\'s connections first.')} />
            <Select label={gettext('Object type')} value={s.objectKind} options={OBJECT_KINDS} onChange={(v) => set('objectKind', v)} />
            <TextField label={gettext('Find an object')} value={search} onChange={(e) => setSearch(e.target.value)} />
            <Box role="listbox" aria-label={gettext('Objects')} sx={{maxHeight: 150, overflow: 'auto', border: '1px solid var(--sr-border-subtle)'}}>
              {shown.length === 0 && <Box sx={{p: 1, ...hint}}>{objects.length ? gettext('Nothing matches.') : gettext('The connection offers no objects of this kind, or its catalog could not be read.')}</Box>}
              {shown.map((o) => (
                <Box key={o.qualified} role="option" aria-selected={s.objectName === o.qualified} onClick={() => pick(o.qualified)}
                  sx={{px: 1, py: '3px', cursor: 'pointer', fontSize: '0.8125rem',
                    background: s.objectName === o.qualified ? 'var(--sr-selection, #dbeafe)' : 'transparent'}}>
                  {o.qualified}
                </Box>
              ))}
            </Box>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'center'}}>
              <Button disabled={!s.objectName || working} loading={working} onClick={preview}>{gettext('Preview')}</Button>
              <span style={hint}>{gettext('Runs on the remote engine with your account; the first 5 rows, read only.')}</span>
            </Box>
            <ResultTable result={result} />
          </>
        )}
        {local && <Box sx={hint}>{gettext('A local datasource exists only in the local BI database. Define its columns on the Columns tab; edit its rows from the job.')}</Box>}
      </Stack>
    ),
    columns: (
      <Stack gap="standard">
        <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
          <thead>
            <tr>
              <th style={cell}>{local ? '' : gettext('Use')}</th><th style={cell}>{gettext('Column')}</th><th style={cell}>{gettext('Type')}</th>
              <th style={cell}>{gettext('Key')}</th><th style={cell}>{gettext('Redact')}</th>{local && <th style={cell} />}
            </tr>
          </thead>
          <tbody>
            {s.columns.map((c, i) => {
              const patch = (p) => set('columns', s.columns.map((x, j) => (j === i ? {...x, ...p} : x)));
              return (
                <tr key={`${c.name}-${i}`}>
                  <td style={cell}>{!local && <Checkbox label="" aria-label={c.name} checked={c.use} onChange={(on) => patch({use: on})} />}</td>
                  <td style={cell}>{local ? <TextField aria-label={gettext('Column')} value={c.name} onChange={(e) => patch({name: e.target.value})} /> : c.name}</td>
                  <td style={cell}>{local ? <TextField aria-label={gettext('Type')} value={c.type} onChange={(e) => patch({type: e.target.value})} /> : c.type}</td>
                  <td style={cell}><Checkbox label="" aria-label={gettext('Key')} checked={c.primaryKey} disabled={!local} onChange={(on) => patch({primaryKey: on})} /></td>
                  <td style={cell}><Checkbox label="" aria-label={gettext('Redact')} checked={c.redacted} onChange={(on) => patch({redacted: on})} /></td>
                  {local && <td style={cell}><Button onClick={() => set('columns', s.columns.filter((_, j) => j !== i))}>{gettext('Remove')}</Button></td>}
                </tr>
              );
            })}
          </tbody>
        </Box>
        {local && <Button onClick={() => set('columns', [...s.columns, {name: '', type: 'varchar(100)', use: true, redacted: false, primaryKey: false}])}>{gettext('Add column')}</Button>}
        {!local && !s.columns.length && <Box sx={hint}>{isQuery ? gettext('Build the query on the Source tab: its columns are read from its result.') : gettext('Choose an object on the Source tab to list its columns.')}</Box>}
        <Box sx={hint}>{gettext('A redacted column is never read from the remote engine, so it never reaches the cache.')}</Box>
        {s.mode !== 'live' && <Checkbox label={gettext('Allow edits to this datasource (kept in the local BI database; never written to the remote one)')}
          checked={s.writable} onChange={(on) => set('writable', on)} />}
      </Stack>
    ),
    filter: (
      <Stack gap="standard">
        <Box sx={{fontWeight: 600}}>{gettext('Filter (all must match)')}</Box>
        {s.filter.map((f, i) => (
          <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
            <Select label={gettext('Column')} value={f.column} options={colOptions} onChange={(v) => filters.update(i, {column: v})} />
            <Select label={gettext('Operator')} value={f.op} options={FILTER_OPS} onChange={(v) => filters.update(i, {op: v})} />
            <TextField label={gettext('Value')} value={String(f.value)} disabled={f.op === 'is_null' || f.op === 'not_null'}
              onChange={(e) => filters.update(i, {value: e.target.value})} />
            <Button onClick={() => filters.remove(i)}>{gettext('Remove')}</Button>
          </Box>
        ))}
        <Button onClick={filters.add}>{gettext('Add condition')}</Button>
        <Box sx={hint}>{gettext('Values are sent to the engine as bound parameters. For IN, separate values with commas.')}</Box>
        <Box sx={{fontWeight: 600}}>{gettext('Sort')}</Box>
        {s.sort.map((x, i) => (
          <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
            <Select label={gettext('Column')} value={x.column} options={colOptions} onChange={(v) => sorts.update(i, {column: v})} />
            <Select label={gettext('Direction')} value={x.direction} options={[{value: 'asc', label: gettext('Ascending')}, {value: 'desc', label: gettext('Descending')}]}
              onChange={(v) => sorts.update(i, {direction: v})} />
            <Button onClick={() => sorts.remove(i)}>{gettext('Remove')}</Button>
          </Box>
        ))}
        <Button onClick={sorts.add}>{gettext('Add sort')}</Button>
        <TextField label={gettext('Row limit')} value={s.limit} onChange={num(set, 'limit')} helperText={gettext('Leave empty for no limit.')} />
      </Stack>
    ),
    account: (
      <Stack gap="standard">
        <Box sx={{fontWeight: 600}}>{gettext('Run as')}</Box>
        <Select label="" value={s.identity} onChange={(v) => set('identity', v)} options={[
          {value: 'current_user', label: gettext('Current user: the account of whoever opens the job')},
          {value: 'as_user', label: gettext('As user: a registered service account')}]} />
        {s.identity === 'as_user' && (
          <>
            <TextField label={gettext('Service account')} value={s.accountRef} onChange={(e) => set('accountRef', e.target.value)} />
            <Box sx={hint}>{gettext('Available only on an APPROVED job attached to an approved project. The service account holds its own credentials; none is entered here.')}</Box>
          </>
        )}
        <TextField label={gettext('Account (from the connection)')} value={connection?.account_name || ''} disabled />
        <Box sx={hint}>{gettext('Credentials stay in the vault. A job never stores a password, host or token.')}</Box>
      </Stack>
    ),
    cache: (
      <Stack gap="standard">
        {s.mode !== 'cached' && <Banner status="info">{s.mode === 'live' ? gettext('A live datasource is queried on the remote engine each time it is used; nothing is stored.') : gettext('A local datasource is never refreshed.')}</Banner>}
        {s.mode === 'cached' && (
          <>
            <Select label={gettext('Sharing')} value={s.cache.share} onChange={(v) => setCache('share', v)} options={[
              {value: 'private', label: gettext('Private to this job')}, {value: 'shareable', label: gettext('Shareable with other jobs')}]}
            helperText={gettext('A shared cache is identified by connection, object, columns and filter.')} />
            <Box sx={{display: 'flex', gap: 1}}>
              <TextField label={gettext('Keep rows for (days)')} value={s.cache.retentionDays} onChange={(e) => setCache('retentionDays', e.target.value.replace(/[^0-9]/g, ''))} />
              <TextField label={gettext('Maximum rows')} value={s.cache.maxRows} onChange={(e) => setCache('maxRows', e.target.value.replace(/[^0-9]/g, ''))} />
              <Select label={gettext('At the limit')} value={s.cache.onLimit} onChange={(v) => setCache('onLimit', v)}
                options={[{value: 'stop', label: gettext('Stop and mark partial')}, {value: 'drop_oldest', label: gettext('Drop the oldest rows')}]} />
            </Box>
            <Box sx={{display: 'flex', gap: 1}}>
              <TextField label={gettext('Snapshots to keep')} value={s.cache.snapshots} onChange={(e) => setCache('snapshots', e.target.value.replace(/[^0-9]/g, ''))} />
              <TextField label={gettext('Stale after (seconds)')} value={s.cache.stale} onChange={(e) => setCache('stale', e.target.value.replace(/[^0-9]/g, ''))} />
              <TextField label={gettext('First pull limit (rows)')} value={s.cache.firstPull} onChange={(e) => setCache('firstPull', e.target.value.replace(/[^0-9]/g, ''))} />
            </Box>
            <Select label={gettext('When the remote table changes shape')} value={s.cache.drift} onChange={(v) => setCache('drift', v)}
              options={[{value: 'stop', label: gettext('Stop and ask')}, {value: 'adapt', label: gettext('Adapt the local table')}]} />
            <Checkbox label={gettext('Encrypt cached data at rest')} checked={s.cache.encrypt} onChange={(on) => setCache('encrypt', on)} />
          </>
        )}
      </Stack>
    ),
    refresh: (
      <Stack gap="standard">
        {s.mode !== 'cached' && <Banner status="info">{gettext('Only a cached datasource is refreshed.')}</Banner>}
        {s.mode === 'cached' && (
          <>
            <Box sx={hint}>{gettext('A cached datasource refreshes when any of these happens. In the alpha, refresh runs while ScratchRobin is open.')}</Box>
            {s.cache.triggers.map((t, i) => (
              <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
                <Select label={gettext('Trigger')} value={t.kind} options={TRIGGER_KINDS} onChange={(v) => setTrigger(i, {kind: v})} />
                {t.kind === 'interval' && <TextField label={gettext('Seconds')} value={String(t.seconds || '')} onChange={(e) => setTrigger(i, {seconds: e.target.value.replace(/[^0-9]/g, '')})} />}
                {t.kind === 'schedule' && <>
                  <TextField label={gettext('Cron (minute hour day month weekday)')} value={t.cron || ''} onChange={(e) => setTrigger(i, {cron: e.target.value})} />
                  <TextField label={gettext('Time zone')} value={t.time_zone || 'UTC'} onChange={(e) => setTrigger(i, {time_zone: e.target.value})} />
                </>}
                {t.kind === 'event' && <TextField label={gettext('Server event name')} value={t.event || ''} onChange={(e) => setTrigger(i, {event: e.target.value})} />}
                {t.kind === 'kafka' && <TextField label={gettext('Topic')} value={t.topic || ''} onChange={(e) => setTrigger(i, {topic: e.target.value})} />}
                <Box sx={{...hint, minWidth: 120}}>{triggerLabel(t)}</Box>
                <Button onClick={() => setCache('triggers', s.cache.triggers.filter((_, j) => j !== i))}>{gettext('Remove')}</Button>
              </Box>
            ))}
            <Button onClick={() => setCache('triggers', [...s.cache.triggers, {kind: 'interval', seconds: '900'}])}>{gettext('Add trigger')}</Button>
            <Select label={gettext('Refresh method')} value={s.cache.method} onChange={(v) => setCache('method', v)}
              options={[{value: 'replace', label: gettext('Replace all rows')}, {value: 'keyed', label: gettext('Add and update by key')}]} />
            {s.cache.method === 'keyed' && (
              <Box sx={{display: 'flex', gap: 1}}>
                <TextField label={gettext('Key columns (comma separated)')} value={s.cache.key} onChange={(e) => setCache('key', e.target.value)} />
                <TextField label={gettext('Incremental column')} value={s.cache.incremental} onChange={(e) => setCache('incremental', e.target.value)} />
              </Box>
            )}
            <Box sx={{display: 'flex', gap: 1}}>
              <TextField label={gettext('Retries')} value={s.cache.retries} onChange={(e) => setCache('retries', e.target.value.replace(/[^0-9]/g, ''))} />
              <TextField label={gettext('Back off (seconds)')} value={s.cache.backoff} onChange={(e) => setCache('backoff', e.target.value.replace(/[^0-9]/g, ''))} />
              <TextField label={gettext('Alert after failures')} value={s.cache.alertAfter} onChange={(e) => setCache('alertAfter', e.target.value.replace(/[^0-9]/g, ''))} />
            </Box>
            <Box sx={hint}>{gettext('A failed refresh keeps the last good copy and shows it as stale.')}</Box>
          </>
        )}
      </Stack>
    ),
    security: (
      <Stack gap="standard">
        <TextField label={gettext('Row and column policies (comma separated names)')} value={s.policies} onChange={(e) => set('policies', e.target.value)}
          helperText={gettext('Rules are policy, held outside the job file and referenced by name. On a cached datasource they are applied when a viewer reads the cache.')} />
      </Stack>
    ),
  };

  return (
    <Dialog open={open} title={`${gettext('Datasource')}${s.name ? `: ${s.name}` : ''}`} size="large" busy={busy}
      validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} onClick={submit}>{gettext('Save datasource')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Box role="tablist" sx={{display: 'flex', gap: '2px', borderBottom: '1px solid var(--sr-border-subtle)'}}>
          {TABS.map((t) => (
            <Box key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)}
              sx={{px: 1.5, py: 0.75, cursor: 'pointer', fontSize: '0.8125rem', fontWeight: tab === t.id ? 600 : 400,
                borderBottom: tab === t.id ? '2px solid var(--sr-accent, #0f62fe)' : '2px solid transparent',
                color: tab === t.id ? 'var(--sr-accent, #0f62fe)' : 'inherit'}}>
              {t.label}
            </Box>
          ))}
        </Box>
        {note && <Banner status="warning" onClose={() => setNote('')}>{note}</Banner>}
        <Box sx={{minHeight: 320}}>{sections[tab]}</Box>
      </Stack>
    </Dialog>
  );
}

DatasourceDialog.propTypes = {
  open: PropTypes.bool,
  job: PropTypes.object,
  datasource: PropTypes.object,
  client: PropTypes.object.isRequired,
  onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool,
  error: PropTypes.string,
};
