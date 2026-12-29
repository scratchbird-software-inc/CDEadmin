/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Support (docs/PROJECT_MANAGER.md section 8.4): who is on call (PM-SCH-02), the handover log (PM-SUP-02), the runbooks linked to alerts, connections and assets
// (PM-SUP-01), and the work items and follow-up actions that are open (PM-WI-01, 02, PM-SUP-04). The record is yours (PM-D6): nobody is paged, and what is written
// here is not shared with a team until a master is registered. Text holds no SQL text and no credential; the host refuses one that does.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField, TextArea} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import SharePanel from './SharePanel';
import {workErrorMessage} from './workClient';
import {CommandBinder} from './pmCommands';

const TARGETS = [['alert_type', gettext('Alert type')], ['connection', gettext('Connection')], ['asset', gettext('Asset')]];
const BLANK_SHIFT = {person: '', starts_at: '', ends_at: '', note: ''};
const BLANK_LOG = {author: '', happened: '', still_open: '', next_person: ''};
const BLANK_LINK = {target_kind: 'alert_type', target: '', project_id: '', asset_id: '', title: '', default: false};

export default function SupportPanel({client, onChanged, onOpenRunbook}) {
  const [call, setCall] = useState({person: null, shifts: []});
  const [hand, setHand] = useState({entries: [], open_incidents: []});
  const [books, setBooks] = useState([]);
  const [items, setItems] = useState({items: [], attention: {overdue: 0, due_soon: 0}});
  const [shift, setShift] = useState(BLANK_SHIFT);
  const [log, setLog] = useState(BLANK_LOG);
  const [link, setLink] = useState(BLANK_LINK);
  const [item, setItem] = useState({title: '', assignee: '', due_on: ''});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [c, h, b, w] = await Promise.all([client.onCall(), client.handover(), client.runbooks(), client.workItems('open')]);
    setCall(c); setHand(h); setBooks(b); setItems(w);
  }, [client]);
  useEffect(() => { load().catch((e) => setProblem(workErrorMessage(e))); }, [load]);
  const perform = async (work) => {
    setBusy(true); setProblem('');
    try { await work(); await load(); onChanged?.(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const addShift = () => perform(async () => { await client.addShift(shift); setShift(BLANK_SHIFT); });
  const writeLog = () => perform(async () => { await client.writeHandover(log); setLog(BLANK_LOG); });
  const addLink = () => perform(async () => { await client.linkRunbook(link); setLink(BLANK_LINK); });
  const addItem = () => perform(async () => { await client.createWorkItem(item); setItem({title: '', assignee: '', due_on: ''}); });
  const toggle = (row) => perform(async () => { await client.updateWorkItem(row.id, {version: row.version, status: row.status === 'done' ? 'open' : 'done'}); });

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1.5, padding: 1}} data-testid="support-panel">
      <CommandBinder commands={{
        'support.shift': !busy && shift.person.trim() && shift.starts_at.trim() && shift.ends_at.trim() ? addShift : null,
        'support.handover': !busy && (log.happened.trim() || log.still_open.trim() || log.next_person.trim()) && log.author.trim() ? writeLog : null,
        'support.runbook': !busy && link.target.trim() && link.project_id.trim() && link.asset_id.trim() && link.title.trim() ? addLink : null,
        'support.item': !busy && item.title.trim() ? addItem : null,
        'support.refresh': () => load().catch((e) => setProblem(workErrorMessage(e))),
      }} />
      {problem ? <div role="alert">{problem}</div> : null}

      <section aria-label={gettext('On call')}>
        <h3 style={{margin: 0}}>{gettext('On call')}</h3>
        <p style={{margin: '2px 0'}} role="status">
          {call.person ? `${call.person} ${gettext('until')} ${call.until}` : gettext('Nobody is on call now.')}
          {call.next ? ` · ${gettext('next')}: ${call.next.person} ${gettext('from')} ${call.next.starts_at}` : ''}
        </p>
        <ul aria-label={gettext('Shifts')} style={{margin: 0}}>
          {(call.shifts || []).map((s) => <li key={s.id}>{s.person} · {s.starts_at} → {s.ends_at}{s.note ? ` · ${s.note}` : ''} <button type="button" disabled={busy} onClick={() => perform(() => client.removeShift(s.id))} aria-label={`${gettext('Remove the shift of')} ${s.person}`}>{gettext('Remove')}</button></li>)}
        </ul>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Person')} value={shift.person} onChange={(e) => setShift({...shift, person: e.target.value})} />
          <TextField label={gettext('From (UTC)')} placeholder="2026-12-28T08:00:00Z" value={shift.starts_at} onChange={(e) => setShift({...shift, starts_at: e.target.value})} />
          <TextField label={gettext('To (UTC)')} placeholder="2026-12-28T16:00:00Z" value={shift.ends_at} onChange={(e) => setShift({...shift, ends_at: e.target.value})} />
          <TextField label={gettext('Note')} value={shift.note} onChange={(e) => setShift({...shift, note: e.target.value})} />
          <Button disabled={busy || !shift.person.trim() || !shift.starts_at.trim() || !shift.ends_at.trim()} onClick={addShift}>{gettext('Add shift')}</Button>
        </Box>
      </section>

      <section aria-label={gettext('Handover')}>
        <h3 style={{margin: 0}}>{gettext('Handover')}</h3>
        <p style={{margin: '2px 0'}}>{gettext('Open incidents')}: {(hand.open_incidents || []).length ? hand.open_incidents.map((i) => `${i.title} (${i.severity}, ${i.state})`).join('; ') : gettext('none')}</p>
        <ul aria-label={gettext('Handover log')} style={{margin: 0}}>
          {(hand.entries || []).map((e) => (
            <li key={e.id}>{e.written_at} · {e.author}
              {e.happened ? <div>{gettext('What happened')}: {e.happened}</div> : null}
              {e.still_open ? <div>{gettext('Still open')}: {e.still_open}</div> : null}
              {e.next_person ? <div>{gettext('The next person must know')}: {e.next_person}</div> : null}
            </li>))}
          {(hand.entries || []).length ? null : <li>{gettext('Nothing written yet.')}</li>}
        </ul>
        <TextField label={gettext('Your name')} value={log.author} onChange={(e) => setLog({...log, author: e.target.value})} />
        <TextArea rows={2} label={gettext('What happened')} value={log.happened} onChange={(e) => setLog({...log, happened: e.target.value})} />
        <TextArea rows={2} label={gettext('What is still open')} value={log.still_open} onChange={(e) => setLog({...log, still_open: e.target.value})} />
        <TextArea rows={2} label={gettext('What the next person must know')} value={log.next_person} onChange={(e) => setLog({...log, next_person: e.target.value})} />
        <Button disabled={busy || !log.author.trim() || !(log.happened.trim() || log.still_open.trim() || log.next_person.trim())} onClick={writeLog}>{gettext('Write handover')}</Button>
      </section>

      <section aria-label={gettext('Runbooks')}>
        <h3 style={{margin: 0}}>{gettext('Runbooks')}</h3>
        <ul aria-label={gettext('Linked runbooks')} style={{margin: 0}}>
          {books.map((b) => <li key={b.id}>{b.title} · {b.target_kind.replace('_', ' ')}: {b.target}{b.is_default ? ` (${gettext('default')})` : ''} <button type="button" onClick={() => onOpenRunbook?.(b)}>{gettext('Open')}</button> <button type="button" disabled={busy} onClick={() => perform(() => client.unlinkRunbook(b.id))} aria-label={`${gettext('Unlink')} ${b.title}`}>{gettext('Unlink')}</button></li>)}
          {books.length ? null : <li>{gettext('No runbook is linked yet. A runbook is a document or notebook in a project; linking it here does not copy it.')}</li>}
        </ul>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <Select label={gettext('Linked to')} value={link.target_kind} onChange={(v) => setLink({...link, target_kind: v})} options={TARGETS.map(([value, label]) => ({value, label}))} />
          <TextField label={gettext('Alert type, connection or asset')} value={link.target} onChange={(e) => setLink({...link, target: e.target.value})} />
          <TextField label={gettext('Project')} value={link.project_id} onChange={(e) => setLink({...link, project_id: e.target.value})} />
          <TextField label={gettext('Document or notebook')} value={link.asset_id} onChange={(e) => setLink({...link, asset_id: e.target.value})} />
          <TextField label={gettext('Title')} value={link.title} onChange={(e) => setLink({...link, title: e.target.value})} />
          <label><input type="checkbox" checked={link.default} onChange={(e) => setLink({...link, default: e.target.checked})} /> {gettext('Default')}</label>
          <Button disabled={busy || !link.target.trim() || !link.project_id.trim() || !link.asset_id.trim() || !link.title.trim()} onClick={addLink}>{gettext('Link runbook')}</Button>
        </Box>
      </section>

      <section aria-label={gettext('Work items')}>
        <h3 style={{margin: 0}}>{gettext('Work items')}</h3>
        <p style={{margin: '2px 0'}}>{items.attention.overdue} {gettext('overdue')} · {items.attention.due_soon} {gettext('due within three days')}</p>
        <ul aria-label={gettext('Open work items')} style={{margin: 0}}>
          {(items.items || []).map((w) => (
            <li key={w.id}><label><input type="checkbox" checked={w.status === 'done'} disabled={busy} onChange={() => toggle(w)} aria-label={`${gettext('Done')}: ${w.title}`} /> {w.title}</label>
              {w.kind === 'follow_up' ? ` · ${gettext('follow-up')}` : ''}{w.assignee ? ` · ${w.assignee}` : ''}{w.due_on ? ` · ${w.due_on}` : ''}{w.overdue ? ` · ${gettext('overdue')}` : ''}</li>))}
          {(items.items || []).length ? null : <li>{gettext('Nothing open.')}</li>}
        </ul>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Work item')} value={item.title} onChange={(e) => setItem({...item, title: e.target.value})} />
          <TextField label={gettext('Who')} value={item.assignee} onChange={(e) => setItem({...item, assignee: e.target.value})} />
          <TextField label={gettext('Due (YYYY-MM-DD)')} value={item.due_on} onChange={(e) => setItem({...item, due_on: e.target.value})} />
          <Button disabled={busy || !item.title.trim()} onClick={addItem}>{gettext('Add work item')}</Button>
        </Box>
      </section>
      <Box sx={{display: 'flex', flexDirection: 'column', gap: 1}}>
        <SharePanel client={client} kind="handover" label={gettext('Share the handover log')} />
        <SharePanel client={client} kind="work_item" label={gettext('Share my work items')} />
        <SharePanel client={client} kind="rota" label={gettext('Share the on-call rota')} />
      </Box>
    </Box>
  );
}
SupportPanel.propTypes = {client: PropTypes.object.isRequired, onChanged: PropTypes.func, onOpenRunbook: PropTypes.func};
