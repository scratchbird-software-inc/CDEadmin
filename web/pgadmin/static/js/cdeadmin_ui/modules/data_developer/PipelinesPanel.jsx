/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Pipelines (docs/DATA_DEVELOPER.md DD-ETL, DD-D25): read one table, pass the rows through steps, write a table. The page builds a definition from typed controls (no code and no
// JSON), saves it, previews it (reads and writes nothing) and runs it on a person's request. Every check, conversion, refusal and outcome is the host's; an unknown outcome is shown as
// unknown and the page never retries it.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import UnattendedSchedule from './UnattendedSchedule';

const SUPPORTED = /postgres|sqlite|duckdb|mysql|mariadb|firebird/i;
const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');
const sideOf = (c) => ({sid: c.serverId, database_target_id: c.databaseTargetId || null});
const OPS = [['filter', gettext('Filter rows')], ['project', gettext('Keep columns')], ['map', gettext('Calculate a column')], ['sort', gettext('Sort')], ['aggregate', gettext('Group and total')], ['join', gettext('Join or look up')], ['union', gettext('Add the rows of another table')]];
const CMPS = [['=', '='], ['!=', '≠'], ['<', '<'], ['<=', '≤'], ['>', '>'], ['>=', '≥'], ['contains', gettext('contains')], ['starts_with', gettext('starts with')], ['is_null', gettext('is empty')], ['not_null', gettext('is not empty')]];
const FUNCS = [['col', gettext('Copy a column')], ['const', gettext('A fixed value')], ['upper', gettext('Upper case')], ['lower', gettext('Lower case')], ['trim', gettext('Trim spaces')], ['concat', gettext('Join text')], ['coalesce', gettext('First value that is not empty')],
  ['add', gettext('Add')], ['sub', gettext('Subtract')], ['mul', gettext('Multiply')], ['div', gettext('Divide')], ['cast', gettext('Convert the type')]];
const CASTS = ['integer', 'decimal', 'text', 'boolean', 'date', 'timestamp'];
const MEASURES = [['count', gettext('Count')], ['sum', gettext('Sum')], ['min', gettext('Smallest')], ['max', gettext('Largest')], ['avg', gettext('Average')]];
const STATE_LABEL = {queued: gettext('Queued'), running: gettext('Running'), done: gettext('Done'), failed: gettext('Failed'), unknown: gettext('Outcome unknown')};
const blank = {name: '', source: null, steps: [], target: null, mode: 'append', on_error: 'stop'};

const list = (text) => String(text || '').split(',').map((t) => t.trim()).filter(Boolean);
const arg = (a) => (a.kind === 'col' ? {col: a.text} : {const: a.text === '' ? null : (/^-?\d+(\.\d+)?$/.test(a.text) ? Number(a.text) : a.text)});

// The editor keeps steps in a form-shaped state and turns them into the definition the host checks.
export function toDefinition(draft, source, target) {
  const steps = draft.steps.map((s) => {
    if (s.op === 'filter') return {op: 'filter', match: s.match, conditions: s.conditions.map((c) => ({column: c.column, cmp: c.cmp, ...(c.cmp === 'is_null' || c.cmp === 'not_null' ? {} : {value: c.value})}))};
    if (s.op === 'project') return {op: 'project', columns: list(s.columns)};
    if (s.op === 'map') {
      const args = s.fn === 'col' || s.fn === 'const' ? null : s.args.slice(0, ['upper', 'lower', 'trim', 'cast'].includes(s.fn) ? 1 : ['add', 'sub', 'mul', 'div'].includes(s.fn) ? 2 : s.args.length).map(arg);
      const expr = s.fn === 'col' ? {col: s.args[0].text} : s.fn === 'const' ? {const: s.args[0].text} : {fn: s.fn, args, ...(s.fn === 'cast' ? {to: s.to} : {})};
      return {op: 'map', outputs: [{name: s.name, expr}]};
    }
    if (s.op === 'sort') return {op: 'sort', by: [{column: s.column, desc: s.desc}]};
    if (s.op === 'aggregate') return {op: 'aggregate', group_by: list(s.group), measures: s.measure.fn ? [{name: s.measure.name, fn: s.measure.fn, ...(s.measure.fn === 'count' && !s.measure.column ? {} : {column: s.measure.column})}] : []};
    const other = {side: s.with.side, label: s.with.label, table: s.with.table};
    return s.op === 'union' ? {op: 'union', with: other} : {op: 'join', kind: s.kind, with: other, on: [{left: s.left, right: s.right}], take: list(s.take)};
  });
  return {name: draft.name, on_error: draft.on_error, source, steps, target: {...target, mode: draft.mode}};
}

const NEW_STEP = {
  filter: () => ({op: 'filter', match: 'all', conditions: [{column: '', cmp: '=', value: ''}]}), project: () => ({op: 'project', columns: ''}),
  map: () => ({op: 'map', name: '', fn: 'col', to: 'text', args: [{kind: 'col', text: ''}, {kind: 'col', text: ''}]}), sort: () => ({op: 'sort', column: '', desc: false}),
  aggregate: () => ({op: 'aggregate', group: '', measure: {name: '', fn: 'count', column: ''}}), join: () => ({op: 'join', kind: 'inner', with: null, left: '', right: '', take: ''}), union: () => ({op: 'union', with: null}),
};

function Step({step, index, onChange, onRemove, usable, tablesOf}) {
  const set = (patch) => onChange({...step, ...patch});
  const [tables, setTables] = useState(null);
  const label = OPS.find(([id]) => id === step.op)[1];
  const other = (step.op === 'join' || step.op === 'union') ? (
    <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
      <Select label={gettext('Other database')} value={step.with?.key || ''} options={[{value: '', label: gettext('Choose a database')}, ...usable.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))]}
        onChange={(v) => { const c = usable.find((u) => String(u.id) === v); set({with: c ? {key: v, side: sideOf(c), label: c.label || c.name || v, table: ''} : null}); setTables(null); if (c) tablesOf(sideOf(c)).then((t) => setTables(t.tables.map((x) => x.table))).catch(() => setTables([])); }} />
      {step.with ? <Select label={gettext('Other table')} value={step.with.table} options={[{value: '', label: gettext('Choose a table')}, ...(tables || []).map((t) => ({value: t, label: t}))]} onChange={(v) => set({with: {...step.with, table: v}})} /> : null}
    </Box>) : null;
  const text = (name, field, extra = {}) => <TextField label={name} value={step[field] ?? ''} onChange={(e) => set({[field]: e.target.value})} {...extra} />;
  return (
    <Box role="group" aria-label={`${gettext('Step')} ${index + 1}: ${label}`} sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap', borderLeft: '3px solid', borderColor: 'divider', paddingLeft: 1}}>
      <strong>{`${index + 1}. ${label}`}</strong>
      {step.op === 'filter' ? (
        <>
          <Select label={gettext('Keep a row when')} value={step.match} options={[{value: 'all', label: gettext('all conditions hold')}, {value: 'any', label: gettext('any condition holds')}]} onChange={(v) => set({match: v})} />
          {step.conditions.map((c, i) => {
            const put = (patch) => set({conditions: step.conditions.map((x, j) => (j === i ? {...x, ...patch} : x))});
            return (
              <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
                <TextField label={gettext('Column')} value={c.column} onChange={(e) => put({column: e.target.value})} />
                <Select label={gettext('Is')} value={c.cmp} options={CMPS.map(([value, l]) => ({value, label: l}))} onChange={(v) => put({cmp: v})} />
                {c.cmp === 'is_null' || c.cmp === 'not_null' ? null : <TextField label={gettext('Value')} value={c.value} onChange={(e) => put({value: e.target.value})} />}
              </Box>);
          })}
          <Button onClick={() => set({conditions: [...step.conditions, {column: '', cmp: '=', value: ''}]})}>{gettext('Add a condition')}</Button>
        </>) : null}
      {step.op === 'project' ? text(gettext('Columns to keep, separated by commas'), 'columns') : null}
      {step.op === 'map' ? (
        <>
          {text(gettext('New column name'), 'name')}
          <Select label={gettext('Calculation')} value={step.fn} options={FUNCS.map(([value, l]) => ({value, label: l}))} onChange={(v) => set({fn: v})} />
          {(step.fn === 'col' || step.fn === 'const' ? [0] : ['upper', 'lower', 'trim', 'cast'].includes(step.fn) ? [0] : ['add', 'sub', 'mul', 'div'].includes(step.fn) ? [0, 1] : [0, 1]).map((i) => (
            <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
              {step.fn === 'const' ? null : <Select label={`${gettext('Input')} ${i + 1}`} value={step.args[i].kind} options={[{value: 'col', label: gettext('Column')}, {value: 'const', label: gettext('Value')}]}
                onChange={(v) => set({args: step.args.map((a, j) => (j === i ? {...a, kind: v} : a))})} />}
              <TextField label={step.fn === 'const' ? gettext('Value') : `${step.args[i].kind === 'col' ? gettext('Column') : gettext('Value')} ${i + 1}`} value={step.args[i].text} onChange={(e) => set({args: step.args.map((a, j) => (j === i ? {...a, text: e.target.value} : a))})} />
            </Box>))}
          {step.fn === 'cast' ? <Select label={gettext('Convert to')} value={step.to} options={CASTS.map((c) => ({value: c, label: c}))} onChange={(v) => set({to: v})} /> : null}
        </>) : null}
      {step.op === 'sort' ? <>{text(gettext('Sort by column'), 'column')}<Checkbox label={gettext('Largest first')} checked={step.desc} onChange={(v) => set({desc: Boolean(v)})} /></> : null}
      {step.op === 'aggregate' ? (
        <>
          {text(gettext('Group by columns, separated by commas'), 'group')}
          <Select label={gettext('Total')} value={step.measure.fn} options={MEASURES.map(([value, l]) => ({value, label: l}))} onChange={(v) => set({measure: {...step.measure, fn: v}})} />
          <TextField label={gettext('Of column')} value={step.measure.column} onChange={(e) => set({measure: {...step.measure, column: e.target.value}})} />
          <TextField label={gettext('Name of the total')} value={step.measure.name} onChange={(e) => set({measure: {...step.measure, name: e.target.value}})} />
        </>) : null}
      {other}
      {step.op === 'join' ? (
        <>
          <Select label={gettext('Rows without a match')} value={step.kind} options={[{value: 'inner', label: gettext('Leave out')}, {value: 'left', label: gettext('Keep, with empty values')}]} onChange={(v) => set({kind: v})} />
          {text(gettext('Column here'), 'left')}{text(gettext('Matching column there'), 'right')}{text(gettext('Columns to take, separated by commas (all if empty)'), 'take')}
        </>) : null}
      <Button aria-label={`${gettext('Remove step')} ${index + 1}`} onClick={onRemove}>{gettext('Remove')}</Button>
    </Box>
  );
}
Step.propTypes = {step: PropTypes.object, index: PropTypes.number, onChange: PropTypes.func, onRemove: PropTypes.func, usable: PropTypes.array, tablesOf: PropTypes.func};

export function TablePick({title, usable, value, tablesOf, onChange}) {
  const [tables, setTables] = useState(null);
  return (
    <Box role="group" aria-label={title} sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
      <Select label={title} value={value?.key || ''} options={[{value: '', label: usable.length ? gettext('Choose a connected database') : gettext('No database is connected')}, ...usable.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))]}
        onChange={(v) => { const c = usable.find((u) => String(u.id) === v); onChange(c ? {key: v, side: sideOf(c), label: c.label || c.name || v, table: ''} : null); setTables(null); if (c) tablesOf(sideOf(c)).then((t) => setTables(t.tables.map((x) => x.table))).catch(() => setTables([])); }} />
      {value ? <Select label={`${title}: ${gettext('table')}`} value={value.table} options={[{value: '', label: gettext('Choose a table')}, ...(tables || (value.table ? [value.table] : [])).map((t) => ({value: t, label: t}))]} onChange={(v) => onChange({...value, table: v})} /> : null}
    </Box>);
}
TablePick.propTypes = {title: PropTypes.string, usable: PropTypes.array, value: PropTypes.object, tablesOf: PropTypes.func, onChange: PropTypes.func};

export default function PipelinesPanel({client, moveClient, connections = []}) {
  const usable = useMemo(() => connections.filter((c) => SUPPORTED.test(String(c.engine || ''))), [connections]);
  const [items, setItems] = useState([]);
  const [canRun, setCanRun] = useState(false);
  const [id, setId] = useState('');
  const [draft, setDraft] = useState(blank);
  const [preview, setPreview] = useState(null);
  const [result, setResult] = useState(null);
  const [runs, setRuns] = useState([]);
  const [typed, setTyped] = useState('');
  const [confirmReplace, setConfirmReplace] = useState(false);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const tablesOf = (side) => moveClient.tables(side);
  const act = async (work) => { setBusy(true); setProblem(''); try { await work(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); } };
  const refresh = async (keep) => { const got = await client.list(); setItems(got.items); setCanRun(got.can_run); if (keep) setRuns((await client.runs(keep)).items); };
  useEffect(() => { let live = true; client.list().then((got) => { if (live) { setItems(got.items); setCanRun(got.can_run); } }).catch((e) => { if (live) setProblem(why(e)); }); return () => { live = false; }; }, [client]);
  const set = (patch) => { setDraft({...draft, ...patch}); setPreview(null); };
  const definition = () => {
    if (!draft.source?.table || !draft.target?.table) throw new Error(gettext('Choose the source table and the target table.'));
    const part = (v) => ({side: v.side, label: v.label, table: v.table});
    const made = toDefinition(draft, part(draft.source), part(draft.target));
    made.steps = made.steps.map((s) => (s.with ? {...s, with: part(s.with)} : s));
    return made;
  };
  return (
    <Box data-testid="pipelines-panel" role="group" aria-label={gettext('Pipelines')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}}>
      <p style={{margin: 0}}>{gettext('A pipeline reads one table, passes the rows through the steps you choose and writes the result to a table. A preview reads at most 1,000 rows of each table and writes nothing. A run is started by you, uses your access to both databases, writes in one transaction and is recorded with its sources and target. A run whose outcome cannot be confirmed is kept as unknown and is not retried. Running on a schedule is not available yet.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Saved pipelines')} value={id} options={[{value: '', label: gettext('Choose a pipeline')}, ...items.map((p) => ({value: p.id, label: `${p.name}${p.last_state ? ` · ${STATE_LABEL[p.last_state]}` : ''}`}))]}
          onChange={(v) => act(async () => { setId(v); setPreview(null); setResult(null); if (v) { const got = await client.get(v); setDraft({...blank, ...fromDefinition(got.definition, usable)}); setRuns((await client.runs(v)).items); } else { setDraft(blank); setRuns([]); } })} />
        <Button onClick={() => { setId(''); setDraft(blank); setPreview(null); setResult(null); setRuns([]); }}>{gettext('New pipeline')}</Button>
        {id ? <Button disabled={busy} onClick={() => act(async () => { await client.remove(id); setId(''); setDraft(blank); setRuns([]); await refresh(); })}>{gettext('Delete the pipeline')}</Button> : null}
      </Box>
      <TextField label={gettext('Name of the pipeline')} value={draft.name} onChange={(e) => set({name: e.target.value})} />
      <TablePick title={gettext('Read from')} usable={usable} value={draft.source} tablesOf={tablesOf} onChange={(v) => set({source: v})} />
      {draft.steps.map((s, i) => <Step key={i} step={s} index={i} usable={usable} tablesOf={tablesOf} onChange={(n) => set({steps: draft.steps.map((x, j) => (j === i ? n : x))})} onRemove={() => set({steps: draft.steps.filter((_x, j) => j !== i)})} />)}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Add a step')} value="" options={[{value: '', label: gettext('Choose a step')}, ...OPS.map(([value, l]) => ({value, label: l}))]} onChange={(v) => v && set({steps: [...draft.steps, NEW_STEP[v]()]})} />
      </Box>
      <TablePick title={gettext('Write to')} usable={usable} value={draft.target} tablesOf={tablesOf} onChange={(v) => set({target: v})} />
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Rows already in the target')} value={draft.mode} options={[{value: 'append', label: gettext('Keep them and add the new rows (running twice adds twice)')}, {value: 'replace', label: gettext('Replace them (safe to run again)')}]} onChange={(v) => set({mode: v})} />
        <Select label={gettext('A row that cannot be transformed')} value={draft.on_error} options={[{value: 'stop', label: gettext('Stop the run')}, {value: 'skip', label: gettext('Skip it and report it')}]} onChange={(v) => set({on_error: v})} />
        <Button disabled={busy} onClick={() => act(async () => setPreview(await client.preview(definition())))}>{gettext('Preview')}</Button>
        <Button intent="primary" disabled={busy} onClick={() => act(async () => { const saved = await client.save(definition(), id || undefined); setId(saved.id); await refresh(saved.id); })}>{gettext('Save the pipeline')}</Button>
      </Box>
      {preview ? (
        <div role="status" aria-label={gettext('Preview')}>
          <div>{`${preview.rows_read} ${gettext('rows read')}, ${preview.rows_out} ${gettext('would be written')}, ${preview.rejected_count} ${gettext('rejected')}. ${preview.idempotent ? gettext('Running again gives the same table.') : gettext('Running again adds the rows again.')}`}</div>
          <table><thead><tr>{preview.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead><tbody>{preview.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v === null ? '' : v}</td>)}</tr>)}</tbody></table>
          {preview.missing_required.length ? <div role="alert">{`${gettext('The target needs a value for')} ${preview.missing_required.join(', ')}.`}</div> : null}
          {preview.rejected.length ? <ul aria-label={gettext('Rejected rows')}>{preview.rejected.map((r, i) => <li key={i}>{`${gettext('Row')} ${r.row}, ${r.step ? `${gettext('step')} ${r.step}` : gettext('target')}: ${r.reason}`}</li>)}</ul> : null}
        </div>) : null}
      {id ? (
        <Box role="group" aria-label={gettext('Run')} sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap', borderTop: '1px solid', paddingTop: 1}}>
          {canRun ? (
            <>
              <TextField label={gettext('Type the name of the target database to confirm')} value={typed} onChange={(e) => setTyped(e.target.value)} />
              {draft.mode === 'replace' ? <Checkbox label={gettext('I know this replaces every row of the target table')} checked={confirmReplace} onChange={(v) => setConfirmReplace(Boolean(v))} /> : null}
              <Button intent="primary" disabled={busy || !typed} onClick={() => act(async () => { setResult(await client.run(id, {typed, confirm_replace: confirmReplace})); await refresh(id); })}>{gettext('Run the pipeline')}</Button>
            </>) : <div>{gettext('Running a pipeline needs a permission you do not hold.')}</div>}
        </Box>) : null}
      {id && client.scheduleGet ? (
        <UnattendedSchedule client={client} id={id} name={draft.name} noun="pipeline" typedLabel={gettext('Type the name of the target database to confirm')}
          ack={draft.mode === 'replace' ? {key: 'replace', label: gettext('I know every run replaces every row of the target table')} : draft.mode === 'append' ? {key: 'append', label: gettext('I know every run adds its rows again')} : null} />) : null}
      {result ? <div role="status" aria-label={gettext('Run result')}>{`${STATE_LABEL[result.state]}: ${result.note} ${result.rows_read} ${gettext('read')}, ${result.rows_written === null ? gettext('unknown') : result.rows_written} ${gettext('written')}, ${result.rows_rejected} ${gettext('rejected')}.`}</div> : null}
      {runs.length ? (
        <section aria-label={gettext('Runs')}>
          <h4 style={{margin: '4px 0'}}>{gettext('Runs')}</h4>
          <ul style={{listStyle: 'none', paddingLeft: 0}}>{runs.map((r) => (
            <li key={r.id}>{`${new Date(r.started_at * 1000).toISOString().replace('T', ' ').slice(0, 19)} · ${STATE_LABEL[r.state]} · ${r.lineage.sources.map((s) => `${s.database}.${s.table}`).join(', ')} → ${r.lineage.target.database}.${r.lineage.target.table}${r.rows_written === null || r.rows_written === undefined ? '' : ` · ${r.rows_written} ${gettext('written')}`}`}
              {r.state === 'unknown' && canRun ? <Button aria-label={`${gettext('I have checked the target')} ${r.id.slice(0, 8)}`} onClick={() => act(async () => { await client.settle(r.id); await refresh(id); })}>{gettext('I have checked the target')}</Button> : null}</li>))}</ul>
        </section>) : null}
    </Box>
  );
}

// The saved definition back into the editor's form-shaped state.
export function fromDefinition(definition, usable) {
  const keyOf = (side, label) => String((usable.find((c) => c.serverId === side?.sid && (c.databaseTargetId || null) === (side?.database_target_id || null)) || {}).id || label);
  const place = (v) => ({key: keyOf(v.side, v.label), side: v.side, label: v.label, table: v.table});
  const argOf = (a) => ('col' in a ? {kind: 'col', text: a.col} : {kind: 'const', text: a.const === null ? '' : String(a.const)});
  const steps = definition.steps.map((s) => {
    if (s.op === 'filter') return {op: 'filter', match: s.match, conditions: s.conditions.map((c) => ({column: c.column, cmp: c.cmp, value: c.value === undefined ? '' : c.value}))};
    if (s.op === 'project') return {op: 'project', columns: s.columns.join(', ')};
    if (s.op === 'map') {
      const o = s.outputs[0];
      const e = o.expr;
      const fn = 'col' in e ? 'col' : 'const' in e ? 'const' : e.fn;
      const args = 'col' in e ? [argOf(e)] : 'const' in e ? [argOf(e)] : e.args.map(argOf);
      while (args.length < 2) args.push({kind: 'col', text: ''});
      return {op: 'map', name: o.name, fn, to: e.to || 'text', args};
    }
    if (s.op === 'sort') return {op: 'sort', column: s.by[0].column, desc: s.by[0].desc};
    if (s.op === 'aggregate') return {op: 'aggregate', group: s.group_by.join(', '), measure: s.measures[0] ? {name: s.measures[0].name, fn: s.measures[0].fn, column: s.measures[0].column || ''} : {name: '', fn: '', column: ''}};
    const w = s.with_ || s.with;
    return s.op === 'union' ? {op: 'union', with: place(w)} : {op: 'join', kind: s.kind, with: place(w), left: s.on[0].left, right: s.on[0].right, take: s.take.join(', ')};
  });
  return {name: definition.name, source: place(definition.source), steps, target: place(definition.target), mode: definition.target.mode, on_error: definition.on_error};
}

PipelinesPanel.propTypes = {client: PropTypes.object.isRequired, moveClient: PropTypes.object.isRequired, connections: PropTypes.array};
