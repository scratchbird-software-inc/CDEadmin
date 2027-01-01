/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Move data: import (DD-IO-01, DD-IO-05) and export (DD-IO-02), switched by chips (DD-D18); Import (docs/DATA_DEVELOPER.md DD-IO-01, DD-IO-05, DD-D18): choose a file and a table, check the mapping, read what a run would write and what it would reject, then write.
// Every conversion, refusal and outcome is the host's; this panel sends the file, shows the answer and never retries a run.

import {useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import ResumableTransfer from './ResumableTransfer';

const SUPPORTED = /postgres|sqlite|duckdb|mysql|mariadb|firebird/i;
const FORMATS = {csv: 'csv', tsv: 'tsv', tab: 'tsv', json: 'json', xlsx: 'xlsx', ods: 'ods'};
const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');

const toBase64 = (buffer) => {
  let text = '';
  const bytes = new Uint8Array(buffer);
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
};

function ImportPane({client, connections = []}) {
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
    <Box data-testid="import-pane" role="group" aria-label={gettext('Import a file')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}}>
      <p style={{margin: 0}}>{gettext('Import a file into an existing table. Studio reads the file, matches its columns to the table, converts every value to the column\'s type and shows what a run would write and what it would reject. Nothing is written until you run it. Rows are added; existing rows are never changed.')}</p>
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

ImportPane.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array};

const EXPORT_FORMATS = [['csv', 'CSV'], ['tsv', 'TSV'], ['json', 'JSON'], ['xlsx', 'XLSX'], ['ods', 'ODS'], ['sql', 'SQL']];
const ONE_TABLE = ['csv', 'tsv', 'json', 'xlsx'];

export function save(answer) {
  const bytes = Uint8Array.from(atob(answer.content), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], {type: answer.mime}));
  const link = document.createElement('a');
  link.href = url;
  link.download = answer.filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function ExportPane({client, connections = [], download = save}) {
  const usable = useMemo(() => connections.filter((c) => SUPPORTED.test(String(c.engine || ''))), [connections]);
  const [connection, setConnection] = useState('');
  const [found, setFound] = useState(null);
  const [picked, setPicked] = useState([]);
  const [format, setFormat] = useState('csv');
  const [structure, setStructure] = useState(false);
  const [limit, setLimit] = useState('100000');
  const [result, setResult] = useState(null);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);
  const chosen = usable.find((c) => String(c.id) === connection);
  const side = chosen ? {sid: chosen.serverId, database_target_id: chosen.databaseTargetId || null} : null;
  const run = async (action) => {
    setBusy(true);
    setProblem(null);
    try { await action(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); }
  };
  const toggle = (name, on) => setPicked(on ? [...picked, name] : picked.filter((n) => n !== name));
  return (
    <Box data-testid="export-pane" role="group" aria-label={gettext('Export tables')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}}>
      <p style={{margin: 0}}>{gettext('Export the rows of tables to a file. The rows are read on one read-only connection, up to the row limit, and the file says when it stopped there. CSV, TSV and ODS hold the data exactly as it is: a cell that starts with = + - or @ is not changed, so opening such a file in a spreadsheet is your risk. The results of a query are exported from the SQL editor.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Database')} value={connection} options={[{value: '', label: usable.length ? gettext('Choose a connected database') : gettext('No database is connected')}, ...usable.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))]}
          onChange={(v) => { setConnection(v); setFound(null); setPicked([]); setResult(null); }} />
        <Button disabled={!chosen || busy} onClick={() => run(async () => { setFound(await client.tables(side)); setPicked([]); })}>{gettext('List the tables')}</Button>
      </Box>
      {found ? (
        <>
          <div role="group" aria-label={gettext('Tables')}>
            {found.tables.length ? found.tables.map((t) => <Checkbox key={t.table} label={`${t.table} (${t.columns.length} ${gettext('columns')})`} checked={picked.includes(t.table)} onChange={(c) => toggle(t.table, Boolean(c))} />) : <div>{gettext('The database has no tables.')}</div>}
          </div>
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <Select label={gettext('Export as')} value={format} options={EXPORT_FORMATS.map(([value, label]) => ({value, label}))} onChange={(v) => { setFormat(v); setResult(null); }} />
            <TextField label={gettext('Row limit per table')} value={limit} onChange={(e) => setLimit(e.target.value)} />
            {format === 'sql' ? <Checkbox label={gettext('Include each table\'s definition')} checked={structure} onChange={(c) => setStructure(Boolean(c))} /> : null}
            <Button intent="primary" disabled={busy || !picked.length || !found.can_export || (ONE_TABLE.includes(format) && picked.length > 1)}
              onClick={() => run(async () => { const answer = await client.exportTables({side, tables: picked.map((table) => ({table})), format, max_rows: Number(limit), structure}); setResult(answer); download(answer); })}>{gettext('Export')}</Button>
          </Box>
          {ONE_TABLE.includes(format) && picked.length > 1 ? <div>{gettext('This format holds one table. Choose one table, or use ODS or SQL.')}</div> : null}
          {!found.can_export ? <div>{gettext('Exporting needs the permission to export tables.')}</div> : null}
        </>) : null}
      {result ? (
        <section aria-label={gettext('Exported')} role="status">
          {`${result.filename}: ${result.rows} ${gettext('row(s)')}, ${result.bytes} ${gettext('bytes')}.`}
          {result.note ? <div>{result.note}</div> : null}
        </section>) : null}
    </Box>
  );
}
ExportPane.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array, download: PropTypes.func};

const sideOf = (c) => ({sid: c.serverId, database_target_id: c.databaseTargetId || null});

function TransferPane({client, connections = []}) {
  const usable = useMemo(() => connections.filter((c) => SUPPORTED.test(String(c.engine || ''))), [connections]);
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [found, setFound] = useState(null);
  const [picked, setPicked] = useState([]);
  const [append, setAppend] = useState(false);
  const [types, setTypes] = useState({});
  const [view, setView] = useState(null);
  const [typed, setTyped] = useState('');
  const [result, setResult] = useState(null);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);
  const source = usable.find((c) => String(c.id) === from);
  const target = usable.find((c) => String(c.id) === to);
  const label = target ? (target.label || target.name || '') : '';
  const request = (extra = {}) => ({source: sideOf(source), target: sideOf(target), tables: picked, append, types, ...extra});
  const run = async (action) => {
    setBusy(true);
    setProblem(null);
    try { await action(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); }
  };
  const options = [{value: '', label: usable.length ? gettext('Choose a connected database') : gettext('No database is connected')}, ...usable.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))];
  const reset = () => { setView(null); setResult(null); };
  return (
    <Box data-testid="transfer-pane" role="group" aria-label={gettext('Transfer tables')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}}>
      <p style={{margin: 0}}>{gettext('Copy tables and their rows from one connected database to another, including another kind of database. Each table is created in the target, or added to if you allow it. Studio shows every type it will use, lists the conversions that lose something and lets you change a type before anything is written. Keys, constraints, indexes, defaults, triggers, views and routines are not carried.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('From database')} value={from} options={options} onChange={(v) => { setFrom(v); setFound(null); setPicked([]); reset(); }} />
        <Select label={gettext('To database')} value={to} options={options} onChange={(v) => { setTo(v); reset(); }} />
        <Button disabled={!source || busy} onClick={() => run(async () => { setFound(await client.tables(sideOf(source))); setPicked([]); reset(); })}>{gettext('List the source tables')}</Button>
      </Box>
      {found ? (
        <>
          <div role="group" aria-label={gettext('Tables')}>
            {found.tables.map((t) => <Checkbox key={t.table} label={`${t.table} (${t.columns.length} ${gettext('columns')})`} checked={picked.includes(t.table)} onChange={(c) => { setPicked(c ? [...picked, t.table] : picked.filter((n) => n !== t.table)); reset(); }} />)}
          </div>
          <Checkbox label={gettext('Add to a table that already exists in the target')} checked={append} onChange={(c) => { setAppend(Boolean(c)); reset(); }} />
          <Button intent="primary" disabled={busy || !source || !target || !picked.length} onClick={() => run(async () => setView(await client.transferPlan(request())))}>{gettext('Plan the transfer')}</Button>
        </>) : null}
      {view ? (
        <section aria-label={gettext('Transfer plan')}>
          <p role="status">{`${view.rows} ${gettext('row(s) from')} ${view.tables.length} ${gettext('table(s)')}. ${view.atomic ? gettext('Written in one transaction.') : gettext('This target cannot roll back a table definition: if the transfer fails, Studio drops the tables it created.')}`}</p>
          {view.tables.map((t) => (
            <div key={t.table} role="group" aria-label={t.table}>
              <strong>{`${t.table}: ${t.mode === 'create' ? gettext('created') : gettext('added to')}`}</strong>
              {t.columns.map((c) => (
                <div key={c.name}>
                  {t.mode === 'create'
                    ? <TextField label={`${t.table}.${c.name} (${c.source_type})`} value={types[`${t.table}.${c.name}`] ?? c.type ?? ''} onChange={(e) => setTypes({...types, [`${t.table}.${c.name}`]: e.target.value})} />
                    : <span>{`${c.name}: ${c.source_type} → ${c.type}`}</span>}
                </div>))}
            </div>))}
          {view.lossy.length ? <div aria-label={gettext('Lossy conversions')}><strong>{gettext('These conversions lose something')}</strong><ul>{view.lossy.map((l) => <li key={l.column}>{`${l.column}: ${l.source_type} → ${l.type}. ${l.reason}`}</li>)}</ul></div> : null}
          {view.needs_type.length ? <div role="alert">{`${gettext('Choose a type for')} ${view.needs_type.join(', ')}.`}</div> : null}
          <div>{`${gettext('Not carried')}: ${view.not_carried.join(', ')}.`}</div>
          <Button disabled={busy} onClick={() => run(async () => setView(await client.transferPlan(request())))}>{gettext('Plan again with these types')}</Button>
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label={gettext('Type the name of the target database to confirm')} value={typed} onChange={(e) => setTyped(e.target.value)} />
            <Button intent="danger" disabled={busy || !typed || !view.can_run || !view.can_transfer} onClick={() => run(async () => setResult(await client.transferRun(request({label, typed}))))}>{gettext('Transfer')}</Button>
          </Box>
          {!view.can_transfer ? <div>{gettext('Transferring needs the permission to transfer tables.')}</div> : null}
          <ResumableTransfer client={client} tables={view.tables} request={request} label={label} typed={typed} canTransfer={Boolean(view.can_transfer)} />
          {view.rows > view.limit ? <div>{`${gettext('A transfer is limited to')} ${view.limit} ${gettext('rows.')}`}</div> : null}
        </section>) : null}
      {result ? (
        <section aria-label={gettext('Result')} role="status">
          <strong>{{ok: gettext('Transferred'), failed: gettext('Failed'), unknown: gettext('Outcome unknown')}[result.outcome]}</strong>: {result.note}
          {result.tables.map((t) => <div key={t.table}>{`${t.table}: ${t.rows} ${gettext('row(s)')}`}</div>)}
          {result.error && result.error.message ? <div>{result.error.message}</div> : null}
        </section>) : null}
    </Box>
  );
}
TransferPane.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array};

export default function MoveDataPanel({client, connections = [], download}) {
  const [mode, setMode] = useState('import');
  return (
    <Box data-testid="move-data-panel" sx={{display: 'flex', flexDirection: 'column'}}>
      <Box role="tablist" aria-label={gettext('Move data')} sx={{display: 'flex', gap: '6px', padding: '6px 8px'}}>
        <Button role="tab" aria-selected={mode === 'import'} intent={mode === 'import' ? 'primary' : 'neutral'} onClick={() => setMode('import')}>{gettext('Import')}</Button>
        <Button role="tab" aria-selected={mode === 'export'} intent={mode === 'export' ? 'primary' : 'neutral'} onClick={() => setMode('export')}>{gettext('Export')}</Button>
        <Button role="tab" aria-selected={mode === 'transfer'} intent={mode === 'transfer' ? 'primary' : 'neutral'} onClick={() => setMode('transfer')}>{gettext('Transfer')}</Button>
      </Box>
      {mode === 'import' ? <ImportPane client={client} connections={connections} /> : mode === 'export' ? <ExportPane client={client} connections={connections} download={download} /> : <TransferPane client={client} connections={connections} />}
    </Box>
  );
}
MoveDataPanel.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array, download: PropTypes.func};
