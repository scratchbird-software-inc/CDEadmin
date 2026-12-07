/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The cube designer's forms for calculated measures, KPIs, hierarchies and many-to-many bridges (docs/CUBES.md CB-MOD-06, 08, 09, 11). Each dialog lists what the cube has, edits one item
// with typed controls (a measure is picked, an operator is chosen, nothing is typed as code) and hands the next model to ``onSave``, which saves it through the designer's own path (the host
// validates the whole model). A refusal from the host is shown in the dialog. Nothing is applied to a database by any of these.

import {useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box, Stack} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {Checkbox, Select} from '../../primitives/Choice';
import {TextField} from '../../primitives/Field';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {ALLOCATIONS, DIRECTIONS, OPERATORS, bridgeToDraft, calculatedMeasures, calculatedToDraft, emptyBridge, emptyCalculated, emptyHierarchy, emptyKpi, expressionText,
  hierarchyToDraft, kpiToDraft, listHierarchies, listUsages, moveLevel, removeBridge, removeHierarchy, removeKpi, removeMeasure, saveBridge, saveCalculated, saveHierarchy, saveKpi} from './cubeAdvancedModel';

const grid = {display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '8px'};
const pick = (items, empty) => [{value: '', label: empty}, ...items];

// Shared frame: the list on the left, the form for one item below, the host's refusal at the top.
function Frame({open, title, busy, error, onClose, children, actions}) {
  return (
    <Dialog open={open} title={title} size="large" onClose={() => !busy && onClose()} busy={busy} actions={<>{actions}<Button disabled={busy} onClick={onClose}>{gettext('Close')}</Button></>}>
      <Stack gap="standard">
        {error ? <Banner status="error">{error}</Banner> : null}
        {children}
      </Stack>
    </Dialog>
  );
}
Frame.propTypes = {open: PropTypes.bool.isRequired, title: PropTypes.string.isRequired, busy: PropTypes.bool, error: PropTypes.string, onClose: PropTypes.func.isRequired, children: PropTypes.node, actions: PropTypes.node};

function useSave(model, onSave) {
  const [error, setError] = useState('');
  const run = async (result, note) => {
    if (result.error) { setError(result.error); return false; }
    setError('');
    const ok = await onSave(result.model, note);
    if (ok === false) setError(gettext('The cube could not be saved; see the message above the designer.'));
    return ok !== false;
  };
  return {error, setError, run};
}

const measureOptions = (model, exclude = '') => (model.measures || []).filter((m) => m.id !== exclude).map((m) => ({value: m.id, label: m.name}));

export function CalculatedMeasuresDialog({open, model, busy, onSave, onClose}) {
  const [draft, setDraft] = useState(null);
  const {error, setError, run} = useSave(model, onSave);
  if (!model) return null;
  const names = Object.fromEntries((model.measures || []).map((m) => [m.id, m.name]));
  const list = calculatedMeasures(model);
  const setTerm = (i, patch) => setDraft((d) => ({...d, terms: d.terms.map((t, k) => (k === i ? {...t, ...patch} : t))}));
  const save = async () => { if (await run(saveCalculated(model, draft), `Saved calculated measure ${draft.name.trim()}`)) setDraft(null); };
  const remove = async (m) => { await run(removeMeasure(model, m.id), `Removed calculated measure ${m.name}`); };
  return (
    <Frame open={open} title={gettext('Calculated measures')} busy={busy} error={error} onClose={() => { setDraft(null); setError(''); onClose(); }}
      actions={draft ? <Button intent="primary" disabled={busy} onClick={save}>{gettext('Save calculated measure')}</Button> : null}>
      {!draft ? (
        <>
          <p style={{margin: 0}}>{gettext('A calculated measure works out a value from other measures. A division by zero gives no value, never an error or a zero.')}</p>
          {list.length === 0 ? <div role="note">{gettext('No calculated measures yet.')}</div> : (
            <ul aria-label={gettext('Existing calculated measures')} style={{margin: 0}}>
              {list.map((m) => (
                <li key={m.id}>
                  <strong>{m.name}</strong> = {expressionText(m.expression, names)}{' '}
                  <Button aria-label={`${gettext('Edit')} ${m.name}`} onClick={() => setDraft(calculatedToDraft(m))}>{gettext('Edit')}</Button>
                  <Button aria-label={`${gettext('Remove')} ${m.name}`} disabled={busy} onClick={() => remove(m)}>{gettext('Remove')}</Button>
                </li>))}
            </ul>)}
          <div><Button intent="primary" onClick={() => setDraft(emptyCalculated())}>{gettext('New calculated measure')}</Button></div>
        </>
      ) : (
        <Stack gap="standard">
          <Box sx={grid}>
            <TextField label={gettext('Name')} value={draft.name} onChange={(e) => setDraft({...draft, name: e.target.value})} />
            <TextField label={gettext('Format')} value={draft.format} onChange={(e) => setDraft({...draft, format: e.target.value})} />
            <TextField label={gettext('Display folder')} value={draft.displayFolder} onChange={(e) => setDraft({...draft, displayFolder: e.target.value})} />
          </Box>
          {draft.notEditable ? <Banner status="warning">{gettext('This expression is not a simple chain, so it can be read but not edited here.')}</Banner> : (
            <Stack gap="compact">
              <strong>{gettext('Expression, read left to right')}</strong>
              {draft.terms.map((t, i) => (
                <Box key={i} sx={{display: 'flex', gap: '8px', alignItems: 'flex-end', flexWrap: 'wrap'}}>
                  {i > 0 ? <Select label={`${gettext('Operator')} ${i}`} value={draft.operators[i - 1]} options={OPERATORS} onChange={(v) => setDraft({...draft, operators: draft.operators.map((o, k) => (k === i - 1 ? v : o))})} /> : null}
                  <Select label={`${gettext('Term')} ${i + 1} ${gettext('is')}`} value={t.kind} options={[{value: 'measure', label: gettext('a measure')}, {value: 'literal', label: gettext('a number')}]}
                    onChange={(v) => setTerm(i, {kind: v, value: ''})} />
                  {t.kind === 'measure'
                    ? <Select label={`${gettext('Measure')} ${i + 1}`} value={t.value} options={pick(measureOptions(model, draft.existing), gettext('Choose a measure'))} onChange={(v) => setTerm(i, {value: v})} />
                    : <TextField label={`${gettext('Number')} ${i + 1}`} value={t.value} onChange={(e) => setTerm(i, {value: e.target.value})} />}
                  {i > 1 ? <Button aria-label={`${gettext('Remove term')} ${i + 1}`} onClick={() => setDraft({...draft, terms: draft.terms.filter((_x, k) => k !== i), operators: draft.operators.filter((_x, k) => k !== i - 1)})}>{gettext('Remove term')}</Button> : null}
                </Box>))}
              <div><Button onClick={() => setDraft({...draft, terms: [...draft.terms, {kind: 'measure', value: ''}], operators: [...draft.operators, 'add']})}>{gettext('Add a term')}</Button></div>
            </Stack>)}
          <div><Button onClick={() => { setDraft(null); setError(''); }}>{gettext('Back to the list')}</Button></div>
        </Stack>)}
    </Frame>
  );
}
CalculatedMeasuresDialog.propTypes = {open: PropTypes.bool.isRequired, model: PropTypes.object, busy: PropTypes.bool, onSave: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired};

export function KpiDialog({open, model, busy, onSave, onClose}) {
  const [draft, setDraft] = useState(null);
  const {error, setError, run} = useSave(model, onSave);
  if (!model) return null;
  const names = Object.fromEntries((model.measures || []).map((m) => [m.id, m.name]));
  const set = (patch) => setDraft((d) => ({...d, ...patch}));
  const save = async () => { if (await run(saveKpi(model, draft), `Saved KPI ${draft.name.trim()}`)) setDraft(null); };
  return (
    <Frame open={open} title={gettext('KPIs')} busy={busy} error={error} onClose={() => { setDraft(null); setError(''); onClose(); }}
      actions={draft ? <Button intent="primary" disabled={busy} onClick={save}>{gettext('Save KPI')}</Button> : null}>
      {!draft ? (
        <>
          <p style={{margin: 0}}>{gettext('A KPI reports a measure against a target and says good, warning or bad. It is worked out from numbers a cube query already returns; a missing value or a zero target gives unknown, never a made-up status.')}</p>
          {(model.kpis || []).length === 0 ? <div role="note">{gettext('No KPIs yet.')}</div> : (
            <ul aria-label={gettext('Existing KPIs')} style={{margin: 0}}>
              {model.kpis.map((k) => (
                <li key={k.id}>
                  <strong>{k.name}</strong>: {names[k.value_measure] || k.value_measure}
                  {k.target.kind === 'measure' ? ` ${gettext('against')} ${names[k.target.measure] || k.target.measure}` : k.target.kind === 'constant' ? ` ${gettext('against')} ${k.target.value}` : ''}{' '}
                  <Button aria-label={`${gettext('Edit')} ${k.name}`} onClick={() => setDraft(kpiToDraft(k))}>{gettext('Edit')}</Button>
                  <Button aria-label={`${gettext('Remove')} ${k.name}`} disabled={busy} onClick={() => run({model: removeKpi(model, k.id)}, `Removed KPI ${k.name}`)}>{gettext('Remove')}</Button>
                </li>))}
            </ul>)}
          <div><Button intent="primary" disabled={(model.measures || []).length === 0} onClick={() => setDraft(emptyKpi())}>{gettext('New KPI')}</Button></div>
          {(model.measures || []).length === 0 ? <div role="note">{gettext('Add a measure first: a KPI reports one.')}</div> : null}
        </>
      ) : (
        <Stack gap="standard">
          <Box sx={grid}>
            <TextField label={gettext('Name')} value={draft.name} onChange={(e) => set({name: e.target.value})} />
            <Select label={gettext('Measure it reports')} value={draft.valueMeasure} options={pick(measureOptions(model), gettext('Choose a measure'))} onChange={(v) => set({valueMeasure: v})} />
            <Select label={gettext('Target is')} value={draft.targetKind} options={[{value: 'measure', label: gettext('another measure')}, {value: 'constant', label: gettext('a number')}, {value: 'none', label: gettext('none: judge the value itself')}]}
              onChange={(v) => set({targetKind: v})} />
            {draft.targetKind === 'measure' ? <Select label={gettext('Target measure')} value={draft.targetMeasure} options={pick(measureOptions(model, draft.valueMeasure), gettext('Choose a measure'))} onChange={(v) => set({targetMeasure: v})} /> : null}
            {draft.targetKind === 'constant' ? <TextField label={gettext('Target number')} value={draft.targetValue} onChange={(e) => set({targetValue: e.target.value})} /> : null}
            <Select label={gettext('Direction')} value={draft.direction} options={DIRECTIONS} onChange={(v) => set({direction: v})} />
            <TextField label={gettext('Good from (attainment)')} value={draft.good} onChange={(e) => set({good: e.target.value})} helperText={gettext('1 means the target is met; with no target it is the value itself.')} />
            <TextField label={gettext('Warning from')} value={draft.warning} onChange={(e) => set({warning: e.target.value})} />
            <TextField label={gettext('Unit')} value={draft.unit} onChange={(e) => set({unit: e.target.value})} />
          </Box>
          <Checkbox label={gettext('Show a trend against the previous period')} checked={draft.trendOn} onChange={(checked) => set({trendOn: Boolean(checked)})} />
          {draft.trendOn ? <TextField label={gettext('Flat within (a fraction of the previous value)')} value={draft.tolerance} onChange={(e) => set({tolerance: e.target.value})} /> : null}
          <TextField label={gettext('Description')} value={draft.description} onChange={(e) => set({description: e.target.value})} />
          <div><Button onClick={() => { setDraft(null); setError(''); }}>{gettext('Back to the list')}</Button></div>
        </Stack>)}
    </Frame>
  );
}
KpiDialog.propTypes = CalculatedMeasuresDialog.propTypes;

export function HierarchiesDialog({open, model, busy, onSave, onClose}) {
  const [draft, setDraft] = useState(null);
  const {error, setError, run} = useSave(model, onSave);
  if (!model) return null;
  const dims = model.dimensions || [];
  const set = (patch) => setDraft((d) => ({...d, ...patch}));
  const setLevel = (i, patch) => setDraft((d) => ({...d, levels: d.levels.map((l, k) => (k === i ? {...l, ...patch} : l))}));
  const save = async () => { if (await run(saveHierarchy(model, draft), `Saved hierarchy ${draft.name.trim()}`)) setDraft(null); };
  return (
    <Frame open={open} title={gettext('Hierarchies')} busy={busy} error={error} onClose={() => { setDraft(null); setError(''); onClose(); }}
      actions={draft ? <Button intent="primary" disabled={busy} onClick={save}>{gettext('Save hierarchy')}</Button> : null}>
      {!draft ? (
        <>
          <p style={{margin: 0}}>{gettext('A dimension can have several hierarchies. A level hierarchy has ordered levels (for example country, region, city); a parent-child hierarchy follows a column that points to its parent (for example an organisation chart). A ragged hierarchy allows members that skip a level.')}</p>
          {listHierarchies(model).length === 0 ? <div role="note">{gettext('No hierarchies yet.')}</div> : (
            <ul aria-label={gettext('Existing hierarchies')} style={{margin: 0}}>
              {listHierarchies(model).map(({dimensionId, dimensionName, hierarchy: h}) => (
                <li key={`${dimensionId}:${h.id}`}>
                  <strong>{h.name}</strong> ({dimensionName}, {h.hierarchy_kind === 'parent_child' ? gettext('parent-child') : `${(h.levels || []).length} ${gettext('levels')}`}{h.ragged ? `, ${gettext('ragged')}` : ''}){' '}
                  <Button aria-label={`${gettext('Edit')} ${h.name}`} onClick={() => setDraft(hierarchyToDraft(dimensionId, h))}>{gettext('Edit')}</Button>
                  <Button aria-label={`${gettext('Remove')} ${h.name}`} disabled={busy} onClick={async () => { await run(removeHierarchy(model, dimensionId, h.id), `Removed hierarchy ${h.name}`); }}>{gettext('Remove')}</Button>
                </li>))}
            </ul>)}
          <div><Button intent="primary" disabled={dims.length === 0} onClick={() => setDraft(emptyHierarchy(dims[0]))}>{gettext('New hierarchy')}</Button></div>
          {dims.length === 0 ? <div role="note">{gettext('Add a dimension first: a hierarchy belongs to one.')}</div> : null}
        </>
      ) : (
        <Stack gap="standard">
          <Box sx={grid}>
            <Select label={gettext('Dimension')} value={draft.dimensionId} disabled={Boolean(draft.existing)} options={dims.map((d) => ({value: d.id, label: d.name}))} onChange={(v) => set({dimensionId: v})} />
            <TextField label={gettext('Name')} value={draft.name} onChange={(e) => set({name: e.target.value})} />
            <Select label={gettext('Kind')} value={draft.kind} options={[{value: 'level', label: gettext('Levels')}, {value: 'parent_child', label: gettext('Parent-child')}]} onChange={(v) => set({kind: v})} />
          </Box>
          <Checkbox label={gettext('Ragged: members may skip a level')} checked={draft.ragged} onChange={(checked) => set({ragged: Boolean(checked)})} />
          {draft.kind === 'level' ? (
            <Stack gap="compact">
              <strong>{gettext('Levels, top to bottom')}</strong>
              {draft.levels.map((l, i) => (
                <Box key={i} sx={{display: 'flex', gap: '8px', alignItems: 'flex-end', flexWrap: 'wrap'}}>
                  <TextField label={`${gettext('Level')} ${i + 1} ${gettext('name')}`} value={l.name} onChange={(e) => setLevel(i, {name: e.target.value})} />
                  <TextField label={`${gettext('Level')} ${i + 1} ${gettext('column')}`} value={l.column} onChange={(e) => setLevel(i, {column: e.target.value})} />
                  <Select label={`${gettext('Level')} ${i + 1} ${gettext('over time')}`} value={l.relationshipType} options={[{value: 'changing', label: gettext('can change')}, {value: 'fixed', label: gettext('never changes')}]} onChange={(v) => setLevel(i, {relationshipType: v})} />
                  <Button aria-label={`${gettext('Move level')} ${i + 1} ${gettext('up')}`} disabled={i === 0} onClick={() => set({levels: moveLevel(draft.levels, i, -1)})}>↑</Button>
                  <Button aria-label={`${gettext('Move level')} ${i + 1} ${gettext('down')}`} disabled={i === draft.levels.length - 1} onClick={() => set({levels: moveLevel(draft.levels, i, 1)})}>↓</Button>
                  <Button aria-label={`${gettext('Remove level')} ${i + 1}`} disabled={draft.levels.length === 1} onClick={() => set({levels: draft.levels.filter((_x, k) => k !== i)})}>{gettext('Remove')}</Button>
                </Box>))}
              <div><Button onClick={() => set({levels: [...draft.levels, {name: '', column: '', relationshipType: 'changing'}]})}>{gettext('Add a level')}</Button></div>
            </Stack>) : (
            <Box sx={grid}>
              <TextField label={gettext('Child key column')} value={draft.childColumn} onChange={(e) => set({childColumn: e.target.value})} />
              <TextField label={gettext('Parent key column')} value={draft.parentColumn} onChange={(e) => set({parentColumn: e.target.value})} />
              <TextField label={gettext('Name column (optional)')} value={draft.nameColumn} onChange={(e) => set({nameColumn: e.target.value})} />
              <TextField label={gettext('Maximum depth')} value={draft.maxDepth} onChange={(e) => set({maxDepth: e.target.value})} />
            </Box>)}
          <div><Button onClick={() => { setDraft(null); setError(''); }}>{gettext('Back to the list')}</Button></div>
        </Stack>)}
    </Frame>
  );
}
HierarchiesDialog.propTypes = CalculatedMeasuresDialog.propTypes;

export function BridgesDialog({open, model, busy, onSave, onClose}) {
  const [draft, setDraft] = useState(null);
  const {error, setError, run} = useSave(model, onSave);
  if (!model) return null;
  const usages = listUsages(model);
  const set = (patch) => setDraft((d) => ({...d, ...patch}));
  const bridged = usages.filter((u) => u.usage.relationship_kind === 'many_to_many');
  const save = async () => { if (await run(saveBridge(model, draft), `Saved bridge for ${draft.dimensionId}`)) setDraft(null); };
  return (
    <Frame open={open} title={gettext('Many-to-many bridges')} busy={busy} error={error} onClose={() => { setDraft(null); setError(''); onClose(); }}
      actions={draft ? <Button intent="primary" disabled={busy} onClick={save}>{gettext('Save bridge')}</Button> : null}>
      {!draft ? (
        <>
          <p style={{margin: 0}}>{gettext('A bridge table connects facts to dimension members when one fact belongs to several members (for example an order with several tags). The allocation says how a measure is shared so a total is not counted twice.')}</p>
          <Banner status="info">{gettext('Queries that use a bridged dimension are compiled with the choice "leave as it is and flag"; splitting equally or by weight is stored but a query that needs it is refused until the compiler supports it.')}</Banner>
          {bridged.length === 0 ? <div role="note">{gettext('No many-to-many bridges yet.')}</div> : (
            <ul aria-label={gettext('Existing bridges')} style={{margin: 0}}>
              {bridged.map((e) => (
                <li key={`${e.groupId}:${e.dimensionId}`}>
                  <strong>{e.dimensionId}</strong> {gettext('in')} {e.groupName || e.groupId}: {e.usage.bridge ? `${gettext('through')} ${e.usage.bridge.source_id}, ${ALLOCATIONS.find((a) => a.value === e.usage.bridge.allocation)?.label}` : gettext('no bridge table chosen yet')}{' '}
                  <Button aria-label={`${gettext('Edit')} ${e.dimensionId}`} onClick={() => setDraft(e.usage.bridge ? bridgeToDraft(e) : {...emptyBridge(model), groupId: e.groupId, dimensionId: e.dimensionId})}>{gettext('Edit')}</Button>
                  <Button aria-label={`${gettext('Remove')} ${e.dimensionId}`} disabled={busy} onClick={() => run({model: removeBridge(model, e.groupId, e.dimensionId)}, `Removed bridge for ${e.dimensionId}`)}>{gettext('Make it an ordinary relationship')}</Button>
                </li>))}
            </ul>)}
          <div><Button intent="primary" disabled={usages.length === 0} onClick={() => setDraft(emptyBridge(model))}>{gettext('New bridge')}</Button></div>
          {usages.length === 0 ? <div role="note">{gettext('Set up the usage of a dimension by a measure group first (the usage matrix); a bridge belongs to one usage.')}</div> : null}
        </>
      ) : (
        <Stack gap="standard">
          <Box sx={grid}>
            <Select label={gettext('Measure group')} value={draft.groupId} options={pick([...new Map(usages.map((u) => [u.groupId, {value: u.groupId, label: u.groupName || u.groupId}])).values()], gettext('Choose a group'))}
              onChange={(v) => set({groupId: v, dimensionId: ''})} />
            <Select label={gettext('Dimension')} value={draft.dimensionId} options={pick(usages.filter((u) => u.groupId === draft.groupId).map((u) => ({value: u.dimensionId, label: u.dimensionId})), gettext('Choose a dimension'))}
              onChange={(v) => set({dimensionId: v})} />
            <Select label={gettext('Bridge table')} value={draft.sourceId} options={(model.sources || []).map((s) => ({value: s.id, label: s.id}))} onChange={(v) => set({sourceId: v})} />
            <TextField label={gettext('Column with the fact key')} value={draft.factKey} onChange={(e) => set({factKey: e.target.value})} />
            <TextField label={gettext('Column with the dimension key')} value={draft.dimensionKey} onChange={(e) => set({dimensionKey: e.target.value})} />
            <Select label={gettext('Allocation')} value={draft.allocation} options={ALLOCATIONS} onChange={(v) => set({allocation: v})} />
            {draft.allocation === 'weighted_by_measure' ? <TextField label={gettext('Column with the weight')} value={draft.weightField} onChange={(e) => set({weightField: e.target.value})} /> : null}
          </Box>
          <div><Button onClick={() => { setDraft(null); setError(''); }}>{gettext('Back to the list')}</Button></div>
        </Stack>)}
    </Frame>
  );
}
BridgesDialog.propTypes = CalculatedMeasuresDialog.propTypes;
