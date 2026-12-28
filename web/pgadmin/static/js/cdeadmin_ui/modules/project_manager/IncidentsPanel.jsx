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
import {CommandBinder} from './pmCommands';
import AttachmentsPanel from '../../attachments/AttachmentsPanel';
import SharePanel from './SharePanel';
import EscalationPanel from './EscalationPanel';

const SEVERITIES = ['low', 'medium', 'high', 'critical'];
const STATES = ['acknowledged', 'investigating', 'mitigated', 'resolved'];
const CAUSES = ['', 'change', 'capacity', 'hardware', 'software', 'network', 'security', 'human', 'third_party', 'unknown'];
const words = (value) => String(value || '').replace(/_/g, ' ');
const minutes = (seconds) => (seconds == null ? gettext('not yet') : `${Math.round(seconds / 60)} ${gettext('min')}`);

export default function IncidentsPanel({client, onChanged, onOpenRunbook}) {
  const [filter, setFilter] = useState('open');
  const [items, setItems] = useState([]);
  const [chosen, setChosen] = useState(null);
  const [form, setForm] = useState({title: '', severity: 'medium', started_at: '', alert: '', asset: ''});
  const [note, setNote] = useState('');
  const [earlier, setEarlier] = useState('');
  const [followUp, setFollowUp] = useState({title: '', assignee: '', due_on: ''});
  const [report, setReport] = useState(null);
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
  const moveStart = () => perform(async () => { await client.moveIncidentStart(chosen.id, earlier); setEarlier(''); await refresh(chosen.id); setNotice(gettext('The start was moved earlier; your activity from then is on the timeline.')); });
  const draftReport = () => perform(async () => { const made = await client.draftIncidentReport(chosen.id); setReport(made); setNotice(gettext('A draft report was made. Open it in Reporting to review and edit; nothing was sent.')); });
  const addFollowUp = () => perform(async () => { await client.addFollowUp(chosen.id, followUp); setFollowUp({title: '', assignee: '', due_on: ''}); await refresh(chosen.id); });
  const finishFollowUp = (item) => perform(async () => { await client.updateWorkItem(item.id, {version: item.version, status: item.status === 'done' ? 'open' : 'done'}); await refresh(chosen.id); });
  const cause = (value) => perform(async () => { await client.setIncidentCause(chosen.id, value); await refresh(chosen.id); });

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}} data-testid="incidents-panel">
      <CommandBinder commands={{
        'incident.start': !busy && form.title.trim() ? start : null,
        'incident.report': chosen && !busy ? draftReport : null,
        'incident.followup': chosen && !busy && followUp.title.trim() ? addFollowUp : null,
        'incident.earlier': chosen && !busy && earlier.trim() ? moveStart : null,
        'incident.note': chosen && !busy && note.trim() ? addNote : null,
        'incident.refresh': () => load().catch((e) => setProblem(workErrorMessage(e))),
      }} />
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
            <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label={gettext('Started earlier (UTC)')} placeholder="2026-12-20T09:30:00Z" value={earlier} onChange={(e) => setEarlier(e.target.value)} />
              <Button disabled={busy || !earlier.trim()} onClick={moveStart}>{gettext('Add earlier activity')}</Button>
              <Button disabled={busy} onClick={draftReport}>{gettext('Draft report')}</Button>
            </Box>
            {report ? <p role="status" style={{margin: '4px 0'}}>{gettext('Draft report')}: {report.name}</p> : null}
            <h4 style={{margin: '8px 0 2px'}}>{gettext('Runbooks')}</h4>
            <ul aria-label={gettext('Runbooks')} style={{margin: 0}}>
              {(chosen.runbooks || []).map((r) => <li key={r.id}><button type="button" onClick={() => onOpenRunbook?.(r)}>{r.title}</button>{r.is_default ? ` (${gettext('default')})` : ''}</li>)}
              {(chosen.runbooks || []).length ? null : <li>{gettext('No runbook is linked to this alert, connection or asset.')}</li>}
            </ul>
            <h4 style={{margin: '8px 0 2px'}}>{gettext('Follow-up actions')}</h4>
            <ul aria-label={gettext('Follow-up actions')} style={{margin: 0}}>
              {(chosen.follow_ups || []).map((f) => (
                <li key={f.id}>
                  <label><input type="checkbox" checked={f.status === 'done'} disabled={busy} onChange={() => finishFollowUp(f)} aria-label={`${gettext('Done')}: ${f.title}`} /> {f.title}</label>
                  {f.assignee ? ` · ${f.assignee}` : ''}{f.due_on ? ` · ${f.due_on}` : ''}{f.overdue ? ` · ${gettext('overdue')}` : ''}
                </li>))}
              {(chosen.follow_ups || []).length ? null : <li>{gettext('None yet.')}</li>}
            </ul>
            <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label={gettext('Follow-up action')} value={followUp.title} onChange={(e) => setFollowUp({...followUp, title: e.target.value})} />
              <TextField label={gettext('Who')} value={followUp.assignee} onChange={(e) => setFollowUp({...followUp, assignee: e.target.value})} />
              <TextField label={gettext('Due (YYYY-MM-DD)')} value={followUp.due_on} onChange={(e) => setFollowUp({...followUp, due_on: e.target.value})} />
              <Button disabled={busy || !followUp.title.trim()} onClick={addFollowUp}>{gettext('Add follow-up')}</Button>
            </Box>
            <h4 style={{margin: '8px 0 2px'}}>{gettext('What you did meanwhile')}</h4>
            <ul aria-label={gettext('Your activity')} style={{margin: 0}}>
              {(chosen.activity || []).map((a, i) => <li key={i}>{a.at} · {a.kind}{a.summary ? ` · ${a.summary}` : ''}{a.outcome && a.outcome !== 'ok' ? ` · ${a.outcome}` : ''}</li>)}
              {(chosen.activity || []).length ? null : <li>{gettext('Nothing from your activity journal in this window.')}</li>}
            </ul>
            <AttachmentsPanel key={chosen.id} ownerKind="pm.incident" ownerId={chosen.id} />
            {chosen.state !== 'resolved' ? <EscalationPanel key={`esc-${chosen.id}`} client={client} incidentId={chosen.id} onChanged={onChanged} /> : null}
            <SharePanel key={`share-${chosen.id}`} client={client} kind="incident" id={chosen.id} />
            <ol aria-label={gettext('Timeline')}>
              {chosen.timeline.map((e, i) => <li key={i}>{e.at} · {e.kind === 'state' ? `${gettext('State')}: ${e.state}` : (e.kind === 'link' ? gettext('Link') : gettext('Note'))}{e.text ? ` · ${e.text}` : ''}</li>)}
            </ol>
          </div>) : <div>{gettext('Choose an incident to see its timeline.')}</div>}
      </Box>
    </Box>
  );
}
IncidentsPanel.propTypes = {client: PropTypes.object.isRequired, onChanged: PropTypes.func, onOpenRunbook: PropTypes.func};
