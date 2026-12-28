/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Your incidents (docs/PROJECT_MANAGER.md section 8.1, PM-INC): start one by hand or from an acknowledged alert, work it through acknowledged, investigating,
// mitigated and resolved, record the cause and notes, and read its timeline and response times. The record is yours (PM-D6). A note holds no SQL text and no
// credential; the host refuses one that does. Resolving it can start the report triggers set up in Reporting; this screen says how many ran.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField, TextArea} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {workErrorMessage} from './workClient';

const SEVERITIES = ['low', 'medium', 'high', 'critical'];
const STATES = ['acknowledged', 'investigating', 'mitigated', 'resolved'];
const CAUSES = ['', 'change', 'capacity', 'hardware', 'software', 'network', 'security', 'human', 'third_party', 'unknown'];
const words = (value) => String(value || '').replace(/_/g, ' ');
const minutes = (seconds) => (seconds == null ? gettext('not yet') : `${Math.round(seconds / 60)} ${gettext('min')}`);

export default function IncidentsPanel({client, onChanged}) {
  const [filter, setFilter] = useState('open');
  const [items, setItems] = useState([]);
  const [chosen, setChosen] = useState(null);
  const [form, setForm] = useState({title: '', severity: 'medium', started_at: '', alert: '', asset: ''});
  const [note, setNote] = useState('');
  const [problem, setProblem] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const got = await client.incidents(filter === 'all' ? '' : filter);
    setItems(got.items || []);
  }, [client, filter]);
  useEffect(() => { load().catch((e) => setProblem(workErrorMessage(e))); }, [load]);

  const perform = async (work) => {
    setBusy(true); setProblem(''); setNotice('');
    try { await work(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const open = (id) => perform(async () => setChosen(await client.incident(id)));
  const refresh = async (id) => { await load(); setChosen(await client.incident(id)); onChanged?.(); };

  const start = () => perform(async () => {
    const made = await client.startIncident({title: form.title, severity: form.severity, started_at: form.started_at || undefined, alert: form.alert || undefined, asset: form.asset});
    setForm({title: '', severity: 'medium', started_at: '', alert: '', asset: ''});
    await refresh(made.id);
    setNotice(gettext('Incident started.'));
  });
  const move = (state) => perform(async () => {
    const done = await client.setIncidentState(chosen.id, state, {version: chosen.version});
    await refresh(chosen.id);
    if (state === 'resolved') {
      const ran = Array.isArray(done.triggers) ? done.triggers.length : 0;
      setNotice(done.triggers?.error ? gettext('Resolved. A report trigger failed and no draft was made.') : `${gettext('Resolved.')} ${ran ? `${ran} ${gettext('report draft(s) were started for review.')}` : gettext('No report trigger matched.')}`);
    }
  });
  const addNote = () => perform(async () => { await client.addIncidentNote(chosen.id, note); setNote(''); await refresh(chosen.id); });
  const cause = (value) => perform(async () => { await client.setIncidentCause(chosen.id, value); await refresh(chosen.id); });

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}} data-testid="incidents-panel">
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Start an incident')}>
        <TextField label={gettext('What happened')} value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} />
        <Select label={gettext('Severity')} value={form.severity} options={SEVERITIES.map((v) => ({value: v, label: v}))} onChange={(v) => setForm({...form, severity: v})} />
        <TextField label={gettext('Started at (UTC, optional)')} placeholder="2026-12-20T10:00:00Z" value={form.started_at} onChange={(e) => setForm({...form, started_at: e.target.value})} />
        <TextField label={gettext('Alert (optional)')} value={form.alert} onChange={(e) => setForm({...form, alert: e.target.value})} />
        <TextField label={gettext('Asset (optional)')} value={form.asset} onChange={(e) => setForm({...form, asset: e.target.value})} />
        <Button disabled={busy || !form.title.trim()} onClick={start}>{gettext('Start incident')}</Button>
      </Box>
      {problem ? <div role="alert">{problem}</div> : null}
      {notice ? <div role="status">{notice}</div> : null}
      <Box sx={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2}}>
        <div>
          <Select label={gettext('Show')} value={filter} onChange={setFilter} options={[{value: 'open', label: gettext('Open')}, {value: 'all', label: gettext('All')}, ...STATES.map((v) => ({value: v, label: v}))]} />
          <table style={{borderCollapse: 'collapse', width: '100%'}} aria-label={gettext('Incidents')}>
            <thead><tr><th>{gettext('Started (UTC)')}</th><th>{gettext('Title')}</th><th>{gettext('Severity')}</th><th>{gettext('State')}</th></tr></thead>
            <tbody>
              {items.map((i) => (
                <tr key={i.id} aria-selected={chosen?.id === i.id}>
                  <td>{i.started_at}</td>
                  <td><button type="button" onClick={() => open(i.id)} aria-label={`${gettext('Open')} ${i.title}`}>{i.title}</button></td>
                  <td>{i.severity}</td><td>{i.state}</td>
                </tr>))}
              {items.length ? null : <tr><td colSpan={4}>{gettext('No incidents here.')}</td></tr>}
            </tbody>
          </table>
        </div>
        {chosen ? (
          <div data-testid="incident-detail">
            <h3 style={{margin: 0}}>{chosen.title}</h3>
            <p style={{margin: '4px 0'}}>{chosen.severity} · {chosen.state} · {chosen.origin === 'alert' ? gettext('from an alert') : gettext('started by hand')}</p>
            <p style={{margin: '4px 0'}}>{gettext('To acknowledge')}: {minutes(chosen.durations.to_acknowledge)} · {gettext('to mitigate')}: {minutes(chosen.durations.to_mitigate)} · {gettext('to resolve')}: {minutes(chosen.durations.to_resolve)}</p>
            {chosen.state === 'resolved' ? null : (
              <Box sx={{display: 'flex', gap: 0.5, flexWrap: 'wrap'}}>
                {STATES.filter((s) => s !== chosen.state).map((s) => <Button key={s} disabled={busy} onClick={() => move(s)}>{gettext('Mark')} {s}</Button>)}
              </Box>)}
            <Select label={gettext('Cause')} value={chosen.cause || ''} onChange={cause} disabled={busy} options={CAUSES.map((c) => ({value: c, label: c ? words(c) : gettext('not set')}))} />
            <TextArea rows={2} label={gettext('Add a note')} value={note} onChange={(e) => setNote(e.target.value)} />
            <Button disabled={busy || !note.trim()} onClick={addNote}>{gettext('Add note')}</Button>
            <ol aria-label={gettext('Timeline')}>
              {chosen.timeline.map((e, i) => <li key={i}>{e.at} · {e.kind === 'state' ? `${gettext('State')}: ${e.state}` : (e.kind === 'link' ? gettext('Link') : gettext('Note'))}{e.text ? ` · ${e.text}` : ''}</li>)}
            </ol>
          </div>) : <div>{gettext('Choose an incident to see its timeline.')}</div>}
      </Box>
    </Box>
  );
}
IncidentsPanel.propTypes = {client: PropTypes.object.isRequired, onChanged: PropTypes.func};
