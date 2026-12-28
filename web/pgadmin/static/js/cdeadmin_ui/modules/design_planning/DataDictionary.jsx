/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The data dictionary of a model (docs/DESIGN_PLANNING.md DP-DOC-01, 02, 06): the tables and columns of a chosen model with their types and keys, the description, owner and sensitivity
// held in the model, the differences with a connected database, and the native comments that would give the database those descriptions as a plan that goes to review. Every figure,
// difference and statement is the host's; this block asks and shows. Nothing is written to a database here.

import {useCallback, useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {useSQLConnections} from '../../editors/SQLConnections';
import {readCatalogModel} from '../../integrations/ddn/catalogModel';
import {applyDraft, comparable, countUnsaved, filterRows, SENSITIVITY_WORDS, COMMENT_ENGINES} from './dictionaryModel';

const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');
const cell = {padding: '4px 6px', borderBottom: '1px solid var(--sr-border-subtle)', verticalAlign: 'top', textAlign: 'left'};

export default function DataDictionary({client, open = null}) {
  const [models, setModels] = useState([]);
  const [modelId, setModelId] = useState(open?.designId || '');
  const [answer, setAnswer] = useState(null);
  const [draft, setDraft] = useState({});
  const [query, setQuery] = useState('');
  const [only, setOnly] = useState('all');
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const [changes, setChanges] = useState(null);
  const [connectionId, setConnectionId] = useState('');
  const [compared, setCompared] = useState(null);
  const [plan, setPlan] = useState(null);
  const [queued, setQueued] = useState(null);
  const {entries} = useSQLConnections();
  const model = useMemo(() => models.find((m) => m.id === modelId) || null, [models, modelId]);
  const projectId = model?.project_id || open?.projectId || '';
  const connection = useMemo(() => entries.find((e) => e.id === connectionId) || null, [entries, connectionId]);
  const engine = connection?.engine && COMMENT_ENGINES.includes(String(connection.engine).toLowerCase()) ? String(connection.engine).toLowerCase() : '';

  useEffect(() => {
    let live = true;
    client.listAllDesigns({kind: 'erd'}).then((got) => {
      if (!live) return;
      const items = Array.isArray(got) ? got : (got?.designs || got?.items || []);
      setModels(items);
      setModelId((now) => now || open?.designId || items[0]?.id || '');
    }).catch((e) => live && setProblem(why(e)));
    return () => { live = false; };
  }, [client, open?.designId]);

  const read = useCallback(async () => {
    if (!modelId || !projectId) return;
    setProblem('');
    try {
      setAnswer(await client.erdDictionary(projectId, modelId, {action: 'read'}));
      setDraft({}); setCompared(null); setPlan(null); setQueued(null); setChanges(null);
    } catch (e) { setProblem(why(e)); }
  }, [client, modelId, projectId]);
  useEffect(() => { read(); }, [read]);

  const act = async (work) => { setBusy(true); setProblem(''); try { await work(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); } };
  const rows = useMemo(() => filterRows(applyDraft(answer?.rows || [], draft), {query, only}), [answer, draft, query, only]);
  const unsaved = countUnsaved(answer?.rows || [], draft);
  const edit = (row, field, value) => setDraft((now) => ({...now, [row.element_id]: {...(now[row.element_id] || {}), [field]: value}}));

  const save = () => act(async () => {
    const entriesToSave = {};
    Object.entries(draft).forEach(([id, patch]) => {
      const base = (answer.rows || []).find((r) => r.element_id === id);
      entriesToSave[id] = {description: base.description, owner: base.owner, sensitivity: base.sensitivity, ...patch};
    });
    await client.erdDictionary(projectId, modelId, {action: 'save', entries: entriesToSave, expected_head_version: answer.head_version});
    await read();
  });
  const showHistory = (row) => act(async () => setChanges({row, ...(await client.erdDictionary(projectId, modelId, {action: 'history', element_id: row.element_id}))}));
  const live = () => readCatalogModel(connection.endpointUrl, connection.databaseTargetId);
  const compare = () => act(async () => {
    const snapshot = await live();
    setCompared(await client.erdDictionary(projectId, modelId, {action: 'compare', catalog_tables: comparable(snapshot.tables)}));
  });
  const makePlan = () => act(async () => {
    const snapshot = await live();
    setPlan(await client.erdDictionary(projectId, modelId, {action: 'plan', target_engine: engine, catalog_tables: comparable(snapshot.tables)}));
    setQueued(null);
  });
  const review = () => act(async () => {
    const snapshot = await live();
    setQueued(await client.erdDictionary(projectId, modelId, {action: 'submit_review', target_engine: engine, endpoint_id: connection.baseEndpointUrl || 'env-dev', catalog_tables: comparable(snapshot.tables)}));
  });

  const counts = answer?.counts;
  return (
    <Box data-testid="data-dictionary" role="group" aria-label={gettext('Data dictionary')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1.5}}>
      <h3 style={{margin: 0, fontSize: '0.9375rem'}}>{gettext('Data dictionary')}</h3>
      <p style={{margin: 0, fontSize: '0.8125rem'}}>{gettext('The tables and columns of a model, with what each one means, who owns it and how sensitive it is. The descriptions are kept in the model and saved with it; a database changes only through a reviewed plan.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Model')} value={modelId} options={models.length ? models.map((m) => ({value: m.id, label: m.name || m.title || m.id})) : [{value: '', label: gettext('No model yet')}]}
          onChange={(v) => { setModelId(v); setAnswer(null); }} />
        <TextField label={gettext('Find')} value={query} onChange={(e) => setQuery(e.target.value)} />
        <Select label={gettext('Show')} value={only} onChange={setOnly}
          options={[{value: 'all', label: gettext('Everything')}, {value: 'undescribed', label: gettext('Not described')}, {value: 'unowned', label: gettext('Without an owner')}, {value: 'labelled', label: gettext('With a sensitivity label')}]} />
        <Button disabled={busy || !unsaved} intent="primary" onClick={save}>{`${gettext('Save the descriptions')}${unsaved ? ` (${unsaved})` : ''}`}</Button>
      </Box>
      {counts ? <div aria-label={gettext('Coverage')} style={{fontSize: '0.8125rem'}}>
        {`${counts.tables} ${gettext('tables')}, ${counts.columns} ${gettext('columns')}: ${counts.described} ${gettext('described')}, ${counts.undescribed} ${gettext('not described')}, ${counts.owned} ${gettext('with an owner')}, ${counts.labelled} ${gettext('labelled')}. ${gettext('Saved version')} ${answer.version}.`}</div> : null}
      <Box sx={{overflow: 'auto', maxHeight: '55vh'}}>
        <table style={{borderCollapse: 'collapse', width: '100%', fontSize: '0.8125rem'}}>
          <thead><tr>{[gettext('Level'), gettext('Table'), gettext('Column'), gettext('Type'), gettext('Key'), gettext('Description'), gettext('Owner'), gettext('Sensitivity'), ''].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.element_id} style={{fontWeight: row.kind === 'table' ? 700 : 400}}>
                <td style={cell}>{row.level === 'physical' ? gettext('Physical') : gettext('Logical')}</td>
                <td style={cell}>{row.table}</td>
                <td style={cell}>{row.kind === 'column' ? row.name : ''}</td>
                <td style={cell}>{row.datatype}{row.kind === 'column' && row.nullable === false ? ` ${gettext('not null')}` : ''}</td>
                <td style={cell}>{[row.pk ? gettext('primary') : '', row.unique ? gettext('unique') : '', row.references ? `${gettext('refers to')} ${row.references}` : ''].filter(Boolean).join(', ')}</td>
                <td style={cell}><TextField aria-label={`${gettext('Description of')} ${row.table}${row.kind === 'column' ? `.${row.name}` : ''}`} value={row.description} onChange={(e) => edit(row, 'description', e.target.value)} /></td>
                <td style={cell}><TextField aria-label={`${gettext('Owner of')} ${row.table}${row.kind === 'column' ? `.${row.name}` : ''}`} value={row.owner} onChange={(e) => edit(row, 'owner', e.target.value)} /></td>
                <td style={cell}><Select aria-label={`${gettext('Sensitivity of')} ${row.table}${row.kind === 'column' ? `.${row.name}` : ''}`} value={row.sensitivity} onChange={(v) => edit(row, 'sensitivity', v)}
                  options={[{value: '', label: gettext('None')}, ...(answer?.sensitivity_labels || []).map((s) => ({value: s, label: SENSITIVITY_WORDS[s] || s}))]} /></td>
                <td style={cell}><Button disabled={busy} onClick={() => showHistory(row)}>{gettext('History')}</Button></td>
              </tr>))}
            {!rows.length ? <tr><td style={cell} colSpan={9}>{answer ? gettext('Nothing matches.') : gettext('Reading…')}</td></tr> : null}
          </tbody>
        </table>
      </Box>
      {changes ? (
        <section aria-label={gettext('History of a description')}>
          <h4 style={{margin: '4px 0'}}>{`${gettext('History of')} ${changes.row.table}${changes.row.kind === 'column' ? `.${changes.row.name}` : ''}`}</h4>
          {changes.changes.length ? <ul>{changes.changes.map((c) => <li key={c.version}>{`${gettext('Version')} ${c.version}, ${c.saved_at || ''}: ${gettext('by user')} ${c.actor_id}: “${c.before.description}” ${gettext('to')} “${c.after.description}”${c.before.owner !== c.after.owner ? `, ${gettext('owner')} ${c.after.owner}` : ''}${c.before.sensitivity !== c.after.sensitivity ? `, ${gettext('sensitivity')} ${c.after.sensitivity || gettext('none')}` : ''}`}</li>)}</ul>
            : <p>{gettext('This description has not changed since it was first saved.')}</p>}
        </section>) : null}
      <section aria-label={gettext('Compare with a database')} style={{borderTop: '1px solid var(--sr-border-subtle)', paddingTop: 8}}>
        <h4 style={{margin: '4px 0'}}>{gettext('Compare with a database')}</h4>
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <Select label={gettext('Database')} value={connectionId} onChange={(v) => { setConnectionId(v); setCompared(null); setPlan(null); setQueued(null); }}
            options={[{value: '', label: entries.length ? gettext('Choose a connected database') : gettext('No database is connected')}, ...entries.map((e) => ({value: e.id, label: e.engine ? `${e.engine}: ${e.label}` : e.label}))]} />
          <Button disabled={busy || !connection || !answer} onClick={compare}>{gettext('Compare')}</Button>
          <Button disabled={busy || !connection || !answer || !engine} onClick={makePlan}>{gettext('Plan the comments')}</Button>
        </Box>
        {connection && !engine ? <p>{gettext('Native comments are planned for PostgreSQL, MySQL, MariaDB, Firebird, DuckDB and SQLite; this connection is none of them.')}</p> : null}
        {compared ? (
          <div>
            {compared.note ? <p>{compared.note}</p> : null}
            {compared.differences.length ? (
              <ul aria-label={gettext('Differences')}>{compared.differences.map((d, i) => <li key={i}>{`${d.table}${d.column ? `.${d.column}` : ''}: ${d.message}${d.model !== undefined ? ` ${gettext('Model')}: “${d.model}”. ${gettext('Database')}: “${d.database}”.` : ''}`}</li>)}</ul>)
              : <p>{gettext('The model and the database agree on every table and column.')}</p>}
          </div>) : null}
        {plan ? (
          <div>
            <p>{plan.statements.length ? `${plan.statements.length} ${gettext('comment statements. Nothing has been run.')}` : gettext('There is nothing to write: every description is already in the database, or none has been written.')}</p>
            {plan.statements.length ? <pre aria-label={gettext('Statements')} style={{maxHeight: 200, overflow: 'auto', margin: 0}}>{plan.migration_sql}</pre> : null}
            {plan.refused.length ? <ul aria-label={gettext('Not written')}>{plan.refused.map((r, i) => <li key={i}>{`${r.table}${r.column ? `.${r.column}` : ''}: ${r.reason}.`}</li>)}</ul> : null}
            <p>{plan.note}</p>
            <Button intent="primary" disabled={busy || !plan.statements.length} onClick={review}>{gettext('Send to review')}</Button>
          </div>) : null}
        {queued ? <p role="status">{`${gettext('Sent to review')}: ${queued.statement_count} ${gettext('statements, waiting for approval. Nothing has been run.')}`}</p> : null}
      </section>
    </Box>
  );
}

DataDictionary.propTypes = {client: PropTypes.object.isRequired, open: PropTypes.object};
