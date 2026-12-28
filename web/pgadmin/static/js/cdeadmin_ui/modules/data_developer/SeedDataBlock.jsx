/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Seed and reference data as files (docs/DATA_DEVELOPER.md DD-GIT-09), a block of Source control: write chosen tables' rows into the repository's seed folder, then plan and apply them to a
// connected database by key. The file is plain JSON lines, one row a line, so it can be edited and reviewed. A plan writes nothing; applying is the host's, in one transaction, and an
// unknown outcome is shown as unknown and never retried.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';

const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');
const list = (text) => String(text || '').split(',').map((t) => t.trim()).filter(Boolean);

export default function SeedDataBlock({client, repository, connections = [], canWrite, canApply, tables}) {
  const usable = useMemo(() => connections, [connections]);
  const [items, setItems] = useState(null);
  const [connection, setConnection] = useState('');
  const [found, setFound] = useState(null);
  const [picked, setPicked] = useState({});
  const [state, setState] = useState('');
  const [mode, setMode] = useState('upsert');
  const [paths, setPaths] = useState([]);
  const [plan, setPlan] = useState(null);
  const [typed, setTyped] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [result, setResult] = useState(null);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const chosen = usable.find((c) => String(c.id) === connection);
  const side = chosen ? {sid: chosen.serverId, database_target_id: chosen.databaseTargetId || null} : null;
  const label = chosen ? (chosen.label || chosen.name || '') : '';
  const act = async (work) => { setBusy(true); setProblem(''); try { await work(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); } };
  const reload = () => client.seedList(repository, state).then((got) => { setItems(got.items); setPaths([]); });
  useEffect(() => { setItems(null); setPlan(null); setResult(null); client.seedList(repository, state).then((got) => setItems(got.items)).catch((e) => setProblem(why(e))); }, [repository, state, client]);
  const request = (extra = {}) => ({side, label, state: state || undefined, mode, paths, ...extra});
  const deletes = plan ? plan.tables.reduce((n, t) => n + t.delete, 0) : 0;
  return (
    <Box data-testid="seed-block" role="group" aria-label={gettext('Seed data')} sx={{display: 'flex', flexDirection: 'column', gap: 1, borderTop: '1px solid', paddingTop: 1}}>
      <h4 style={{margin: '4px 0'}}>{gettext('Seed and reference data')}</h4>
      <p style={{margin: 0}}>{gettext('Keep the rows of small reference tables as files in the repository: one JSON row a line, sorted by key, so a change is one line to review and the file can be edited by hand. Applying compares by key: rows only in the file are added, rows that differ are updated, and rows only in the database are left alone, or deleted if you choose to sync.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Seed data database')} value={connection} options={[{value: '', label: usable.length ? gettext('Choose a connected database') : gettext('No database is connected')}, ...usable.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))]}
          onChange={(v) => { setConnection(v); setFound(null); setPlan(null); setResult(null); }} />
        <Button disabled={!side || busy} onClick={() => act(async () => { setFound(await tables(side)); setPicked({}); })}>{gettext('List the tables')}</Button>
      </Box>
      {found && canWrite ? (
        <div role="group" aria-label={gettext('Tables to keep as seed data')}>
          {found.tables.map((t) => (
            <Box key={t.table} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
              <Checkbox label={t.table} checked={t.table in picked} onChange={(c) => { const next = {...picked}; if (c) next[t.table] = ''; else delete next[t.table]; setPicked(next); }} />
              {t.table in picked ? <TextField label={`${gettext('Key columns of')} ${t.table}`} value={picked[t.table]} onChange={(e) => setPicked({...picked, [t.table]: e.target.value})} /> : null}
            </Box>))}
          <Button disabled={busy || Object.keys(picked).length === 0} onClick={() => act(async () => {
            const tablesToWrite = Object.keys(picked).map((k) => ({table: k, key: list(picked[k])}));
            setResult(await client.seedExport(repository, {side, label, tables: tablesToWrite, commit: true, message: gettext('Seed data')}));
            await reload();
          })}>{gettext('Write the rows to the seed folder and commit')}</Button>
        </div>) : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <TextField label={gettext('Branch, tag or commit (the working copy if empty)')} value={state} onChange={(e) => setState(e.target.value)} />
        <Select label={gettext('Rows only in the database')} value={mode} options={[{value: 'upsert', label: gettext('Leave them alone')}, {value: 'sync', label: gettext('Delete them (sync)')}]} onChange={(v) => { setMode(v); setPlan(null); }} />
      </Box>
      {items ? (items.length === 0 ? <div>{gettext('No seed data in this state.')}</div> : (
        <div role="group" aria-label={gettext('Seed files')}>
          {items.map((i) => <Checkbox key={i.path} label={`${i.table} · ${gettext('key')} ${i.key.join(', ')} · ${i.problem ? i.problem : `${i.rows} ${gettext('rows')}`}`} checked={paths.includes(i.path)} onChange={(c) => { setPaths(c ? [...paths, i.path] : paths.filter((p) => p !== i.path)); setPlan(null); }} />)}
        </div>)) : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Button disabled={!side || !paths.length || busy} onClick={() => act(async () => { setResult(null); setPlan(await client.seedPlan(repository, request())); })}>{gettext('Plan the changes to the database')}</Button>
      </Box>
      {plan ? (
        <section aria-label={gettext('Seed plan')}>
          {plan.tables.map((t) => (
            <div key={t.path}>
              <strong>{t.table}</strong>{`: ${t.insert} ${gettext('to add')}, ${t.update} ${gettext('to update')}, ${t.delete} ${gettext('to delete')}, ${t.same} ${gettext('unchanged')}, ${t.left_alone} ${gettext('left alone')}.`}
              {t.rejected_count ? <div role="alert">{`${t.rejected_count} ${gettext('rows of the file do not fit the table')}: ${t.rejected[0].reason}`}</div> : null}
              {t.missing_required.length ? <div role="alert">{`${gettext('The table needs a value for')} ${t.missing_required.join(', ')}.`}</div> : null}
              {t.sample_update.length ? <ul>{t.sample_update.map((u, i) => <li key={i}>{`${gettext('Update')} ${Object.values(u.key).join(', ')}: ${Object.keys(u.now).map((k) => `${k} ${u.was[k] ?? ''} → ${u.now[k] ?? ''}`).join('; ')}`}</li>)}</ul> : null}
            </div>))}
          {canApply ? (
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label={gettext('Type the name of the database to confirm')} value={typed} onChange={(e) => setTyped(e.target.value)} />
              {deletes ? <Checkbox label={`${gettext('Delete')} ${deletes} ${gettext('rows that are not in the files')}`} checked={confirmDelete} onChange={(v) => setConfirmDelete(Boolean(v))} /> : null}
              <Button intent="primary" disabled={busy || !typed || (deletes > 0 && !confirmDelete)} onClick={() => act(async () => setResult(await client.seedApply(repository, request({typed, confirm_delete: confirmDelete}))))}>{gettext('Apply to the database')}</Button>
            </Box>) : <div>{gettext('Applying seed data needs a permission you do not hold.')}</div>}
        </section>) : null}
      {result?.note ? <div role="status" aria-label={gettext('Result')}>{result.note}{result.counts?.length ? ` ${result.counts.map((c) => `${c.table}: ${c.inserted} ${gettext('added')}, ${c.updated} ${gettext('updated')}, ${c.deleted} ${gettext('deleted')}`).join('; ')}.` : ''}</div> : null}
      {result?.written ? <div role="status" aria-label={gettext('Written')}>{result.written.map((w) => `${w.path}: ${w.rows} ${gettext('rows')}`).join('; ')}</div> : null}
    </Box>
  );
}

SeedDataBlock.propTypes = {client: PropTypes.object.isRequired, repository: PropTypes.string.isRequired, connections: PropTypes.array, canWrite: PropTypes.bool, canApply: PropTypes.bool, tables: PropTypes.func.isRequired};
