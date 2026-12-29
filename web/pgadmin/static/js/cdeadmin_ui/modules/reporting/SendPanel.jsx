/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Sending a report (docs/REPORTING.md section 8, RP-D7, RP-D12, RP-D15, RP-D31): choose how and to whom, review exactly what would happen (files, recipients, blocked
// recipients with the reason, sensitive parts), then send what was reviewed. Nothing leaves until the person confirms the review; a send is never repeated by itself, and
// an outcome that could not be confirmed is shown with a Confirm choice. When outward delivery is off the panel says so and offers nothing to send.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {CommandBinder} from './reportCommands';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import {reportError} from './reportClient';
import {SEND_OUTCOME_WORDS, splitAddresses} from './reportModel';

const formatWords = () => ({pdf: 'PDF', docx: gettext('Word (DOCX)'), odt: gettext('OpenDocument (ODT)'), md: gettext('Markdown'), html: gettext('HTML (the mail body)'), xlsx: gettext('Spreadsheet (XLSX)'), csv: gettext('Tables (CSV in a zip)')});
const newKey = () => `send-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

export default function SendPanel({client, report}) {
  const [options, setOptions] = useState(null);
  const [log, setLog] = useState([]);
  const [channel, setChannel] = useState('email');
  const [formats, setFormats] = useState(['pdf']);
  const [to, setTo] = useState('');
  const [cc, setCc] = useState('');
  const [bcc, setBcc] = useState('');
  const [groups, setGroups] = useState('');
  const [folder, setFolder] = useState('');
  const [subject, setSubject] = useState('');
  const [message, setMessageText] = useState('');
  const [includeSensitive, setIncludeSensitive] = useState(false);
  const [confirmSensitive, setConfirmSensitive] = useState(false);
  const [review, setReview] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(newKey);

  const refresh = useCallback(async () => {
    try {
      const [delivery, sends] = await Promise.all([client.delivery(), client.sends(report.id)]);
      setOptions(delivery); setLog(sends.items);
    } catch (e) { setError(reportError(e).message); }
  }, [client, report.id]);
  useEffect(() => { refresh(); }, [refresh]);

  const request = () => ({
    channel, formats, include_sensitive: includeSensitive, confirm_sensitive: includeSensitive && confirmSensitive, subject, body: message,
    to: splitAddresses(to), cc: splitAddresses(cc), bcc: splitAddresses(bcc), groups: splitAddresses(groups), folder,
    profile_id: options?.email?.profiles?.[0]?.profile_id || '',
  });
  const change = (setter) => (event) => { setter(event.target.value); setReview(null); };
  const guard = async (work) => {
    setBusy(true); setError(null);
    try { await work(); } catch (e) { setError(reportError(e).message); } finally { setBusy(false); }
  };
  const doReview = () => guard(async () => setReview(await client.sendPreview(report.id, request())));
  const doSend = () => guard(async () => {
    await client.send(report.id, {...request(), digest: review.digest, request_key: key});
    setReview(null); setKey(newKey()); await refresh();
  });
  const confirm = (id, delivered) => guard(async () => { await client.confirmSend(id, delivered); await refresh(); });
  const toggleFormat = (f) => { setFormats((now) => (now.includes(f) ? now.filter((x) => x !== f) : [...now, f])); setReview(null); };

  if (!options) return <Box component="section" aria-label={gettext('Send')}><strong>{gettext('Send')}</strong>{error ? <div role="alert">{error}</div> : null}</Box>;
  const channelOptions = [{value: 'email', label: gettext('E-mail')}, {value: 'folder', label: gettext('Save to a folder')}];
  const FORMAT_WORDS = formatWords();
  const channelState = options[channel];
  return (
    <Box component="section" aria-label={gettext('Send')} sx={{borderTop: '1px solid #9ca3af', paddingTop: 1}}>
      <CommandBinder commands={{'report.sendPreview': busy ? null : doReview, 'report.send': review && !busy ? doSend : null,
        'report.send.folder': () => { setChannel('folder'); setReview(null); },
        'report.send.recipients': () => { setChannel('email'); setReview(null); },
        'report.send.sensitive': () => { setIncludeSensitive((v) => !v); setReview(null); }}} />
      <Stack sx={{gap: 1}}>
        <strong>{gettext('Send')}</strong>
        <div>{gettext('A report is sent only when you choose to.')} {report.status === 'APPROVED' || report.status === 'DRAFT' ? '' : gettext('Mark it as a draft first (or approve it) to send it.')}</div>
        <Select label={gettext('How')} value={channel} options={channelOptions} onChange={(v) => { setChannel(v); setReview(null); }} />
        {channelState && !channelState.enabled ? <div role="status">{channelState.reason}</div> : null}
        <fieldset style={{border: 0, padding: 0}}>
          <legend>{gettext('Formats')}</legend>
          {Object.keys(FORMAT_WORDS).map((f) => <Checkbox key={f} label={FORMAT_WORDS[f]} checked={formats.includes(f)} onChange={() => toggleFormat(f)} />)}
        </fieldset>
        {channel === 'email' ? (
          <Stack sx={{gap: 1}}>
            <TextField label={gettext('To')} value={to} onChange={change(setTo)} helperText={gettext('Separate addresses with commas or spaces. Only approved addresses and domains are accepted.')} />
            <TextField label={gettext('Cc')} value={cc} onChange={change(setCc)} />
            <TextField label={gettext('Bcc')} value={bcc} onChange={change(setBcc)} />
            <TextField label={gettext('Recipient groups')} value={groups} onChange={change(setGroups)} helperText={options.groups.length ? `${gettext('Saved groups:')} ${options.groups.map((g) => g.name).join(', ')}` : gettext('No groups are saved.')} />
            <TextField label={gettext('Subject')} value={subject} onChange={change(setSubject)} />
            <TextField label={gettext('Message')} value={message} onChange={change(setMessageText)} multiline />
          </Stack>) : <TextField label={gettext('Folder (inside the report folder)')} value={folder} onChange={change(setFolder)} />}
        <Checkbox label={gettext('Include the sensitive parts')} checked={includeSensitive} onChange={(event) => { setIncludeSensitive(event.target.checked); setReview(null); }} />
        {includeSensitive ? <Checkbox label={gettext('I confirm the sensitive parts are included')} checked={confirmSensitive} onChange={(event) => { setConfirmSensitive(event.target.checked); setReview(null); }} /> : null}
        <Box sx={{display: 'flex', gap: 1}}>
          <Button disabled={busy || formats.length === 0} onClick={doReview}>{gettext('Review what would be sent')}</Button>
        </Box>
        {error ? <div role="alert">{error}</div> : null}
        {review ? (
          <Box role="group" aria-label={gettext('Send review')} sx={{border: '1px solid #6b7280', padding: 1}}>
            <Stack sx={{gap: 0.5}}>
              <strong>{review.ok ? gettext('Ready to send') : gettext('Not ready to send')}</strong>
              {review.problems.map((p) => <div key={p} role="alert">{p}</div>)}
              <div>{gettext('Subject:')} {review.subject}</div>
              <ul aria-label={gettext('Files')}>{review.files.map((f) => <li key={f.filename}>{f.filename}, {f.bytes} {gettext('bytes')}</li>)}</ul>
              {['to', 'cc', 'bcc'].map((field) => review.recipients[field].length ? (
                <div key={field}>{field.toUpperCase()}: {review.recipients[field].map((r) => (r.ok ? r.address : `${r.address} (${gettext('blocked:')} ${r.reason})`)).join('; ')}</div>) : null)}
              {review.sensitive.length ? <div>{gettext('Sensitive parts:')} {review.sensitive.length} {includeSensitive ? gettext('included') : gettext('left out')}.</div> : null}
              {review.gaps ? <div>{review.gaps} {gettext('part(s) say the data is not available.')}</div> : null}
              <Button intent="primary" disabled={busy || !review.ok} onClick={doSend}>{gettext('Send now')}</Button>
            </Stack>
          </Box>) : null}
        <strong>{gettext('Send log')}</strong>
        {log.length === 0 ? <div>{gettext('Nothing has been sent from this report.')}</div> : (
          <ul aria-label={gettext('Send log')}>
            {log.map((entry) => (
              <li key={entry.id}>
                {entry.sent_at}: {entry.channel}, {gettext('version')} {entry.report_version}: {SEND_OUTCOME_WORDS[entry.outcome] || entry.outcome}
                {entry.outcome === 'outcome_unknown' ? (
                  <span>{' '}<Button aria-label={gettext('Confirm it was delivered')} onClick={() => confirm(entry.id, true)}>{gettext('It was delivered')}</Button>
                    <Button aria-label={gettext('Confirm it was not delivered')} onClick={() => confirm(entry.id, false)}>{gettext('It was not delivered')}</Button></span>) : null}
              </li>))}
          </ul>)}
      </Stack>
    </Box>
  );
}

SendPanel.propTypes = {client: PropTypes.object.isRequired, report: PropTypes.object.isRequired};
