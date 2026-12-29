/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Imported spreadsheets of a template (docs/REPORTING.md RP-TPL-05): choose an XLSX or ODS file, see the sheet the host read (the first row names the columns) and add
// it to the template. The data is frozen as it was when imported and the file is not kept; a table block then reads it like any other source.

import {useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box, Stack} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {Select} from '../../primitives/Choice';
import {TextField} from '../../primitives/Field';
import {importsInUse} from './templateModel';

const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');

function toBase64(buffer) {
  let text = '';
  const bytes = new Uint8Array(buffer);
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

const readBuffer = (chosen) => (typeof chosen.arrayBuffer === 'function' ? chosen.arrayBuffer() : new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(reader.result);
  reader.onerror = () => reject(new Error(gettext('The file could not be read.')));
  reader.readAsArrayBuffer(chosen);
}));

export default function SpreadsheetImports({client, template, editable, set}) {
  const imports = template.imports || {};
  const used = importsInUse(template);
  const [file, setFile] = useState(null);
  const [answer, setAnswer] = useState(null);
  const [name, setName] = useState('');
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const picker = useRef(null);

  const read = async (chosen, sheet) => {
    setBusy(true); setProblem('');
    try {
      const got = await client.importWorkbook({workbook: toBase64(await readBuffer(chosen)), filename: chosen.name, sheet: sheet || undefined, taken: Object.keys(imports)});
      setFile(chosen); setAnswer(got); setName(got.name);
    } catch (error) { setAnswer(null); setProblem(why(error)); } finally { setBusy(false); }
  };

  const add = () => {
    const key = name.toLowerCase().replace(/[^a-z0-9_]/g, '_');
    if (!/^[a-z][a-z0-9_]{0,39}$/.test(key) || imports[key]) { setProblem(gettext('Name the data set with lower case letters, digits and underscores, not used before.')); return; }
    set({imports: {...imports, [key]: answer.imported}});
    setAnswer(null); setFile(null); setName('');
    if (picker.current) picker.current.value = '';
  };

  const shown = answer?.imported;
  return (
    <Stack sx={{gap: 1}} role="group" aria-label={gettext('Imported spreadsheets')}>
      <h4 style={{margin: 0}}>{gettext('Imported spreadsheets')}</h4>
      <p style={{margin: 0}}>{gettext('A sheet of an Excel or OpenDocument spreadsheet, kept in the template as it was when you imported it. The file is not kept and is not read again; import it again to refresh the figures. The first row names the columns. A formula\'s stored value is used, never its calculation.')}</p>
      {Object.entries(imports).map(([key, set1]) => (
        <Box key={key} sx={{display: 'flex', gap: 1, alignItems: 'center'}} role="group" aria-label={`${gettext('Imported spreadsheet')} ${key}`}>
          <strong>{key}</strong>
          <span>{set1.rows.length} {gettext('rows')}, {set1.columns.length} {gettext('columns')}, {gettext('from')} {set1.file || gettext('a file')}{set1.sheet ? `, ${gettext('sheet')} ${set1.sheet}` : ''}{set1.imported_at ? `, ${gettext('imported')} ${set1.imported_at}` : ''}</span>
          {used.has(key) ? <span style={{opacity: 0.7}}>{gettext('used by a block')}</span> : null}
          {editable ? <Button aria-label={`${gettext('Remove imported spreadsheet')} ${key}`} disabled={used.has(key)} onClick={() => set({imports: Object.fromEntries(Object.entries(imports).filter(([k]) => k !== key))})}>{gettext('Remove')}</Button> : null}
        </Box>))}
      {editable && Object.keys(imports).length < 5 ? (
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <input ref={picker} type="file" aria-label={gettext('Spreadsheet file')} accept=".xlsx,.ods" disabled={busy} onChange={(event) => { const chosen = event.target.files?.[0]; if (chosen) read(chosen); }} />
          {answer && answer.sheets.length > 1 ? (
            <Select label={gettext('Sheet')} value={shown.sheet} options={answer.sheets.map((s) => ({value: s.name, label: `${s.name} (${s.rows} ${gettext('rows')})${s.hidden ? `, ${gettext('hidden')}` : ''}`}))} onChange={(sheet) => read(file, sheet)} />) : null}
          {answer ? <TextField label={gettext('Name of the data set')} value={name} onChange={(event) => setName(event.target.value)} /> : null}
          {answer ? <Button disabled={busy} onClick={add}>{gettext('Add to template')}</Button> : null}
        </Box>) : null}
      {problem ? <div role="alert">{problem}</div> : null}
      {shown ? (
        <div data-testid="import-preview">
          <p style={{margin: 0}}>{shown.rows.length} {gettext('rows and')} {shown.columns.length} {gettext('columns from sheet')} {shown.sheet}. {gettext('First rows:')}</p>
          <table style={{borderCollapse: 'collapse'}}>
            <thead><tr>{shown.columns.map((c, i) => <th key={i} style={{border: '1px solid var(--sr-border-subtle)', padding: '2px 6px'}}>{c}</th>)}</tr></thead>
            <tbody>{shown.rows.slice(0, 5).map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} style={{border: '1px solid var(--sr-border-subtle)', padding: '2px 6px'}}>{c}</td>)}</tr>)}</tbody>
          </table>
        </div>) : null}
    </Stack>
  );
}
SpreadsheetImports.propTypes = {client: PropTypes.object.isRequired, template: PropTypes.object.isRequired, editable: PropTypes.bool, set: PropTypes.func.isRequired};
