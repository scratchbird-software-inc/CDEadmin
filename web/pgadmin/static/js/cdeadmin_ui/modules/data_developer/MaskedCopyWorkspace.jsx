/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The masked copy screen (docs/DATA_DEVELOPER.md DD-TD-03 to DD-TD-05): copy tables from one connected database to another, each
// column through a rule the person chose or accepted from a proposal, then read what was done. Every decision is the host's
// (data_developer/host.py, copier.py): this screen builds the request, shows the proposals with their reasons, shows what a check
// would refuse, and shows the report. It never sees a sampled value.

import {useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField, SecretField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {maskedCopyError} from './maskedCopyClient';

export const SUPPORTED = /postgres|sqlite|duckdb|mysql|mariadb|firebird/i;
const RULES = [['', 'Copied as it is (unmasked)'], ['keep', 'Keep (explicitly)'], ['null', 'Null'], ['fixed', 'Fixed value'],
  ['hash', 'Hash'], ['partial', 'Partial'], ['fake', 'Fake value from a list'], ['shuffle', 'Shuffle within a batch']];
const INTEGER = /^(smallint|tinyint|mediumint|bigint|hugeint|int2|int4|int8|integer|int|serial)\b/i;
const DIGITS = {smallint: 4, tinyint: 2, mediumint: 6, int2: 4};

// The host fits proposals to the column's type; a rule chosen by hand gets the same defaults here (an integer column takes an integer hash).
function defaults(rule, type) {
  if (rule === 'hash') {
    const kind = String(type || '').trim().toLowerCase().split(/[\s(]/)[0];
    if (INTEGER.test(String(type || '').trim())) return {rule, as: 'integer', digits: Math.min(12, DIGITS[kind] || (kind === 'bigint' || kind === 'int8' || kind === 'hugeint' ? 12 : 9))};
    return {rule, length: 16};
  }
  if (rule === 'partial') return {rule, keep_first: 0, keep_last: 4, mask_char: '*'};
  if (rule === 'fixed') return {rule, value: ''};
  if (rule === 'fake') return {rule, values: []};
  return {rule};
}

// What goes to the host for one column's rule, with a number field read as a number.
function toRule(entry) {
  const rule = {...entry};
  if (rule.rule === 'fake') rule.values = String(entry.valuesText ?? (entry.values || []).join('\n')).split('\n').map((v) => v.trim()).filter(Boolean);
  delete rule.valuesText;
  ['keep_first', 'keep_last', 'digits', 'length'].forEach((key) => { if (key in rule) rule[key] = Number(rule[key]); });
  if (!rule.domain) delete rule.domain;
  return rule;
}

const sideOf = (connection, schema) => connection
  ? {sid: connection.serverId, database_target_id: connection.databaseTargetId || null, schema: schema || null} : null;

export default function MaskedCopyWorkspace({client, connections = []}) {
  const usable = useMemo(() => connections.filter((c) => SUPPORTED.test(String(c.engine || ''))), [connections]);
  const [sourceId, setSourceId] = useState('');
  const [targetId, setTargetId] = useState('');
  const [sourceSchema, setSourceSchema] = useState('');
  const [targetSchema, setTargetSchema] = useState('');
  const [tables, setTables] = useState([]);                 // [{table, columns: [{name, type, nullable}]}]
  const [chosen, setChosen] = useState({});                 // table -> target name
  const [rules, setRules] = useState({});                   // table -> column -> rule entry
  const [proposals, setProposals] = useState([]);           // [{table, column, rule, basis, reason}]
  const [keyPhrase, setKeyPhrase] = useState('');
  const [append, setAppend] = useState(false);
  const [maxRows, setMaxRows] = useState('100000');
  const [message, setMessage] = useState(null);
  const [planned, setPlanned] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  const source = usable.find((c) => c.id === sourceId) || null;
  const target = usable.find((c) => c.id === targetId) || null;
  const picked = tables.filter((t) => t.table in chosen);
  const options = [{value: '', label: 'Choose a connected database'}, ...usable.map((c) => ({value: c.id, label: `${c.engine} - ${c.label}`}))];

  const guard = async (work) => {
    setBusy(true); setMessage(null);
    try { await work(); } catch (error) { setMessage({kind: 'error', text: maskedCopyError(error)}); } finally { setBusy(false); }
  };

  const loadTables = () => guard(async () => {
    const answer = await client.tables(sideOf(source, sourceSchema));
    setTables(answer.tables); setChosen({}); setRules({}); setProposals([]); setPlanned(null); setResult(null);
  });

  const toggleTable = (name, on) => {
    setChosen((current) => {
      const next = {...current};
      if (on) next[name] = next[name] || name; else delete next[name];
      return next;
    });
    setPlanned(null); setResult(null);
  };

  const setRule = (table, column, type, rule) => setRules((current) => {
    const next = {...current, [table]: {...(current[table] || {})}};
    if (!rule) delete next[table][column]; else next[table][column] = defaults(rule, type);
    return next;
  });
  const patchRule = (table, column, patch) => setRules((current) => ({
    ...current, [table]: {...current[table], [column]: {...current[table][column], ...patch}}}));

  const suggest = () => guard(async () => {
    const answer = await client.suggest(sideOf(source, sourceSchema), Object.keys(chosen));
    setProposals(answer.suggestions);
    if (!answer.suggestions.length) setMessage({kind: 'info', text: 'Nothing looked sensitive by name or content. Choose the rules yourself.'});
  });
  const accept = (proposal) => setRules((current) => ({
    ...current, [proposal.table]: {...(current[proposal.table] || {}), [proposal.column]: {...proposal.rule}}}));
  const acceptAll = () => proposals.forEach(accept);

  const request = () => {
    const out = {};
    picked.forEach((t) => {
      const columns = rules[t.table] || {};
      if (Object.keys(columns).length) out[t.table] = Object.fromEntries(Object.entries(columns).map(([c, entry]) => [c, toRule(entry)]));
    });
    return {
      source: sideOf(source, sourceSchema), target: sideOf(target, targetSchema),
      tables: picked.map((t) => ({source: t.table, target: chosen[t.table] || t.table})), rules: out,
      ...(keyPhrase ? {key_phrase: keyPhrase} : {}), append, max_rows: Number(maxRows) || undefined,
    };
  };

  const check = () => guard(async () => { setResult(null); setPlanned(await client.check(request())); });
  const run = () => guard(async () => { setPlanned(null); setResult(await client.run(request())); });

  const ready = source && target && picked.length > 0;
  return (
    <Box sx={{padding: 2}} data-testid="masked-copy">
      <Stack sx={{gap: 1.5}}>
        <p style={{margin: 0}}>
          Copy tables to another connected database with each column masked by a rule you choose. This is not anonymisation: columns left
          without a rule are copied as they are, and the report says which. PostgreSQL provider endpoints, SQLite, DuckDB, MySQL, MariaDB and Firebird are supported.
        </p>
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <Select label="Source" value={sourceId} options={options} onChange={(value) => { setSourceId(value); setTables([]); setChosen({}); }} />
          <TextField label="Source schema" value={sourceSchema} onChange={(event) => setSourceSchema(event.target.value)}
            helperText="PostgreSQL needs one" />
          <Button onClick={loadTables} disabled={!source || busy}>Load tables</Button>
        </Box>
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <Select label="Target" value={targetId} options={options} onChange={setTargetId} />
          <TextField label="Target schema" value={targetSchema} onChange={(event) => setTargetSchema(event.target.value)} />
        </Box>
        {message ? <div role={message.kind === 'error' ? 'alert' : 'status'}>{message.text}</div> : null}

        {tables.length ? (
          <fieldset style={{margin: 0}}>
            <legend>Tables to copy</legend>
            {tables.map((t) => (
              <Box key={t.table} sx={{display: 'flex', gap: 1, alignItems: 'center'}}>
                <label>
                  <input type="checkbox" aria-label={`Copy ${t.table}`} checked={t.table in chosen}
                    onChange={(event) => toggleTable(t.table, event.target.checked)} /> {t.table}
                </label>
                {t.table in chosen ? (
                  <input aria-label={`Target name of ${t.table}`} value={chosen[t.table]}
                    onChange={(event) => setChosen({...chosen, [t.table]: event.target.value})} />
                ) : null}
              </Box>
            ))}
            <Button onClick={suggest} disabled={busy || picked.length === 0}>Propose rules</Button>
          </fieldset>
        ) : null}

        {proposals.length ? (
          <Box role="region" aria-label="Proposed rules" sx={{border: '1px solid currentColor', padding: 1}}>
            <strong>Proposed rules</strong> (a proposal is not applied until you accept it)
            <ul style={{margin: '4px 0'}}>
              {proposals.map((p) => (
                <li key={`${p.table}.${p.column}`}>
                  {`${p.table}.${p.column}: ${p.rule.rule}`} <em>{`(${p.basis}: ${p.reason})`}</em>{' '}
                  <Button aria-label={`Accept ${p.table}.${p.column}`} onClick={() => accept(p)}>Accept</Button>
                </li>
              ))}
            </ul>
            <Button onClick={acceptAll}>Accept all</Button>
          </Box>
        ) : null}

        {picked.map((t) => (
          <table key={t.table} aria-label={`Rules for ${t.table}`} style={{borderCollapse: 'collapse'}}>
            <caption style={{textAlign: 'left', fontWeight: 600}}>{t.table}</caption>
            <thead><tr><th scope="col">Column</th><th scope="col">Type</th><th scope="col">Rule</th><th scope="col">Settings</th></tr></thead>
            <tbody>
              {t.columns.map((column) => {
                const entry = rules[t.table]?.[column.name];
                return (
                  <tr key={column.name}>
                    <td>{column.name}</td><td>{column.type}</td>
                    <td>
                      <Select aria-label={`Rule for ${t.table}.${column.name}`} value={entry?.rule || ''}
                        options={RULES.map(([value, label]) => ({value, label}))}
                        onChange={(value) => setRule(t.table, column.name, column.type, value)} />
                    </td>
                    <td>
                      {entry?.rule === 'fixed' ? (
                        <input aria-label={`Fixed value for ${t.table}.${column.name}`} value={entry.value ?? ''}
                          onChange={(event) => patchRule(t.table, column.name, {value: event.target.value})} />) : null}
                      {entry?.rule === 'partial' ? (<>
                        <input type="number" min="0" aria-label={`Keep first of ${t.table}.${column.name}`} value={entry.keep_first}
                          onChange={(event) => patchRule(t.table, column.name, {keep_first: event.target.value})} />
                        <input type="number" min="0" aria-label={`Keep last of ${t.table}.${column.name}`} value={entry.keep_last}
                          onChange={(event) => patchRule(t.table, column.name, {keep_last: event.target.value})} /></>) : null}
                      {entry?.rule === 'fake' ? (
                        <textarea aria-label={`Values for ${t.table}.${column.name}`} rows={2}
                          value={entry.valuesText ?? (entry.values || []).join('\n')}
                          onChange={(event) => patchRule(t.table, column.name, {valuesText: event.target.value})} />) : null}
                      {['hash', 'partial', 'fake'].includes(entry?.rule) ? (
                        <input aria-label={`Domain of ${t.table}.${column.name}`} placeholder="Domain (same name keeps keys joined)"
                          value={entry.domain || ''} onChange={(event) => patchRule(t.table, column.name, {domain: event.target.value})} />) : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        ))}

        {picked.length ? (
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <SecretField label="Key phrase (optional)" autoComplete="new-password" value={keyPhrase} onChange={(event) => setKeyPhrase(event.target.value)}
              helperText="The same phrase repeats the same masked values; without one a new key is made and forgotten" />
            <TextField label="Row limit" value={maxRows} onChange={(event) => setMaxRows(event.target.value)} />
            <label><input type="checkbox" checked={append} onChange={(event) => setAppend(event.target.checked)} /> Add to target tables that already have rows</label>
            <Button onClick={check} disabled={!ready || busy}>Check</Button>
            <Button intent="primary" onClick={run} disabled={!ready || busy}>Copy now</Button>
          </Box>
        ) : null}

        {planned ? (
          <Box role="region" aria-label="Check result" sx={{border: '1px solid currentColor', padding: 1}}>
            <strong>{`The check passed: ${planned.rows} rows in ${planned.tables.length} table${planned.tables.length === 1 ? '' : 's'}. Nothing was written.`}</strong>
            <ul style={{margin: '4px 0'}}>
              {planned.tables.map((t) => <li key={t.source}>{`${t.source} to ${t.target}: ${t.source_rows} rows (target has ${t.target_rows})`}</li>)}
            </ul>
          </Box>
        ) : null}

        {result ? <CopyReport result={result} /> : null}
      </Stack>
    </Box>
  );
}

MaskedCopyWorkspace.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array};

function CopyReport({result}) {
  const done = result.outcome === 'ok';
  const tables = result.report?.tables || {};
  return (
    <Box role="region" aria-label="Copy report" sx={{border: '1px solid currentColor', padding: 1}}>
      <strong>{done ? 'The copy finished and was committed.'
        : result.outcome === 'cancelled' ? 'The copy was cancelled; nothing was kept.'
          : result.outcome === 'unknown' ? 'The copy may or may not have been committed: check the target before copying again.'
            : 'The copy failed; nothing was kept.'}</strong>
      {result.error ? <div role="alert">{`${result.error.error_type}${result.error.code ? ` (${result.error.code})` : ''}${result.error.message ? `: ${result.error.message}` : ''}`}</div> : null}
      {Object.entries(tables).map(([name, table]) => (
        <div key={name}>
          <div>{`${name}: ${table.source_rows ?? '?'} rows read, ${table.target_rows ?? '?'} written${table.row_counts_match === false ? ' (the counts differ)' : ''}`}</div>
          <ul style={{margin: '2px 0'}}>
            {Object.entries(table.columns || {}).map(([column, entry]) => (
              <li key={column}>{`${column}: ${entry.rule}${entry.masked ? `, ${entry.masked} masked` : ''}${entry.nulled ? `, ${entry.nulled} set to null` : ''}${entry.fixed ? `, ${entry.fixed} set` : ''}${entry.kept ? `, ${entry.kept} kept` : ''}`}</li>
            ))}
          </ul>
          {(table.unmasked || []).length ? <div>{`Copied as they are (no rule): ${table.unmasked.map((u) => u.column).join(', ')}`}</div> : null}
        </div>
      ))}
      {result.key_fingerprint ? <div>{`Key fingerprint ${result.key_fingerprint}`}</div> : null}
      {result.report?.statement ? <p style={{margin: '4px 0'}}>{result.report.statement}</p> : null}
    </Box>
  );
}
CopyReport.propTypes = {result: PropTypes.object.isRequired};
