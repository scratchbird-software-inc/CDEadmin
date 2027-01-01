/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Large transfers in chunks (docs/DATA_DEVELOPER.md DD-IO-04), a block of the Transfer chip: choose each table's key, start, carry on in bounded steps with progress, stop and carry on
// later, and settle a chunk whose outcome is unknown. Every check and every write is the host's; this block asks again only when the person does, and never retries an unknown chunk.

import {useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';

const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');
const keyList = (text) => String(text || '').split(',').map((t) => t.trim()).filter(Boolean);

export default function ResumableTransfer({client, tables, request, label, typed, canTransfer}) {
  const [keys, setKeys] = useState({});
  const [chunk, setChunk] = useState('5000');
  const [job, setJob] = useState(null);
  const [items, setItems] = useState([]);
  const [evidence, setEvidence] = useState({});
  const [running, setRunning] = useState(false);
  const [problem, setProblem] = useState('');
  const stop = useRef(false);
  const reload = () => Promise.resolve().then(() => client.resumableJobs()).then((got) => setItems(got.items)).catch(() => {});
  useEffect(() => { reload(); }, [client]);
  const guard = async (work) => { setProblem(''); try { await work(); } catch (e) { setProblem(why(e)); } };
  const carryOn = (id) => guard(async () => {
    stop.current = false;
    setRunning(true);
    try {
      let got;
      do {
        got = await client.resumableStep(id);
        setJob(got);
      } while (got.status === 'in_progress' && !stop.current);
    } finally { setRunning(false); reload(); }
  });
  const ready = tables.length > 0 && tables.every((t) => keyList(keys[t.table]).length > 0);
  return (
    <Box data-testid="resumable-transfer" role="group" aria-label={gettext('Large transfer in chunks')} sx={{display: 'flex', flexDirection: 'column', gap: 1, borderTop: '1px solid', paddingTop: 1}}>
      <h4 style={{margin: '4px 0'}}>{gettext('Large transfer in chunks')}</h4>
      <p style={{margin: 0}}>{gettext('Copies the tables in key order, a chunk at a time, each chunk committed on its own, with progress. You can stop and carry on later from the last committed chunk. Choose the column or columns that identify a row in each table; the key must be filled and unique. A chunk whose outcome is not known is never retried: you look at the evidence and settle it.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      {!job ? (
        <>
          {tables.map((t) => <TextField key={t.table} label={`${gettext('Key columns of')} ${t.table}`} value={keys[t.table] || ''} onChange={(e) => setKeys({...keys, [t.table]: e.target.value})} />)}
          <TextField label={gettext('Rows in a chunk')} value={chunk} onChange={(e) => setChunk(e.target.value)} />
          <Button intent="danger" disabled={!ready || !typed || !canTransfer || running} onClick={() => guard(async () => {
            const map = {};
            tables.forEach((t) => { map[t.table] = keyList(keys[t.table]); });
            const began = await client.resumableStart(request({label, typed, keys: map, chunk: Number(chunk) || undefined}));
            setJob(began);
            reload();
          })}>{gettext('Start a transfer in chunks')}</Button>
        </>) : null}
      {job ? (
        <section aria-label={gettext('Transfer progress')} role="status">
          <strong>{`${job.label || label}: ${job.percent}% (${job.rows} ${gettext('of')} ${job.total} ${gettext('rows')})`}</strong>
          <div>{{in_progress: gettext('In progress'), done: gettext('Done'), failed: gettext('A chunk failed and was rolled back'), unknown: gettext('A chunk has an unknown outcome')}[job.status]}</div>
          {job.note ? <div>{job.note}</div> : null}
          <ul>{job.tables.map((t) => <li key={t.table}>{`${t.table}: ${t.rows} ${gettext('of')} ${t.total}, ${t.state}${t.error && t.error.message ? ` (${t.error.message})` : ''}`}</li>)}</ul>
          {job.status === 'in_progress' || job.status === 'failed' ? (
            <Box sx={{display: 'flex', gap: 1}}>
              <Button intent="primary" disabled={running || !canTransfer} onClick={() => carryOn(job.id)}>{job.rows ? gettext('Carry on') : gettext('Copy')}</Button>
              <Button disabled={!running} onClick={() => { stop.current = true; }}>{gettext('Stop after this chunk')}</Button>
              <Button disabled={running} onClick={() => guard(async () => { setJob(null); await client.resumableAbandon(job.id); reload(); })}>{gettext('Abandon (removes nothing)')}</Button>
            </Box>) : null}
          {job.status === 'unknown' ? job.tables.filter((t) => t.state === 'unknown').map((t) => {
            const e = evidence[t.table];
            return (
              <div key={t.table} role="group" aria-label={`${gettext('Settle')} ${t.table}`}>
                <Button disabled={!canTransfer} onClick={() => guard(async () => { const got = await client.resumableSettle(job.id, t.table); setEvidence({...evidence, [t.table]: got.evidence}); })}>{`${gettext('Check what the target holds for')} ${t.table}`}</Button>
                {e ? (
                  <div>
                    <div>{`${gettext('The target holds')} ${e.target_rows} ${gettext('new rows. Not written would leave')} ${e.if_not_applied}; ${gettext('written would leave')} ${e.if_applied}.`}</div>
                    <Button disabled={e.matches !== 'applied'} onClick={() => guard(async () => { const got = await client.resumableSettle(job.id, t.table, 'applied'); setJob(got); })}>{gettext('Settle: the chunk was written')}</Button>
                    <Button disabled={e.matches !== 'not_applied'} onClick={() => guard(async () => { const got = await client.resumableSettle(job.id, t.table, 'not_applied'); setJob(got); })}>{gettext('Settle: the chunk was not written')}</Button>
                    {e.matches === null ? <div role="alert">{gettext('The count matches neither. Studio cannot settle this; look at the table.')}</div> : null}
                  </div>) : null}
              </div>);
          }) : null}
          {job.status === 'done' ? <Button onClick={() => setJob(null)}>{gettext('Start another')}</Button> : null}
        </section>) : null}
      {items.length ? (
        <div role="group" aria-label={gettext('Your transfers')}>
          <strong>{gettext('Your transfers')}</strong>
          <ul>{items.map((i) => (
            <li key={i.id}>{`${i.label}: ${i.status}`}{i.status !== 'abandoned' ? <Button disabled={running} onClick={() => guard(async () => setJob(await client.resumableJob(i.id)))}>{`${gettext('Open')} ${i.label}`}</Button> : null}</li>))}
          </ul>
        </div>) : null}
    </Box>
  );
}

ResumableTransfer.propTypes = {client: PropTypes.object.isRequired, tables: PropTypes.array.isRequired, request: PropTypes.func.isRequired, label: PropTypes.string, typed: PropTypes.string, canTransfer: PropTypes.bool};
