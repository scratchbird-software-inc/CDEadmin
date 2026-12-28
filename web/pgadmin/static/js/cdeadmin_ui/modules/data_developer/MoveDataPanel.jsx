/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Move data, import (docs/DATA_DEVELOPER.md DD-IO-01, DD-IO-05, DD-D18): choose a file and a table, check the mapping, read what a run would write and what it would reject, then write.
// Every conversion, refusal and outcome is the host's; this panel sends the file, shows the answer and never retries a run.

import {useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';

const SUPPORTED = /postgres|sqlite|duckdb|mysql|mariadb|firebird/i;
const FORMATS = {csv: 'csv', tsv: 'tsv', tab: 'tsv', json: 'json', xlsx: 'xlsx', ods: 'ods'};
const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');

const toBase64 = (buffer) => {
  let text = '';
  const bytes = new Uint8Array(buffer);
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
};

export default function MoveDataPanel({client, connections = []}) {
  const usable = useMemo(() => connections.filter((c) => SUPPORTED.test(String(c.engine || ''))), [connections]);
  const [connection, setConnection] = useState('');
  const [table, setTable] = useState('');
  const [file, setFile] = useState(null);
  const [format, setFormat] = useState('');
  const [sheet, setSheet] = useState('');
  const [mapping, setMapping] = useState(null);
  const [emptyNull, setEmptyNull] = useState(false);
  const [skip, setSkip] = useState(false);
  const [typed, setTyped] = useState('');
  const [shown, setShown] = useState(null);
  const [result, setResult] = useState(null);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);
  const input = useRef(null);
  const chosen = usable.find((c) => String(c.id) === connection);
  const label = chosen ? (chosen.label || chosen.name || '') : '';
  const body = (extra = {}) => ({side: {sid: chosen.serverId, database_target_id: chosen.databaseTargetId || null}, table, format, content: file.content, sheet: sheet || undefined,
    mapping: mapping || undefined, empty_text_null: emptyNull, ...extra});
  const run = async (action) => {
    setBusy(true);
    setProblem(null);
    try { await action(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); }
  };
  const pick = async (event) => {
    const picked = event.target.files && event.target.files[0];
    if (!picked) return;
    const found = FORMATS[(picked.name.split('.').pop() || '').toLowerCase()] || '';
    setFile({name: picked.name, content: toBase64(await picked.arrayBuffer())});
    setFormat(found);
    setShown(null);
    setResult(null);
    setMapping(null);
    setSheet('');
  };
  const ready = chosen && table.trim() && file && format;
  const look = () => run(async () => {
    const answer = await client.preview(body({table: table.trim()}));
    setShown(answer);
    setMapping(answer.mapping);
    if (answer.sheets && !sheet) setSheet(answer.sheets[0] || '');
  });

  return (
    <Box data-testid="move-data-panel" role="group" aria-label={gettext('Import a file')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}}>
      <p style={{margin: 0}}>{gettext('Import a file into an existing table. Robin reads the file, matches its columns to the table, converts every value to the column\'s type and shows what a run would write and what it would reject. Nothing is written until you run it. Rows are added; existing rows are never changed.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Database')} value={connection} options={[{value: '', label: usable.length ? gettext('Choose a connected database') : gettext('No database is connected')}, ...usable.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))]} onChange={(v) => { setConnection(v); setShown(null); }} />
        <TextField label={gettext('Table')} value={table} onChange={(e) => { setTable(e.target.value); setShown(null); }} />
        <Button onClick={() => input.current && input.current.click()}>{gettext('Choose a file')}</Button>
        <input ref={input} hidden type="file" aria-label={gettext('File to import')} accept=".csv,.tsv,.json,.xlsx,.ods" onChange={pick} />
        {file ? <Select label={gettext('Format')} value={format} options={[{value: '', label: gettext('Choose the format')}, ...Object.values(FORMATS).filter((v, i, a) => a.indexOf(v) === i).map((f) => ({value: f, label: f.toUpperCase()}))]} onChange={(v) => { setFormat(v); setShown(null); }} /> : null}
        {shown && shown.sheets ? <Select label={gettext('Sheet')} value={sheet} options={shown.sheets.map((s) => ({value: s, label: s}))} onChange={(v) => { setSheet(v); setShown(null); }} /> : null}
      </Box>
      {file ? <div>{`${gettext('File')}: ${file.name}`}</div> : null}
      <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap'}}>
        <Checkbox label={gettext('Treat an empty text cell as null')} checked={emptyNull} onChange={(c) => { setEmptyNull(Boolean(c)); setShown(null); }} />
        <Button intent="primary" disabled={!ready || busy} onClick={look}>{gettext('Read and preview')}</Button>
      </Box>
      {shown ? (
        <section aria-label={gettext('Preview')}>
          <h4 style={{margin: '4px 0'}}>{gettext('Column mapping')}</h4>
          {shown.columns.map((c) => (
            <Select key={c.name} label={`${c.name} (${c.type}${c.nullable ? '' : `, ${gettext('required')}`})`} value={(mapping || {})[c.name] || ''}
              options={[{value: '', label: gettext('Not imported')}, ...shown.file_columns.map((f) => ({value: f, label: f}))]} onChange={(v) => { setMapping({...mapping, [c.name]: v || null}); }} />))}
          <Button disabled={busy} onClick={look}>{gettext('Preview again with this mapping')}</Button>
          <p role="status">{`${shown.will_write} ${gettext('of')} ${shown.file_rows} ${gettext('row(s) would be written.')} ${shown.rejected_count} ${gettext('would be rejected.')}`}</p>
          {shown.notes.map((n) => <div key={n}>{n}</div>)}
          {shown.sample.rows.length ? (
            <table aria-label={gettext('First rows to be written')}><thead><tr>{shown.sample.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{shown.sample.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v === null ? '∅' : v}</td>)}</tr>)}</tbody></table>) : null}
          {shown.rejected_count ? (
            <div aria-label={gettext('Rejected rows')}>
              <strong>{gettext('Rejected')}</strong>
              <ul>{shown.rejected.map((r, i) => <li key={i}>{`${gettext('Row')} ${r.row}, ${r.column}: ${r.reason}`}</li>)}</ul>
            </div>) : null}
          <Checkbox label={gettext('Skip the rejected rows and write the rest')} checked={skip} onChange={(c) => setSkip(Boolean(c))} />
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label={gettext('Type the name of the database to confirm')} value={typed} onChange={(e) => setTyped(e.target.value)} />
            <Button intent="danger" disabled={busy || !typed || !shown.will_write || (shown.rejected_count > 0 && !skip)}
              onClick={() => run(async () => setResult(await client.run(body({table: table.trim(), mapping, on_error: skip ? 'skip' : 'stop', label, typed}))))}>{gettext('Write the rows')}</Button>
          </Box>
        </section>) : null}
      {result ? (
        <section aria-label={gettext('Result')} role="status">
          <strong>{{ok: gettext('Imported'), failed: gettext('Failed'), unknown: gettext('Outcome unknown')}[result.outcome]}</strong>: {result.note}
          {result.outcome === 'ok' ? <div>{`${result.written} ${gettext('row(s) written')}, ${result.skipped} ${gettext('skipped')}.`}</div> : null}
          {result.error && result.error.message ? <div>{result.error.message}</div> : null}
        </section>) : null}
    </Box>
  );
}

MoveDataPanel.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array};
