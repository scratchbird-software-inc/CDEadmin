/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Runbook authoring (docs/PROJECT_MANAGER.md PM-SUP-01, PM-D33): write a runbook as ordered steps with what to expect, publish it and link it to an alert type, a connection or an asset.
// A step is an instruction to a person and never runs anything. The host decides every rule (work_store/runbook_docs.py).

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import SharePanel from './SharePanel';
import {workErrorMessage} from './workClient';

const TARGETS = ['alert_type', 'connection', 'asset'];
const toLines = (steps) => steps.map((s) => (s.expect ? `${s.body}\n=> ${s.expect}` : s.body)).join('\n---\n');
const toSteps = (text) => text.split(/\n---\n/).map((chunk) => chunk.trim()).filter(Boolean).map((chunk) => {
  const at = chunk.lastIndexOf('\n=> ');
  return at < 0 ? {body: chunk} : {body: chunk.slice(0, at).trim(), expect: chunk.slice(at + 4).trim()};
});

export default function RunbookDocsPanel({client}) {
  const [items, setItems] = useState([]);
  const [doc, setDoc] = useState(null);
  const [draft, setDraft] = useState({title: '', summary: '', steps: ''});
  const [link, setLink] = useState({target_kind: 'alert_type', target: ''});
  const [problem, setProblem] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setItems(await client.runbookDocs()); } catch (e) { setProblem(workErrorMessage(e)); }
  }, [client]);
  useEffect(() => { load(); }, [load]);

  const open = async (id) => {
    setProblem(''); setNote('');
    try {
      const full = await client.runbookDoc(id);
      setDoc(full); setDraft({title: full.title, summary: full.summary, steps: toLines(full.steps)});
    } catch (e) { setProblem(workErrorMessage(e)); }
  };
  const act = async (work) => {
    setBusy(true); setProblem(''); setNote('');
    try { await work(); await load(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const create = () => act(async () => {
    const made = await client.addRunbookDoc({title: draft.title, summary: draft.summary, steps: toSteps(draft.steps)});
    setDoc(made); setDraft({title: made.title, summary: made.summary, steps: toLines(made.steps)});
  });
  const save = (extra = {}) => act(async () => {
    const saved = await client.saveRunbookDoc(doc.id, {version: doc.version, title: draft.title, summary: draft.summary, steps: toSteps(draft.steps), ...extra});
    setDoc(saved); setDraft({title: saved.title, summary: saved.summary, steps: toLines(saved.steps)});
  });
  const remove = () => act(async () => { await client.deleteRunbookDoc(doc.id, doc.version); setDoc(null); setDraft({title: '', summary: '', steps: ''}); });
  const doLink = () => act(async () => { await client.linkRunbookDoc(doc.id, link); setNote(gettext('Linked.')); setLink({...link, target: ''}); });
  const refs = doc ? doc.steps.flatMap((s) => s.references || []) : [];

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}} data-testid="runbook-docs-panel">
      <h3 style={{margin: 0}}>{gettext('Runbooks')}</h3>
      {problem ? <div role="alert">{problem}</div> : null}
      <ul aria-label={gettext('Runbook list')} style={{margin: 0}}>
        {items.map((r) => (
          <li key={r.id}><button type="button" onClick={() => open(r.id)}>{r.title}</button> {`(${r.status}, ${r.steps} ${gettext('steps')})`}</li>))}
        {items.length ? null : <li>{gettext('No runbooks written yet.')}</li>}
      </ul>
      <Box sx={{display: 'flex', flexDirection: 'column', gap: 0.5}} role="group" aria-label={gettext('Write a runbook')}>
        <TextField label={gettext('Runbook title')} value={draft.title} onChange={(e) => setDraft({...draft, title: e.target.value})} />
        <TextField label={gettext('Runbook summary')} value={draft.summary} onChange={(e) => setDraft({...draft, summary: e.target.value})} />
        <TextField label={gettext('Steps')} multiline minRows={6} value={draft.steps} onChange={(e) => setDraft({...draft, steps: e.target.value})}
          helperText={gettext('Separate steps with a line of ---. Put "=> what to expect" on the last line of a step. [[kind:name]] names a connection, asset or design.')} />
        <Box sx={{display: 'flex', gap: 0.5}}>
          {doc ? <Button disabled={busy || !draft.title.trim()} onClick={() => save()}>{gettext('Save runbook')}</Button>
            : <Button disabled={busy || !draft.title.trim()} onClick={create}>{gettext('Create runbook')}</Button>}
          {doc && doc.status !== 'published' ? <Button disabled={busy} onClick={() => save({status: 'published'})}>{gettext('Publish')}</Button> : null}
          {doc && doc.status === 'published' ? <Button disabled={busy} onClick={() => save({status: 'retired'})}>{gettext('Retire')}</Button> : null}
          {doc ? <Button disabled={busy} onClick={remove}>{gettext('Delete runbook')}</Button> : null}
        </Box>
      </Box>
      {doc ? <p style={{margin: 0}}>{`${doc.title}: ${doc.status}, ${gettext('version')} ${doc.version}`}{refs.length ? ` · ${gettext('names')} ${refs.map((r) => `${r.kind}:${r.name}`).join(', ')}` : ''}</p> : null}
      {doc && doc.status === 'published' ? (
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end'}} role="group" aria-label={gettext('Link the runbook')}>
          <Select label={gettext('Link to')} value={link.target_kind} options={TARGETS.map((t) => ({value: t, label: t}))} onChange={(v) => setLink({...link, target_kind: v})} />
          <TextField label={gettext('Link target')} value={link.target} onChange={(e) => setLink({...link, target: e.target.value})} />
          <Button disabled={busy || !link.target.trim()} onClick={doLink}>{gettext('Link runbook')}</Button>
        </Box>) : null}
      {note ? <div role="status">{note}</div> : null}
      <SharePanel client={client} kind="runbook" label={gettext('Share my runbooks')} />
    </Box>
  );
}
RunbookDocsPanel.propTypes = {client: PropTypes.object.isRequired};
