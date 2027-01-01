/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// A generated report (docs/REPORTING.md RP-RPT, RP-D9, RP-D10, RP-D11, RP-D18): the parts in order, each marked Generated, Edited by you or Written by you (a bar, an
// outline and the word, so colour is never the only sign), edited in place; regenerate the whole report or one part, with an edit kept or put to the person when the
// new text differs; review and sign-off; downloads; sending. The host keeps every rule: this shows its answer and sends the person's choice, with the revision read.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {CommandBinder} from './reportCommands';
import {reportSelection, useReportSelection} from './reportSelection';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextArea, TextField} from '../../primitives/Field';
import SendPanel from './SendPanel';
import SignOffPanel from './SignOffPanel';
import {EDITABLE, MARKS, REPORT_STATUS_WORDS, canEdit, editContent, nextStatuses, partMark, partText, runsText} from './reportModel';
import {reportError} from './reportClient';

const BAR = {generated: '#6b7280', edited: '#b45309', written: '#1d4ed8'};

function PartTable({data}) {
  return (
    <table aria-label={data.caption || gettext('Table')} style={{borderCollapse: 'collapse', width: '100%'}}>
      <thead><tr>{data.columns.map((c) => <th key={c} scope="col" style={{textAlign: 'left'}}>{c}</th>)}</tr></thead>
      <tbody>{data.rows.slice(0, 50).map((row, i) => <tr key={i}>{row.map((v, k) => <td key={k}>{String(v)}</td>)}</tr>)}</tbody>
    </table>
  );
}
PartTable.propTypes = {data: PropTypes.object.isRequired};

function PartBody({part, data}) {
  if (part.kind === 'heading') return <div role="heading" aria-level={Math.min(4, (data.level || 2) + 1)}><strong>{data.text}</strong></div>;
  if (part.kind === 'paragraph') return <p style={{margin: 0}}>{runsText(data.runs)}</p>;
  if (part.kind === 'table') return <PartTable data={data} />;
  if (part.kind === 'gap') return <div role="note"><em>{data.text}</em></div>;
  if (part.kind === 'chart') return <img alt={data.alt} src={`data:image/png;base64,${data.png}`} style={{maxWidth: '100%'}} />;
  if (part.kind === 'chart_unavailable') return <div role="note"><em>{gettext('Chart unavailable:')} {data.reason}</em></div>;
  if (part.kind === 'prompt') {
    return (
      <div>
        <strong>{part.generated.label}</strong>{part.generated.needed_to_send ? ` (${gettext('needed before sending')})` : ''}
        <div><small>{part.generated.guidance}</small></div>
      </div>);
  }
  if (part.kind === 'sign_off') return <div role="note">{gettext('Sign-off block (see Sign-off below).')}</div>;
  return <div>{part.kind.replace('_', ' ')}</div>;
}
PartBody.propTypes = {part: PropTypes.object.isRequired, data: PropTypes.object.isRequired};

function Part({part, index, editable, busy, act, selected, onSelect}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState('');
  const mark = partMark(part);
  const data = (part.edited ? part.edited : part.generated) || {};
  const canEditText = editable && (EDITABLE.includes(part.kind) || part.origin === 'written');
  const start = () => { setText(partText(part)); setEditing(true); };
  const save = async () => {
    const ok = await act(part.origin === 'written' ? 'edit_written' : 'edit', {key: part.key, content: editContent(part, text)});
    if (ok) setEditing(false);
  };
  const waiting = part.kind === 'prompt' && !part.edited;
  const gap = part.kind === 'gap' || part.kind === 'chart_unavailable';
  const canReset = editable && mark === 'edited' && part.origin === 'generated' && part.kind !== 'prompt';
  const outline = part.conflict ? '2px solid #b91c1c' : waiting ? '2px dashed #b45309' : gap ? '1px dotted #6b7280' : `1px ${mark === 'generated' ? 'dotted' : 'solid'} ${BAR[mark]}`;
  return (
    <li aria-label={`${gettext('Part')} ${index + 1}, ${MARKS[mark]}`} data-mark={mark} aria-current={selected ? 'true' : undefined}
      style={{listStyle: 'none', borderLeft: `4px solid ${BAR[mark]}`, outline, background: waiting ? '#fffbeb' : gap ? '#f3f4f6' : undefined, boxShadow: selected ? '0 0 0 2px #2563eb' : 'none', padding: 8, margin: '6px 0'}}>
      {selected ? <CommandBinder commands={{
        'report.part.reset': canReset && !busy ? () => act('revert', {key: part.key}) : null,
        'report.part.answer': canEditText && !editing ? start : null,
        'report.part.up': editable && part.origin === 'written' && !busy ? () => act('move', {key: part.key, delta: -1}) : null}} /> : null}
      <Box sx={{display: 'flex', gap: 2, justifyContent: 'space-between', flexWrap: 'wrap', cursor: 'pointer'}} onClick={() => onSelect(part.key)}>
        <small>{MARKS[mark]}{part.sensitive ? ` · ${gettext('Sensitive')}` : ''}{part.source ? ` · ${gettext('Source:')} ${part.source}` : ''}{part.as_of ? ` · ${gettext('as of')} ${part.as_of}` : ''}</small>
        <span>
          {canEditText && !editing ? <Button aria-label={`${gettext('Edit part')} ${index + 1}`} onClick={start}>{part.kind === 'prompt' ? gettext('Answer') : gettext('Edit')}</Button> : null}
          {editable && mark === 'edited' && part.origin === 'generated' && part.kind !== 'prompt' ? <Button aria-label={`${gettext('Put part')} ${index + 1} ${gettext('back as generated')}`} disabled={busy} onClick={() => act('revert', {key: part.key})}>{gettext('Put back')}</Button> : null}
          {editable && part.origin === 'generated' && part.block_id ? <Button aria-label={`${gettext('Refresh part')} ${index + 1}`} disabled={busy} onClick={() => act('refresh', {key: part.key})}>{gettext('Refresh this part')}</Button> : null}
          {editable && part.origin === 'written' ? (
            <>
              <Button aria-label={`${gettext('Move part')} ${index + 1} ${gettext('up')}`} disabled={busy} onClick={() => act('move', {key: part.key, delta: -1})}>{gettext('Up')}</Button>
              <Button aria-label={`${gettext('Move part')} ${index + 1} ${gettext('down')}`} disabled={busy} onClick={() => act('move', {key: part.key, delta: 1})}>{gettext('Down')}</Button>
              <Button aria-label={`${gettext('Remove part')} ${index + 1}`} disabled={busy} onClick={() => act('remove', {key: part.key})}>{gettext('Remove')}</Button>
            </>) : null}
        </span>
      </Box>
      {editing ? (
        <Stack sx={{gap: 1}}>
          <TextArea label={`${gettext('Text of part')} ${index + 1}`} value={text} rows={part.kind === 'heading' ? 1 : 5} onChange={(event) => setText(event.target.value)} />
          <Box sx={{display: 'flex', gap: 1}}>
            <Button intent="primary" onClick={save} disabled={busy}>{gettext('Save text')}</Button>
            <Button onClick={() => setEditing(false)}>{gettext('Cancel')}</Button>
          </Box>
        </Stack>
      ) : (
        <>
          {part.origin === 'written' ? <div>{part.kind === 'heading' ? <strong>{data.text}</strong> : <p style={{margin: 0}}>{runsText(data.runs)}</p>}</div> : <PartBody part={part} data={data} />}
          {part.kind === 'prompt' && part.edited ? <p style={{margin: '4px 0 0', whiteSpace: 'pre-wrap'}}>{part.edited.text || <em>{gettext('No answer yet.')}</em>}</p> : null}
          {part.kind === 'prompt' && !part.edited ? <div role="status"><em>{gettext('No answer yet.')}</em></div> : null}
        </>)}
      {part.conflict ? (
        <Box role="group" aria-label={`${gettext('Conflict in part')} ${index + 1}`} sx={{marginTop: 1}}>
          <strong>{gettext('Your edit and the new text differ.')}</strong>
          <div>{gettext('Yours:')} {part.kind === 'paragraph' ? runsText(part.conflict.mine.runs) : part.conflict.mine.text}</div>
          <div>{gettext('New:')} {part.kind === 'paragraph' ? runsText(part.conflict.new.runs) : part.conflict.new.text}</div>
          <Box sx={{display: 'flex', gap: 1}}>
            {[['keep_mine', gettext('Keep mine')], ['take_new', gettext('Take the new text')], ['show_both', gettext('Show both')]].map(([choice, label]) => (
              <Button key={choice} disabled={busy} onClick={() => act('resolve', {key: part.key, choice})}>{label}</Button>))}
          </Box>
        </Box>) : null}
    </li>
  );
}
Part.propTypes = {part: PropTypes.object.isRequired, index: PropTypes.number.isRequired, editable: PropTypes.bool, busy: PropTypes.bool, act: PropTypes.func.isRequired, selected: PropTypes.bool, onSelect: PropTypes.func.isRequired};

export default function ReportEditor({client, reportId, onChanged, onClose}) {
  const [report, setReport] = useState(null);
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState('');
  const [adding, setAdding] = useState('');
  const selection = useReportSelection();

  const load = useCallback(async () => {
    try {
      const next = await client.report(reportId);
      setReport(next); setName(next.name); setMessage(null);
    } catch (error) { setMessage(reportError(error).message); }
  }, [client, reportId]);
  useEffect(() => { load(); }, [load]);

  const run = useCallback(async (work) => {
    setBusy(true); setMessage(null);
    try {
      const next = await work();
      if (next && next.parts) { setReport(next); setName(next.name); }
      onChanged && onChanged();
      return true;
    } catch (error) {
      setMessage(reportError(error).message);
      return false;
    } finally { setBusy(false); }
  }, [onChanged]);

  if (!report) return <Box sx={{padding: 2}} data-testid="report-editor">{message ? <div role="alert">{message}</div> : gettext('Loading the report…')}</Box>;

  const editable = canEdit(report);
  const act = (action, fields) => {
    if (action === 'refresh') return run(() => client.regenerate(report.id, report.revision, [fields.key]));
    return run(() => client.editPart(report.id, report.revision, action, fields));
  };
  const lastKey = report.parts.length ? report.parts[report.parts.length - 1].key : null;
  const add = (kind) => run(async () => { const next = await client.editPart(report.id, report.revision, 'add', {after: lastKey, kind, content: kind === 'heading' ? {text: gettext('New heading'), level: 2} : {runs: [{text: gettext('New paragraph')}]}}); setAdding(''); return next; });

  return (
    <Box sx={{padding: 2}} data-testid="report-editor">
      <CommandBinder commands={{
        'report.regenerate': editable && !busy ? () => run(() => client.regenerate(report.id, report.revision)) : null,
        'report.addText': editable && !busy ? () => add('paragraph') : null,
        'report.review': !busy && nextStatuses(report).some(([to]) => to === 'PENDING') ? () => run(() => client.setReportStatus(report.id, report.revision, 'PENDING')) : null,
        ...Object.fromEntries(['pdf', 'docx', 'odt', 'md', 'html'].map((f) => [`report.export.${f}`, () => window.location.assign(client.downloadUrl(report.id, f))]))}} />
      <Stack sx={{gap: 1.5}}>
        <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Report name')} value={name} disabled={!editable} onChange={(event) => setName(event.target.value)} />
          <Button disabled={!editable || busy || name.trim() === report.name || !name.trim()} onClick={() => run(() => client.renameReport(report.id, report.revision, name.trim()))}>{gettext('Rename')}</Button>
          <Button onClick={onClose}>{gettext('All reports')}</Button>
        </Box>
        <div aria-label={gettext('Report status')} role="status">
          {REPORT_STATUS_WORDS[report.status]} · {gettext('version')} {report.version} · {gettext('revision')} {report.revision} · {gettext('data as of')} {report.as_of}
          {report.mixed ? ` · ${gettext('Part generated, part edited')}` : ''}
        </div>
        <Box role="group" aria-label={gettext('Key to the marks')} sx={{display: 'flex', gap: 2, flexWrap: 'wrap', fontSize: '0.8rem'}}>
          <span><span aria-hidden="true" style={{borderLeft: `4px solid ${BAR.generated}`, paddingLeft: 4}} />{gettext('Generated by Studio')}</span>
          <span><span aria-hidden="true" style={{borderLeft: `4px solid ${BAR.edited}`, paddingLeft: 4}} />{gettext('Written or edited by you')}</span>
          <span><span aria-hidden="true" style={{border: '1px dashed #b45309', background: '#fffbeb', padding: '0 6px', marginRight: 4}} />{gettext('Waiting for you to write')}</span>
          <span><span aria-hidden="true" style={{border: '1px dotted #6b7280', background: '#f3f4f6', padding: '0 6px', marginRight: 4}} />{gettext('Gap: not available')}</span>
        </Box>
        {report.status === 'APPROVED' ? <div role="note">{gettext('This report is approved. Editing it starts the next version as work in progress and clears the approvals.')}</div> : null}
        {report.status === 'PENDING' ? <div role="note">{gettext('This report is waiting for sign-off and is not edited. An approver can ask for changes.')}</div> : null}
        {report.conflicts ? <div role="alert">{report.conflicts} {gettext('part(s) have a conflict between your edit and the new text. Choose for each below.')}</div> : null}
        {report.unfilled_prompts ? <div role="status">{report.unfilled_prompts} {gettext('prompted field(s) needed before sending are still empty.')}</div> : null}
        {message ? <div role="alert">{message}</div> : null}
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
          {editable ? <Button disabled={busy} onClick={() => run(() => client.regenerate(report.id, report.revision))}>{gettext('Regenerate from current data')}</Button> : null}
          {nextStatuses(report).map(([to, label]) => <Button key={to} disabled={busy} onClick={() => run(() => client.setReportStatus(report.id, report.revision, to))}>{label}</Button>)}
          {['pdf', 'docx', 'odt', 'md', 'html', 'xlsx', 'csv'].map((f) => <a key={f} href={client.downloadUrl(report.id, f)} download>{`${gettext('Download')} ${f.toUpperCase()}`}</a>)}
        </Box>
        <ol aria-label={gettext('Report parts')} data-testid="report-sheet" style={{margin: '0 auto', padding: '24px 32px', width: '100%', maxWidth: 794, boxSizing: 'border-box', listStyle: 'none', background: 'var(--sr-surface, #ffffff)', color: 'var(--sr-text, inherit)', border: '1px solid var(--sr-border, #9ca3af)', borderRadius: 4, boxShadow: '0 1px 6px rgba(0,0,0,0.18)'}}>
          {report.parts.map((part, i) => <Part key={part.key} part={part} index={i} editable={editable} busy={busy} act={act} selected={selection.partKey === part.key} onSelect={(key) => reportSelection.set({partKey: key})} />)}
        </ol>
        {editable ? (
          <Box sx={{display: 'flex', gap: 1}}>
            <Button disabled={busy} onClick={() => add('paragraph')}>{gettext('Add a paragraph')}</Button>
            <Button disabled={busy} onClick={() => add('heading')}>{gettext('Add a heading')}</Button>
            {adding}
          </Box>) : null}
        <SignOffPanel client={client} report={report} busy={busy} run={run} />
        <SendPanel client={client} report={report} reload={load} />
      </Stack>
    </Box>
  );
}

ReportEditor.propTypes = {client: PropTypes.object.isRequired, reportId: PropTypes.string.isRequired, onChanged: PropTypes.func, onClose: PropTypes.func};
