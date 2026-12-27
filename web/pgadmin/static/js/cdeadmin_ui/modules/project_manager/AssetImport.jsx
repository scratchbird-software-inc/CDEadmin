/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Import a spreadsheet into an asset type (docs/PROJECT_MANAGER.md PM-AST-04, PM-D23; docs/UI_PROJECT_MANAGER_SCREENS.md, Import assets).
// Choose a file, map each column to the name or a field, choose the key column that matches rows to assets you already have, confirm the
// date format when more than one fits, read what each row would do, then apply exactly that. The host reads the file and decides every
// outcome (work_store/asset_csv.py): a blank cell never clears a value, duplicate keys in the file are skipped and listed, the import is
// all or nothing, and an import can be undone while nothing it touched has changed.

import {useCallback, useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {Select} from '../../primitives/Choice';
import {workErrorMessage} from './workClient';
import {CommandBinder} from './pmCommands';

const FORMAT_WORDS = [['%Y', 'YYYY'], ['%m', 'MM'], ['%d', 'DD'], ['%B', 'Month'], ['%b', 'Mon']];
export const formatLabel = (format) => FORMAT_WORDS.reduce((text, [code, word]) => text.split(code).join(word), format);
const ACTIONS = {add: 'Add', update: 'Update', unchanged: 'No change', duplicate: 'Skipped: duplicate key in the file', error: 'Not imported'};
const PREVIEW_ROWS = 50;

const describeChanges = (changes) => Object.entries(changes || {}).map(([key, [from, to]]) => `${key}: ${from ?? 'unknown'} → ${to ?? 'unknown'}`).join('; ');

export default function AssetImport({client, type, onChanged}) {
  const [file, setFile] = useState(null);          // {name, csv, workbook?, sheets?, sheet?}
  const [plan, setPlan] = useState(null);
  const [mapping, setMapping] = useState(null);
  const [keyColumn, setKeyColumn] = useState('');
  const [dateFormat, setDateFormat] = useState('');
  const [result, setResult] = useState(null);
  const [batches, setBatches] = useState([]);
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadBatches = useCallback(async () => {
    if (!type) return;
    try { setBatches(await client.importBatches(type.id)); } catch (error) { setMessage({kind: 'error', text: workErrorMessage(error)}); }
  }, [client, type]);
  useEffect(() => {
    setFile(null); setPlan(null); setMapping(null); setResult(null); setMessage(null); setKeyColumn(''); setDateFormat('');
    loadBatches();
  }, [type?.id]);

  const fileInput = useRef(null);
  const guard = async (work) => {
    setBusy(true); setMessage(null);
    try { await work(); } catch (error) { setMessage({kind: 'error', text: workErrorMessage(error)}); } finally { setBusy(false); }
  };

  const preview = (csv, nextMapping, nextKey, nextFormat) => guard(async () => {
    const answer = await client.importPreview(type.id, {csv, mapping: nextMapping || undefined, keyColumn: nextKey, dateFormat: nextFormat});
    setPlan(answer);
    setMapping(answer.mapping);
    if (!nextFormat && answer.date_format) setDateFormat(answer.date_format);
  });

  const choose = async (event) => {
    const chosen = event.target.files?.[0];
    if (!chosen) return;
    setResult(null);
    if (/\.(xlsx|ods)$/i.test(chosen.name)) {                                  // a workbook: the host reads its values (never its formulas) and gives one sheet as CSV
      await guard(async () => {
        const bytes = new Uint8Array(await chosen.arrayBuffer());
        let binary = '';
        for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
        const workbook = btoa(binary);
        const book = await client.readWorkbook(workbook, null);
        setFile({name: chosen.name, csv: book.csv, workbook, sheets: book.sheets, sheet: book.sheet, formulas: book.formulas});
        setMapping(null); setKeyColumn(''); setDateFormat('');
        await preview(book.csv, null, '', '');
      });
      return;
    }
    const csv = await chosen.text();
    setFile({name: chosen.name, csv}); setMapping(null); setKeyColumn(''); setDateFormat('');
    preview(csv, null, '', '');
  };

  const chooseSheet = (sheet) => guard(async () => {
    const book = await client.readWorkbook(file.workbook, sheet);
    setFile({...file, csv: book.csv, sheet: book.sheet}); setMapping(null); setKeyColumn(''); setDateFormat('');
    await preview(book.csv, null, '', '');
  });

  const remap = (column, target) => {
    const next = {...mapping, [column]: target || null};
    setMapping(next); preview(file.csv, next, keyColumn, dateFormat);
  };
  const changeKey = (value) => { setKeyColumn(value); preview(file.csv, mapping, value, dateFormat); };
  const changeFormat = (value) => { setDateFormat(value); preview(file.csv, mapping, keyColumn, value); };

  const apply = () => guard(async () => {
    const done = await client.importApply(type.id, {csv: file.csv, mapping, keyColumn, dateFormat: plan.date_format || dateFormat, digest: plan.digest});
    setResult(done); setPlan(null); setFile(null);
    onChanged?.();
    loadBatches();
  });

  const undo = (batch) => guard(async () => {
    await client.undoImport(batch.id);
    setMessage({kind: 'info', text: 'The import was taken back.'});
    onChanged?.();
    loadBatches();
  });

  if (!type) return <Box sx={{padding: 2}}>Choose an asset type in the Work Navigator or the Assets tab first.</Box>;
  const targets = [{value: '', label: 'Not imported'}, {value: 'id', label: 'Asset ID'}, {value: 'name', label: 'Name'},
    ...type.fields.map((field) => ({value: field.key, label: field.label}))];
  const counts = plan?.counts;
  const writes = counts ? counts.add + counts.update : 0;
  const blocked = !plan || busy || plan.needs_date_format_confirmation || writes === 0;

  return (
    <Box sx={{padding: 2}} data-testid="asset-import">
      <CommandBinder commands={{
        'import.choose': () => fileInput.current?.click(), 'import.cancel': file ? () => { setPlan(null); setFile(null); } : null,
        'import.apply': !blocked ? apply : null,
      }} />
      <Stack sx={{gap: 1.5}}>
        <strong>{`Import into ${type.name}`}</strong>
        <label>
          Spreadsheet file (CSV, XLSX or ODS){' '}
          <input ref={fileInput} type="file" accept=".csv,.tsv,.txt,.xlsx,.ods,text/csv" aria-label="Choose a spreadsheet file" onChange={choose} />
        </label>
        {file?.sheets && file.sheets.length > 1 ? (
          <Select label="Sheet" value={file.sheet} options={file.sheets.map((s) => ({value: s.name, label: `${s.name} (${s.rows} rows${s.hidden ? ', hidden' : ''})`}))} onChange={chooseSheet} />) : null}
        {file?.workbook ? <div role="note">Only the values in the sheet are read. {file.formulas ? `${file.formulas} formula cell(s) were read as their last stored value, never calculated.` : ''}</div> : null}
        {message ? <div role={message.kind === 'error' ? 'alert' : 'status'}>{message.text}</div> : null}

        {plan ? (
          <>
            <table aria-label="Column mapping" style={{borderCollapse: 'collapse'}}>
              <thead><tr><th scope="col">Column in the file</th><th scope="col">Goes to</th></tr></thead>
              <tbody>
                {plan.columns.map((column) => (
                  <tr key={column}>
                    <td>{column}</td>
                    <td>
                      <Select aria-label={`Maps ${column} to`} value={mapping?.[column] || ''} options={targets}
                        onChange={(value) => remap(column, value)} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <Select label="Match existing assets by" value={keyColumn} onChange={changeKey}
                options={[{value: '', label: 'Do not match: add every row'}, ...plan.columns.map((c) => ({value: c, label: c}))]} />
              {plan.date_format_candidates.length > 1 || plan.needs_date_format_confirmation ? (
                <Select label="Dates in the file are written" value={dateFormat} onChange={changeFormat} placeholder="Say which format"
                  options={plan.date_format_candidates.map((format) => ({value: format, label: formatLabel(format)}))} />
              ) : null}
            </Box>
            {plan.needs_date_format_confirmation ? (
              <div role="status">{plan.date_format_candidates.length
                ? 'More than one date format fits this file. Say which one it uses before importing.'
                : 'The dates in this file are not in a form that can be read. Not imported until they are.'}</div>) : null}

            <div role="status">
              {`${plan.row_count} rows: ${counts.add} to add, ${counts.update} to update, ${counts.unchanged} unchanged, ${counts.duplicate} duplicate keys skipped, ${counts.error} not imported. Nothing is written until you import.`}
            </div>
            <table aria-label="Import preview" style={{borderCollapse: 'collapse', width: '100%'}}>
              <thead><tr><th scope="col">Row</th><th scope="col">Name</th><th scope="col">Outcome</th><th scope="col">What changes</th></tr></thead>
              <tbody>
                {plan.rows.slice(0, PREVIEW_ROWS).map((row) => (
                  <tr key={row.row}>
                    <td>{row.row}</td><td>{row.name ?? ''}</td><td>{ACTIONS[row.action] || row.action}</td>
                    <td>{row.error || describeChanges(row.changes)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {plan.rows.length > PREVIEW_ROWS ? <div>{`${plan.rows.length - PREVIEW_ROWS} more rows are not shown here; all are imported.`}</div> : null}
            <Box sx={{display: 'flex', gap: 1}}>
              <Button intent="primary" onClick={apply} disabled={blocked}>{`Import ${writes} row${writes === 1 ? '' : 's'}`}</Button>
              <Button onClick={() => { setPlan(null); setFile(null); }}>Cancel</Button>
            </Box>
          </>
        ) : null}

        {result ? (
          <Box role="region" aria-label="Import result" sx={{border: '1px solid currentColor', padding: 1}}>
            <strong>{`Imported: ${result.added} added, ${result.updated} updated, ${result.unchanged} unchanged, ${result.skipped} skipped.`}</strong>
            {result.not_imported.length ? (
              <ul style={{margin: '4px 0'}}>
                {result.not_imported.map((row) => <li key={row.row}>{`Row ${row.row}: ${row.error || ACTIONS[row.action]}`}</li>)}
              </ul>) : null}
          </Box>
        ) : null}

        <section aria-label="Earlier imports">
          <strong>Earlier imports</strong>
          {batches.length === 0 ? <div>None yet.</div> : null}
          <ul style={{margin: '4px 0', listStyle: 'none', padding: 0}}>
            {batches.map((batch) => (
              <li key={batch.id} style={{display: 'flex', gap: 8, alignItems: 'center'}}>
                <span>{`${batch.imported_at}: ${batch.added} added, ${batch.updated} updated, ${batch.skipped} skipped`}</span>
                {batch.undone_at ? <em>taken back</em> : (
                  <Button aria-label={`Undo the import of ${batch.imported_at}`} onClick={() => undo(batch)} disabled={busy}>Undo import</Button>)}
              </li>
            ))}
          </ul>
        </section>
      </Stack>
    </Box>
  );
}

AssetImport.propTypes = {client: PropTypes.object.isRequired, type: PropTypes.object, onChanged: PropTypes.func};
