/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Change capture (docs/DATA_DEVELOPER.md DD-CDC, DD-D24): watch one table through a key. Each pass compares the table with the saved snapshot and keeps what changed as events, which can
// be inspected, exported, delivered to a sink table and replayed over a bounded range. This finds what changed between two passes, not every change made, and the page says so. Every
// check, refusal and outcome is the host's; an unknown delivery is shown as unknown and the page never retries it.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {TablePick} from './PipelinesPanel';
import UnattendedSchedule from './UnattendedSchedule';

const SUPPORTED = /postgres|sqlite|duckdb|mysql|mariadb|firebird/i;
const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');
const STATE = {new: gettext('Not started'), ready: gettext('Ready'), stopped: gettext('Stopped: columns changed'), unknown: gettext('Delivery outcome unknown')};
const blank = {name: '', source: null, key: '', columns: '', sink: null, method: 'compare'};
const list = (text) => String(text || '').split(',').map((t) => t.trim()).filter(Boolean);
const part = (v) => ({side: v.side, label: v.label, table: v.table});

export function toFlow(draft) {
  if (!draft.source?.table) throw new Error(gettext('Choose the table to watch.'));
  return {name: draft.name, method: draft.method || 'compare', source: part(draft.source), key: list(draft.key), columns: list(draft.columns), ...(draft.sink?.table ? {sink: part(draft.sink)} : {})};
}

const save = (name, text) => {
  const url = URL.createObjectURL(new Blob([text], {type: 'application/x-ndjson'}));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
};

export default function ChangeCapturePanel({client, moveClient, connections = [], download = save}) {
  const usable = useMemo(() => connections.filter((c) => SUPPORTED.test(String(c.engine || ''))), [connections]);
  const [items, setItems] = useState([]);
  const [canRun, setCanRun] = useState(false);
  const [id, setId] = useState('');
  const [draft, setDraft] = useState(blank);
  const [flow, setFlow] = useState(null);
  const [events, setEvents] = useState(null);
  const [result, setResult] = useState(null);
  const [typed, setTyped] = useState('');
  const [typedSource, setTypedSource] = useState('');
  const [range, setRange] = useState({after: '0', upto: ''});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const act = async (work) => { setBusy(true); setProblem(''); try { await work(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); } };
  const refresh = async (keep) => {
    const got = await client.list();
    setItems(got.items);
    setCanRun(got.can_run);
    if (keep) { setFlow(await client.get(keep)); setEvents(await client.events(keep, {limit: 100})); }
  };
  useEffect(() => { let live = true; client.list().then((got) => { if (live) { setItems(got.items); setCanRun(got.can_run); } }).catch((e) => { if (live) setProblem(why(e)); }); return () => { live = false; }; }, [client]);
  const set = (patch) => setDraft({...draft, ...patch});
  const place = (v) => ({key: String((usable.find((c) => c.serverId === v.side?.sid && (c.databaseTargetId || null) === (v.side?.database_target_id || null)) || {}).id || v.label), side: v.side, label: v.label, table: v.table});
  const open = async (v) => {
    setId(v);
    setResult(null);
    if (!v) { setDraft(blank); setFlow(null); setEvents(null); return; }
    const got = await client.get(v);
    const d = got.definition;
    setDraft({name: d.name, method: d.method || 'compare', source: place(d.source), key: d.key.join(', '), columns: d.columns.join(', '), sink: d.sink ? place(d.sink) : null});
    setFlow(got);
    setEvents(await client.events(v, {limit: 100}));
  };
  const sinkName = flow?.definition?.sink?.label;
  const needsTyped = Boolean(sinkName);
  const isLog = flow?.definition?.method === 'log';
  const ok = canRun && id && flow;
  const ready = ok && flow.state === 'ready';
  return (
    <Box data-testid="capture-panel" role="group" aria-label={gettext('Change capture')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}}>
      <p style={{margin: 0}}>{gettext('A capture flow watches one table through a key. A compare flow compares the table with the snapshot of the last pass and keeps what changed as events: it finds what changed between two passes, not every change made, and needs nothing set up on the server. A log flow follows the server\'s change log, so every committed change is seen in commit order. On PostgreSQL it needs a publication and a replication slot, which hold back WAL until the flow reads them; on MySQL and MariaDB it reads the binary log from a saved position and creates nothing, but the server must still hold the file. A pass is started by you or runs on a schedule you authorise. Delivery to a sink table is at least once and by key, so applying an event again leaves the table as it was.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Saved flows')} value={id} options={[{value: '', label: gettext('Choose a flow')}, ...items.map((f) => ({value: f.id, label: `${f.name} · ${STATE[f.state]}${f.pending ? ` · ${f.pending} ${gettext('to deliver')}` : ''}`}))]} onChange={(v) => act(() => open(v))} />
        <Button onClick={() => { setId(''); setDraft(blank); setFlow(null); setEvents(null); setResult(null); }}>{gettext('New flow')}</Button>
        {id ? <Button disabled={busy} onClick={() => act(async () => { await client.remove(id); setId(''); setDraft(blank); setFlow(null); setEvents(null); await refresh(); })}>{gettext('Delete the flow')}</Button> : null}
      </Box>
      <TextField label={gettext('Name of the flow')} value={draft.name} onChange={(e) => set({name: e.target.value})} />
      <TablePick title={gettext('Watch')} usable={usable} value={draft.source} tablesOf={(s) => moveClient.tables(s)} onChange={(v) => set({source: v})} />
      <Select label={gettext('How changes are found')} value={draft.method || 'compare'} options={[{value: 'compare', label: gettext('Compare the table at each pass (any database)')}, {value: 'log', label: gettext('Follow the server\'s change log (PostgreSQL, MySQL, MariaDB)')}]} onChange={(v) => set({method: v})} />
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <TextField label={gettext('Key columns, separated by commas')} value={draft.key} onChange={(e) => set({key: e.target.value})} />
        <TextField label={gettext('Columns to capture, separated by commas (all if empty)')} value={draft.columns} onChange={(e) => set({columns: e.target.value})} />
      </Box>
      <TablePick title={gettext('Deliver to (optional)')} usable={usable} value={draft.sink} tablesOf={(s) => moveClient.tables(s)} onChange={(v) => set({sink: v})} />
      <Box sx={{display: 'flex', gap: 1}}>
        <Button intent="primary" disabled={busy} onClick={() => act(async () => { const saved = await client.save(toFlow(draft), id || undefined); setId(saved.id); setResult(saved.rebaseline ? {note: gettext('The source, key or columns changed, so the saved snapshot was dropped. Take a new baseline.')} : null); await refresh(saved.id); })}>{gettext('Save the flow')}</Button>
      </Box>
      {flow ? (
        <Box role="group" aria-label={gettext('Flow')} sx={{display: 'flex', flexDirection: 'column', gap: 1, borderTop: '1px solid', paddingTop: 1}}>
          <div>{`${STATE[flow.state]} · ${gettext('events')} ${flow.first_seq}–${flow.last_seq}${sinkName ? ` · ${gettext('delivered up to')} ${flow.delivered_seq}` : ''}`}</div>
          {flow.note ? <div>{flow.note}</div> : null}
          {isLog && flow.log ? <div>{flow.log.kind === 'binlog'
            ? `${gettext('Binary log')}: ${flow.log.lsn} · ${gettext('the server removes old log files, so keep passes running')}`
            : `${gettext('Log')}: ${flow.log.slot} · ${gettext('read up to')} ${flow.log.lsn || gettext('not yet')} · ${gettext('the slot holds WAL on the server until it is read')}`}</div> : null}
          {canRun ? (
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              {needsTyped ? <TextField label={gettext('Type the name of the sink database to confirm')} value={typed} onChange={(e) => setTyped(e.target.value)} /> : null}
              {isLog ? (
                <>
                  <TextField label={gettext('Type the name of the source database to confirm')} value={typedSource} onChange={(e) => setTypedSource(e.target.value)} />
                  {!flow.log ? <Button disabled={busy || !typedSource || flow.state === 'unknown'} onClick={() => act(async () => { setResult(await client.logSetup(id, typedSource)); await refresh(id); })}>{gettext('Set the log up')}</Button>
                    : <Button disabled={busy || !typedSource || flow.state === 'unknown'} onClick={() => act(async () => { setResult(await client.logTeardown(id, typedSource)); await refresh(id); })}>{flow.log.kind === 'binlog' ? gettext('Stop following the log') : gettext('Remove the log from the server')}</Button>}
                </>) : (
                <Button disabled={busy || flow.state === 'unknown'} onClick={() => act(async () => { setResult(await client.baseline(id)); await refresh(id); })}>{flow.state === 'new' ? gettext('Take the baseline') : gettext('Take a new baseline')}</Button>)}
              <Button intent="primary" disabled={busy || !ready || (needsTyped && !typed)} onClick={() => act(async () => { setResult(await client.capture(id, typed)); await refresh(id); })}>{gettext('Capture now')}</Button>
              {sinkName ? <Button disabled={busy || flow.state === 'unknown' || !typed} onClick={() => act(async () => { setResult(await client.deliver(id, typed)); await refresh(id); })}>{gettext('Deliver what is pending')}</Button> : null}
              {flow.state === 'stopped' ? (
                <>
                  <Button disabled={busy} onClick={() => act(async () => { setResult(await client.decide(id, 'add')); await refresh(id); })}>{gettext('Add the new columns and start again')}</Button>
                  <Button disabled={busy} onClick={() => act(async () => { setResult(await client.decide(id, 'ignore')); await refresh(id); })}>{gettext('Ignore the new columns')}</Button>
                </>) : null}
              {flow.state === 'unknown' ? (
                <>
                  <Button disabled={busy} onClick={() => act(async () => { setResult(await client.settle(id)); await refresh(id); })}>{gettext('I have checked the sink: deliver the pending events again')}</Button>
                  <Button disabled={busy} onClick={() => act(async () => { setResult(await client.settle(id, flow.last_seq)); await refresh(id); })}>{gettext('I have checked the sink: it holds every event')}</Button>
                </>) : null}
            </Box>) : <div>{gettext('Running a flow needs a permission you do not hold.')}</div>}
          {result ? <div role="status" aria-label={gettext('Result')}>{result.note || (result.state === 'stopped' ? gettext('The columns of the table changed, so the flow stopped.') : `${result.events ?? ''} ${gettext('changes found')}, ${gettext('delivery')}: ${result.delivery?.state ?? '-'}.`)}{result.delivery?.state === 'unknown' ? ` ${gettext('The outcome of the delivery is unknown. It will not be retried until you have looked at the sink and settled it.')}` : ''}{result.warning ? ` ${result.warning}` : ''}{result.more ? ` ${gettext('More changes are waiting: capture again.')}` : ''}</div> : null}
          {events ? (
            <section aria-label={gettext('Events')}>
              <h4 style={{margin: '4px 0'}}>{gettext('Events')}</h4>
              {events.items.length === 0 ? <div>{gettext('No events yet.')}</div> : (
                <table><thead><tr><th>{'#'}</th><th>{gettext('Change')}</th><th>{gettext('Key')}</th><th>{gettext('After')}</th></tr></thead>
                  <tbody>{events.items.map((e) => <tr key={e.seq}><td>{e.seq}</td><td>{e.kind}</td><td>{e.key.join(', ')}</td><td>{e.after ? Object.entries(e.after).map(([k, v]) => `${k}=${v === null ? '' : v}`).join(', ') : ''}</td></tr>)}</tbody></table>)}
              <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                <TextField label={gettext('After event number')} value={range.after} onChange={(e) => setRange({...range, after: e.target.value})} />
                <TextField label={gettext('Up to event number')} value={range.upto} onChange={(e) => setRange({...range, upto: e.target.value})} />
                <Button disabled={busy} onClick={() => act(async () => { const out = await client.exportEvents(id, {after: Number(range.after) || 0, upto: Number(range.upto) || undefined}); download(out.filename, out.text); })}>{gettext('Export the range as a file')}</Button>
                {sinkName && canRun ? <Button disabled={busy || !typed || flow.state === 'unknown'} onClick={() => act(async () => setResult(await client.replay(id, {after: Number(range.after) || 0, upto: Number(range.upto) || 0}, typed)))}>{gettext('Replay the range to the sink')}</Button> : null}
              </Box>
            </section>) : null}
          {flow.passes?.length ? <section aria-label={gettext('Passes')}><h4 style={{margin: '4px 0'}}>{gettext('Passes')}</h4><ul style={{listStyle: 'none', paddingLeft: 0}}>{flow.passes.map((p, i) => <li key={i}>{`${new Date(p.started_at * 1000).toISOString().replace('T', ' ').slice(0, 19)} · ${p.outcome} · ${p.rows_seen} ${gettext('rows')}, ${p.events_found} ${gettext('events')}`}</li>)}</ul></section> : null}
          {client.scheduleGet ? (
            <UnattendedSchedule client={client} id={id} name={draft.name} noun="capture flow" typedLabel={needsTyped ? gettext('Type the name of the sink database to confirm') : null}
              ack={needsTyped ? {key: 'deliver', label: gettext('I know every run delivers the changes it finds to the sink')} : null} />) : null}
        </Box>) : null}
    </Box>
  );
}

ChangeCapturePanel.propTypes = {client: PropTypes.object.isRequired, moveClient: PropTypes.object.isRequired, connections: PropTypes.array, download: PropTypes.func};
