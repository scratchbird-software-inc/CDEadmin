/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Visual SQL builder (owner direction 2026-11-06, option b; SQLite and
 * DuckDB first, 2026-11-08). Opened from the SQL tab; writes a query into
 * the editor and runs nothing. Every option is shown; the ones this
 * connection lacks are disabled with the reason the engine declares. The
 * server writes the SQL and refuses unavailable options again.
 */

import {useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {TextField, NumberField} from '../primitives/Field';
import {Checkbox, Select} from '../primitives/Choice';
import {MultiSelect} from '../primitives/AdvancedControls';
import {Badge, Banner} from '../feedback/Indicators';
import {Dialog} from '../overlays/Dialog';
import FormReference from '../navigation/FormReference';
import {DDNViewerSurface} from '../integrations/ddn/DDNViewerSurface';
import {
  AGGREGATES, BuilderDraftError, COMPARISONS, GROUPINGS, JOIN_TYPES,
  RANKING_WINDOWS, SET_OPERATORS, WINDOWS, available, columnChoices,
  columnResolver, cteSource, describeFlowStages, emptyColumn, emptyCondition,
  emptyCte, emptyDraft, emptyJoin, emptyOrder, emptySelect, outputColumns,
  UnsupportedInForm, fromModel, relationSource, toModel, toPartialFlowModel, toStageModel, unavailableReason,
} from './sqlBuilderModel';
import {
  ALL_EXPRESSION_KINDS, ConditionTreeEditor, ExpressionEditor, OverEditor,
} from './QueryExprEditors';
import {emptyExpr, emptyGroup, emptyNamedWindow} from './queryExpr';
import {
  ColumnPicker, GatedButton, Row, Section, gated, gatedField, refLabel, removeAt, replaceAt, withStale,
} from './queryBuilderParts';

function requestError(error) {
  return error?.response?.data?.errormsg || error?.message || 'The SQL builder request failed.';
}

function SourcePicker({label, value, sources, onChange}) {
  return <Select size="small" label={label} value={value}
    options={withStale(sources, [value], (stale) => stale.replace(/^(rel|cte):/, ''))}
    onChange={onChange} />;
}
SourcePicker.propTypes = {label: PropTypes.string, value: PropTypes.string,
  sources: PropTypes.array, onChange: PropTypes.func};
function ColumnsPicker({label, value, choices, onChange, disabled=false, helperText}) {
  const offered = withStale(choices, value, refLabel);
  const selected = offered.filter((item) => value.includes(item.value));
  return <MultiSelect label={label} options={offered} value={selected} disabled={disabled}
    helperText={helperText} isOptionEqualToValue={(a, b) => a.value === b.value}
    onChange={(next) => onChange(next.map((item) => item.value))} size="small"
    sx={{minWidth: 260, flex: '1 1 260px'}} />;
}
ColumnsPicker.propTypes = {label: PropTypes.string, value: PropTypes.array, choices: PropTypes.array,
  onChange: PropTypes.func, disabled: PropTypes.bool, helperText: PropTypes.node};

/* A column, an aggregate, a window calculation, or a value. */
function OperandEditor({label, operand, onChange, choices, options, kinds}) {
  const set = (patch) => onChange({...operand, ...patch});
  const kindOptions = [
    {value: 'column', label: 'Column'},
    {value: 'aggregate', ...gated(options, 'aggregate', 'Aggregate')},
    {value: 'window', ...gated(options, 'window', 'Window (OVER)')},
    {value: 'text', label: 'Text value'},
    {value: 'number', label: 'Number value'},
    {value: 'null', label: 'NULL'},
    {value: 'all', label: 'All columns (*)'},
  ].filter((item) => kinds.includes(item.value));
  return <Row>
    <Select size="small" label={`${label} kind`} value={operand.kind} options={kindOptions}
      onChange={(kind) => set({
        kind,
        func: kind === 'window' ? (WINDOWS.includes(operand.func) ? operand.func : 'row_number') :
          (AGGREGATES.includes(operand.func) ? operand.func : 'count'),
        star: kind === 'aggregate' ? operand.star || !operand.column : false,
      })} />
    {operand.kind === 'column' &&
      <ColumnPicker label={label} value={operand.column} choices={choices} onChange={(column) => set({column})} />}
    {operand.kind === 'aggregate' && <>
      <Select size="small" label={`${label} function`} value={operand.func}
        options={AGGREGATES.map((name) => ({value: name, label: name}))}
        onChange={(func) => set({func, star: func === 'count' ? operand.star : false})} />
      {operand.func === 'count' && <Checkbox label="All rows (*)" checked={operand.star}
        onChange={(star) => set({star, distinct: star ? false : operand.distinct})} />}
      {!operand.star && <ColumnPicker label={`${label} argument`} value={operand.column} choices={choices}
        onChange={(column) => set({column})} />}
      {!operand.star && <Checkbox label={gated(options, 'aggregate.distinct', 'Distinct values').label}
        disabled={!available(options, 'aggregate.distinct')} checked={operand.distinct}
        onChange={(distinct) => set({distinct})} />}
    </>}
    {operand.kind === 'window' && <>
      <Select size="small" label={`${label} window function`} value={operand.func}
        options={WINDOWS.map((name) => ({value: name, label: name}))}
        onChange={(func) => set({func, star: func === 'count' ? operand.star : false})} />
      {!RANKING_WINDOWS.includes(operand.func) && <>
        {operand.func === 'count' && <Checkbox label="All rows (*)" checked={operand.star}
          onChange={(star) => set({star, distinct: star ? false : operand.distinct})} />}
        {!operand.star && <ColumnPicker label={`${label} argument`} value={operand.column} choices={choices}
          onChange={(column) => set({column})} />}
        {!operand.star && <Checkbox label={gated(options, 'aggregate.distinct', 'Distinct values').label}
          disabled={!available(options, 'aggregate.distinct')} checked={operand.distinct}
          onChange={(distinct) => set({distinct})} />}
      </>}
      <ColumnsPicker label={`${label} PARTITION BY`} value={operand.partitionBy || []} choices={choices}
        {...gatedField(options, 'window.partition_by')}
        onChange={(partitionBy) => set({partitionBy})} />
      <ColumnPicker label={`${label} window ORDER BY`} value={operand.windowOrderColumn || ''}
        choices={choices} allowEmpty {...gatedField(options, 'window.order_by')}
        onChange={(windowOrderColumn) => set({windowOrderColumn})} />
      {Boolean(operand.windowOrderColumn) &&
        <Select size="small" label={`${label} window ORDER BY direction`}
          value={operand.windowOrderDirection || 'asc'}
          options={[{value: 'asc', label: 'Ascending'}, {value: 'desc', label: 'Descending'}]}
          onChange={(windowOrderDirection) => set({windowOrderDirection})} />}
    </>}
    {(operand.kind === 'text' || operand.kind === 'number') &&
      <TextField size="small" label={`${label} value`} value={operand.value}
        type={operand.kind === 'number' ? 'number' : 'text'}
        onChange={(event) => set({value: event.target.value})} />}
  </Row>;
}
OperandEditor.propTypes = {label: PropTypes.string, operand: PropTypes.object, onChange: PropTypes.func,
  choices: PropTypes.array, options: PropTypes.object, kinds: PropTypes.array};

function ConditionEditor({label, condition, onChange, choices, options, leftKinds, onRemove}) {
  const unary = condition.op === 'IS NULL' || condition.op === 'IS NOT NULL';
  return <Box sx={{display: 'grid', gap: 0.5, borderLeft: '2px solid', borderColor: 'divider', pl: 1}}>
    <OperandEditor label={`${label} left`} operand={condition.left} choices={choices} options={options}
      kinds={leftKinds} onChange={(left) => onChange({...condition, left})} />
    <Row>
      <Select size="small" label={`${label} comparison`} value={condition.op}
        options={COMPARISONS.map((op) => ({value: op, label: op}))}
        onChange={(op) => onChange({...condition, op})} />
      {onRemove && <Button size="small" onClick={onRemove}>Remove</Button>}
    </Row>
    {!unary && <OperandEditor label={`${label} right`} operand={condition.right} choices={choices}
      options={options} kinds={['column', 'text', 'number']}
      onChange={(right) => onChange({...condition, right})} />}
  </Box>;
}
ConditionEditor.propTypes = {label: PropTypes.string, condition: PropTypes.object, onChange: PropTypes.func,
  choices: PropTypes.array, options: PropTypes.object, leftKinds: PropTypes.array, onRemove: PropTypes.func};

function ConditionList({title, label, group, onChange, choices, options, option, leftKinds, newLeft}) {
  return <Section title={title}>
    {group.items.length > 1 && <Select size="small" label={`${label} combine`} value={group.combine}
      options={[{value: 'all', label: 'All must hold (AND)'},
        {value: 'any', ...gated(options, 'where.or', 'Any may hold (OR)')}]}
      onChange={(combine) => onChange({...group, combine})} />}
    {group.items.map((item, index) => <ConditionEditor key={item.key} label={`${label} ${index + 1}`}
      condition={item} choices={choices} options={options} leftKinds={leftKinds}
      onChange={(next) => onChange({...group, items: replaceAt(group.items, index, next)})}
      onRemove={() => onChange({...group, items: removeAt(group.items, index)})} />)}
    <Box><GatedButton options={options} option={option}
      onClick={() => onChange({...group, items: [...group.items, emptyCondition(newLeft)]})}>
      Add condition</GatedButton></Box>
  </Section>;
}
ConditionList.propTypes = {title: PropTypes.string, label: PropTypes.string, group: PropTypes.object,
  onChange: PropTypes.func, choices: PropTypes.array, options: PropTypes.object, option: PropTypes.string,
  leftKinds: PropTypes.array, newLeft: PropTypes.string};

function JoinEditor({label, join, onChange, onRemove, sources, columnsOf, choices, options}) {
  const set = (patch) => onChange({...join, ...patch});
  const shared = (columnsOf(join.source) || []).map((name) => ({value: name, label: name}));
  const plain = join.type === 'cross' || join.type === 'natural';
  return <Box sx={{display: 'grid', gap: 0.5, borderLeft: '2px solid', borderColor: 'divider', pl: 1}}>
    <Row>
      <Select size="small" label={`${label} type`} value={join.type}
        options={JOIN_TYPES.map((item) => ({value: item.value, ...gated(options, `join.${item.value}`, item.label)}))}
        onChange={(type) => set({type})} />
      <SourcePicker label={`${label} source`} value={join.source} sources={sources}
        onChange={(source) => set({source, using: []})} />
      <TextField size="small" label={`${label} alias`} value={join.alias}
        onChange={(event) => set({alias: event.target.value})} />
      <Button size="small" onClick={onRemove}>Remove</Button>
    </Row>
    {!plain && <Row>
      <Select size="small" label={`${label} match`} value={join.mode}
        options={[{value: 'on', label: 'ON condition'},
          {value: 'tree', label: 'ON (nested conditions)'},
          {value: 'using', ...gated(options, 'join.using', 'USING shared columns')}]}
        onChange={(mode) => set({mode})} />
    </Row>}
    {!plain && join.mode === 'on' && <ConditionEditor label={`${label} ON`} condition={join.on}
      choices={choices} options={options} leftKinds={['column']} onChange={(on) => set({on})} />}
    {!plain && join.mode === 'tree' && <ConditionTreeEditor label={`${label} ON`} node={join.onTree || emptyGroup()}
      choices={choices} options={options} onChange={(onTree) => set({onTree})} />}
    {!plain && join.mode === 'using' && <ColumnsPicker label={`${label} USING`} value={join.using}
      choices={shared} onChange={(using) => set({using})} />}
  </Box>;
}
JoinEditor.propTypes = {label: PropTypes.string, join: PropTypes.object, onChange: PropTypes.func,
  onRemove: PropTypes.func, sources: PropTypes.array, columnsOf: PropTypes.func,
  choices: PropTypes.array, options: PropTypes.object};

function GroupEditor({label, group, onChange, choices, options}) {
  const set = (patch) => onChange({...group, ...patch});
  // Every grouping needs GROUP BY itself as well as its own option.
  const choice = (item) => {
    const missing = [...new Set(['group_by', item.option])]
      .find((id) => !available(options, id));
    return {value: item.value, ...(item.option && missing ? gated(options, missing, item.label) :
      {disabled: false, label: item.label})};
  };
  return <Section title="Grouping">
    <Select size="small" label={`${label} grouping`} value={group.kind}
      options={GROUPINGS.map(choice)} onChange={(kind) => set({kind})} />
    {['columns', 'rollup', 'cube'].includes(group.kind) && <ColumnsPicker label={`${label} grouping columns`}
      value={group.columns} choices={choices} onChange={(columns) => set({columns})} />}
    {group.kind === 'grouping_sets' && <>
      {group.sets.map((columns, index) => <Row key={`${label}-set-${index}`}>
        <ColumnsPicker label={`${label} grouping set ${index + 1}`} value={columns} choices={choices}
          helperText={columns.length ? undefined : 'An empty set is the grand total.'}
          onChange={(next) => set({sets: replaceAt(group.sets, index, next)})} />
        <Button size="small" onClick={() => set({sets: removeAt(group.sets, index)})}>Remove</Button>
      </Row>)}
      <Box><Button size="small" onClick={() => set({sets: [...group.sets, []]})}>Add grouping set</Button></Box>
    </>}
  </Section>;
}
GroupEditor.propTypes = {label: PropTypes.string, group: PropTypes.object, onChange: PropTypes.func,
  choices: PropTypes.array, options: PropTypes.object};

/* The named windows (WINDOW clause) of a SELECT and its QUALIFY filter on window results. */
function WindowsPanel({label, select, choices, options, onChange}) {
  const set = (patch) => onChange({...select, ...patch});
  const windows = select.windows || [];
  const names = windows.map((window) => window.name.trim()).filter(Boolean);
  return <Section title="Windows and QUALIFY">
    {windows.map((window, index) => <Box key={index} sx={{display: 'grid', gap: 0.5}}>
      <Row>
        <TextField size="small" label={`${label} window ${index + 1} name`} value={window.name}
          onChange={(event) => set({windows: replaceAt(windows, index, {...window, name: event.target.value})})} />
        <Button size="small" onClick={() => set({windows: removeAt(windows, index)})}>
          Remove window {index + 1}</Button>
      </Row>
      <OverEditor label={`${label} window ${index + 1}`} spec={window} choices={choices} options={options}
        windowNames={names.filter((name) => name !== window.name.trim())}
        onChange={(next) => set({windows: replaceAt(windows, index, {...window, ...next})})} />
    </Box>)}
    <Box><GatedButton options={options} option="window.named"
      onClick={() => set({windows: [...windows, emptyNamedWindow(`w${windows.length + 1}`)]})}>
      Add named window</GatedButton></Box>
    <Box component="small" sx={{color: 'text.secondary'}}>
      QUALIFY filters on window results; a window function is never allowed in WHERE or HAVING.</Box>
    {available(options, 'qualify') ?
      <ConditionTreeEditor label={`${label} QUALIFY`} node={select.qualify || emptyGroup()} choices={choices}
        options={options} allowWindow onChange={(qualify) => set({qualify})} /> :
      <Box component="small" sx={{color: 'text.secondary'}}>{unavailableReason(options, 'qualify')}</Box>}
  </Section>;
}
WindowsPanel.propTypes = {label: PropTypes.string, select: PropTypes.object, choices: PropTypes.array,
  options: PropTypes.object, onChange: PropTypes.func};

function SelectEditor({label, select, onChange, scope}) {
  const {options, sources, columnsOf} = scope;
  const set = (patch) => onChange({...select, ...patch});
  const choices = useMemo(() => columnChoices(select, columnsOf), [select, columnsOf]);
  return <Box sx={{display: 'grid', gap: 1}}>
    <Section title="FROM">
      <Row>
        <SourcePicker label={`${label} FROM`} value={select.source} sources={sources}
          onChange={(source) => set({source})} />
        <TextField size="small" label={`${label} alias`} value={select.alias}
          onChange={(event) => set({alias: event.target.value})} />
      </Row>
      {select.joins.map((join, index) => <JoinEditor key={join.key} label={`${label} join ${index + 1}`}
        join={join} sources={sources} columnsOf={columnsOf} choices={choices} options={options}
        onChange={(next) => set({joins: replaceAt(select.joins, index, next)})}
        onRemove={() => set({joins: removeAt(select.joins, index)})} />)}
      <Box><GatedButton options={options} disabled={!JOIN_TYPES.some((item) => available(options, `join.${item.value}`))}
        onClick={() => set({joins: [...select.joins, emptyJoin(select.source)]})}>Add join</GatedButton></Box>
    </Section>
    <Section title="Columns">
      <Row>
        <Checkbox label={gated(options, 'distinct', 'DISTINCT').label} checked={select.distinct}
          disabled={!available(options, 'distinct')} onChange={(distinct) => set({distinct})} />
        <ColumnsPicker label={`${label} DISTINCT ON`} value={select.distinctOn} choices={choices}
          {...gatedField(options, 'distinct_on')} onChange={(distinctOn) => set({distinctOn})} />
      </Row>
      {select.columns.length === 0 && <Box component="small" sx={{color: 'text.secondary'}}>
        No columns chosen: every column (*) is read.</Box>}
      {select.columns.map((column, index) => <Row key={column.key}>
        {column.kind === 'expr' ? <ExpressionEditor label={`${label} column ${index + 1}`} node={column.expr}
          choices={choices} options={options} kinds={ALL_EXPRESSION_KINDS}
          windowNames={(select.windows || []).map((window) => window.name.trim()).filter(Boolean)}
          onChange={(expr) => set({columns: replaceAt(select.columns, index, {...column, expr})})} /> :
          <OperandEditor label={`${label} column ${index + 1}`} operand={column} choices={choices}
            options={options} kinds={['column', 'aggregate', 'window', 'text', 'number', 'null', 'all']}
            onChange={(next) => set({columns: replaceAt(select.columns, index, {...column, ...next})})} />}
        {column.kind !== 'all' && <TextField size="small" label={`${label} column ${index + 1} alias`}
          value={column.alias} onChange={(event) => set({columns: replaceAt(select.columns, index,
            {...column, alias: event.target.value})})} />}
        <Button size="small" onClick={() => set({columns: removeAt(select.columns, index)})}>Remove</Button>
      </Row>)}
      <Row>
        <Button size="small" onClick={() => set({columns: [...select.columns, emptyColumn()]})}>
          Add column</Button>
        <Button size="small" onClick={() => set({columns: [...select.columns,
          {...emptyColumn('expr'), expr: emptyExpr('column')}]})}>Add expression</Button>
      </Row>
    </Section>
    <ConditionList title="WHERE" label={`${label} condition`} group={select.where} choices={choices}
      options={options} option="where" leftKinds={['column']} newLeft="column"
      onChange={(where) => set({where})} />
    <GroupEditor label={label} group={select.group} choices={choices} options={options}
      onChange={(group) => set({group})} />
    <ConditionList title="HAVING" label={`${label} HAVING`} group={select.having} choices={choices}
      options={options} option="having" leftKinds={['aggregate', 'column']} newLeft="aggregate"
      onChange={(having) => set({having})} />
    <Section title="More filters (nested AND / OR)">
      <ConditionTreeEditor label={`${label} filter`} node={select.filter || emptyGroup()} choices={choices}
        options={options} onChange={(filter) => set({filter})} />
      <ConditionTreeEditor label={`${label} HAVING group`} node={select.havingTree || emptyGroup()} choices={choices}
        options={options} allowAggregate onChange={(havingTree) => set({havingTree})} />
    </Section>
    <WindowsPanel label={label} select={select} choices={choices} options={options} onChange={onChange} />
  </Box>;
}
SelectEditor.propTypes = {label: PropTypes.string, select: PropTypes.object, onChange: PropTypes.func,
  scope: PropTypes.object};

function CompoundEditor({label, compound, onChange, scope}) {
  const {options, columnsOf} = scope;
  const set = (patch) => onChange({...compound, ...patch});
  const firstOperator = SET_OPERATORS.find((item) => available(options, `set.${item.value}`));
  // ORDER BY: a single SELECT orders by its columns; a set operation by
  // the names of its result columns.
  const orderChoices = useMemo(() => {
    const names = outputColumns(compound, columnsOf).map((name) =>
      ({value: JSON.stringify([name]), label: name}));
    if(compound.selects.length > 1) return names;
    const qualified = columnChoices(compound.selects[0], columnsOf);
    return [...qualified, ...names.filter((item) => !qualified.some((other) => other.value === item.value))];
  }, [compound, columnsOf]);
  return <Box sx={{display: 'grid', gap: 1}}>
    {compound.selects.map((select, index) => <Box key={select.key} sx={{display: 'grid', gap: 1}}>
      {index > 0 && <Row>
        <Select size="small" label={`${label} set operation ${index}`} value={compound.operators[index - 1]}
          options={SET_OPERATORS.map((item) => ({value: item.value,
            ...gated(options, `set.${item.value}`, item.label)}))}
          onChange={(operator) => set({operators: replaceAt(compound.operators, index - 1, operator)})} />
        <Button size="small" onClick={() => set({selects: removeAt(compound.selects, index),
          operators: removeAt(compound.operators, index - 1)})}>Remove this SELECT</Button>
      </Row>}
      <SelectEditor label={compound.selects.length > 1 ? `${label} SELECT ${index + 1}` : label}
        select={select} scope={scope}
        onChange={(next) => set({selects: replaceAt(compound.selects, index, next)})} />
    </Box>)}
    <Box><GatedButton options={options} disabled={!firstOperator}
      onClick={() => set({selects: [...compound.selects, emptySelect(compound.selects[0].source)],
        operators: [...compound.operators, firstOperator.value]})}>
      Add SELECT (UNION, INTERSECT, EXCEPT)</GatedButton></Box>
    <Section title="ORDER BY, LIMIT and OFFSET">
      {compound.order.map((item, index) => <Row key={item.key}>
        <OperandEditor label={`${label} order ${index + 1}`} operand={item.operand} choices={orderChoices}
          options={options} kinds={['column', 'aggregate']}
          onChange={(operand) => set({order: replaceAt(compound.order, index, {...item, operand})})} />
        <Select size="small" label={`${label} order ${index + 1} direction`} value={item.direction}
          options={[{value: 'asc', label: 'Ascending'}, {value: 'desc', label: 'Descending'}]}
          onChange={(direction) => set({order: replaceAt(compound.order, index, {...item, direction})})} />
        <Select size="small" label={`${label} order ${index + 1} NULLs`}
          value={item.nulls} {...gatedField(options, 'order_by.nulls')}
          options={[{value: '', label: 'Engine default'}, {value: 'first', label: 'NULLS FIRST'},
            {value: 'last', label: 'NULLS LAST'}]}
          onChange={(nulls) => set({order: replaceAt(compound.order, index, {...item, nulls})})} />
        <Button size="small" onClick={() => set({order: removeAt(compound.order, index)})}>Remove</Button>
      </Row>)}
      <Box><GatedButton options={options} option="order_by"
        onClick={() => set({order: [...compound.order, emptyOrder()]})}>Add sort column</GatedButton></Box>
      <Row>
        <NumberField size="small" label={`${label} LIMIT`} value={compound.limit}
          {...gatedField(options, 'limit')} inputProps={{min: 0, step: 1}}
          onChange={(event) => set({limit: event.target.value})} />
        <NumberField size="small" label={`${label} OFFSET`} value={compound.offset}
          inputProps={{min: 0, step: 1}} {...(available(options, 'offset') ?
            {disabled: !String(compound.limit).trim(), helperText: 'OFFSET needs LIMIT.'} :
            gatedField(options, 'offset'))}
          onChange={(event) => set({offset: event.target.value})} />
      </Row>
    </Section>
  </Box>;
}
CompoundEditor.propTypes = {label: PropTypes.string, compound: PropTypes.object, onChange: PropTypes.func,
  scope: PropTypes.object};

function sourceOptions(relations, ctes) {
  return [...relations.map((item) => ({value: relationSource(item.path),
    label: `${item.path.join('.')} (${item.kind})`})),
  ...ctes.map((cte) => ({value: cteSource(cte.name), label: `${cte.name} (WITH)`}))];
}

export default function SqlBuilderDialog({open, onClose, post, onInsert, onApply, initialModel, title = 'Build a query'}) {
  const [info, setInfo] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const [preview, setPreview] = useState('');
  const [ddnFlow, setDdnFlow] = useState(null);
  const [focusedStage, setFocusedStage] = useState('__query__');
  const [stagePreview, setStagePreview] = useState(null);
  const [showSystemObjects, setShowSystemObjects] = useState(false);
  const [busy, setBusy] = useState(false);
  const [importText, setImportText] = useState('');
  const [importNote, setImportNote] = useState(null);
  // The dialog shows errors above the form; after a click at the bottom of
  // a long form, bring the message into view.
  const top = useRef(null);
  const stageRefs = useRef(new Map());
  useEffect(() => {
    if(error || loadError) top.current?.scrollIntoView?.({block: 'nearest'});
  }, [error, loadError]);
  useEffect(() => {
    if(!open) return undefined;
    let active = true;
    setInfo(null); setLoadError(''); setError(''); setPreview(''); setImportNote(null); setImportText('');
    setDdnFlow(null); setStagePreview(null); setFocusedStage('__query__');
    setShowSystemObjects(false);
    post({action: 'sql_builder', request: {operation: 'options'}})
      .then((result) => {
        if(!active) return;
        setInfo(result);
        const first = result?.relations?.find((item) => !item.system_object) || result?.relations?.[0];
        const blank = emptyDraft(first ? relationSource(first.path) : '');
        if(!initialModel) { setDraft(blank); return; }
        try {
          setDraft(fromModel(initialModel));
        } catch(failure) {
          if(!(failure instanceof UnsupportedInForm)) throw failure;
          setDraft(blank);
          setImportNote({status: 'warning', text: `The form cannot edit this saved query: ${failure.message} ` +
            'Applying a new query here replaces it.'});
        }
      })
      .catch((failure) => {if(active) setLoadError(requestError(failure));});
    return () => {active = false;};
  }, [open]);
  const options = info?.options || {};
  const relations = info?.relations || [];
  const visibleRelations = useMemo(
    () => relations.filter((item) => showSystemObjects || !item.system_object),
    [relations, showSystemObjects]
  );
  const ctes = draft?.ctes || [];
  const columnsOf = useMemo(() => columnResolver(relations, ctes), [relations, ctes]);
  const flowStages = useMemo(() => describeFlowStages(draft), [draft]);
  const scopeFor = (visible) => ({options, columnsOf, sources: sourceOptions(visibleRelations, visible)});
  const named = ctes.filter((cte) => cte.name.trim());
  const focusStage = (stageKey) => {
    setFocusedStage(stageKey);
    const node = stageRefs.current.get(stageKey);
    node?.scrollIntoView?.({block: 'nearest', behavior: 'smooth'});
  };
  const renderDdnFlow = async () => {
    if(!draft) return;
    setError('');
    setBusy(true);
    try {
      const model = toPartialFlowModel(draft);
      const rendered = await post({action: 'sql_builder', request: {operation: 'ddn', model}});
      setDdnFlow(rendered);
    } catch(failure) {
      setError(requestError(failure));
    } finally {
      setBusy(false);
    }
  };
  const previewStage = async (stage) => {
    if(!draft) return;
    setError('');
    let model;
    try {
      model = toStageModel(draft, stage);
    } catch(failure) {
      setError(failure instanceof BuilderDraftError ? failure.message :
        `The stage could not be read: ${failure.message}`);
      return;
    }
    setBusy(true);
    try {
      const result = await post({
        action: 'sql_builder',
        request: {operation: 'preview_stage', model, stage, limit: 50},
      });
      setStagePreview(result);
    } catch(failure) {
      setError(requestError(failure));
    } finally {
      setBusy(false);
    }
  };
  const explain = async () => {
    setError('');
    let model;
    try {
      model = toModel(draft);
    } catch(failure) {
      setError(failure instanceof BuilderDraftError ? failure.message : `The form could not be read: ${failure.message}`);
      return;
    }
    setBusy(true);
    try {
      const result = await post({action: 'sql_builder', request: {operation: 'explain', model}});
      setStagePreview({...result, stage: 'Plan'});
    } catch(failure) {
      setError(requestError(failure));
    } finally {
      setBusy(false);
    }
  };
  const write = async () => {
    setError('');
    let model;
    try {
      model = toModel(draft);
    } catch(failure) {
      setError(failure instanceof BuilderDraftError ? failure.message :
        `The form could not be read: ${failure.message}`);
      return null;
    }
    setBusy(true);
    try {
      return await post({action: 'sql_builder', request: {operation: 'source', model}});
    } catch(failure) {
      setError(requestError(failure));
      return null;
    } finally {
      setBusy(false);
    }
  };
  const showPreview = async () => {
    const written = await write();
    if(written) setPreview(written.source);
  };
  const importSql = async () => {
    setError('');
    setBusy(true);
    try {
      const result = await post({action: 'sql_builder', request: {operation: 'parse', sql: importText}});
      if(result.fidelity === 'none' || !result.model) {
        setImportNote({status: 'error', text: `This SQL cannot be read into the form: ${result.reason || 'it is not supported.'}`});
        return;
      }
      try {
        setDraft(fromModel(result.model));
      } catch(failure) {
        if(!(failure instanceof UnsupportedInForm)) throw failure;
        setImportNote({status: 'warning', text: `The SQL was read, but the form cannot edit it: ${failure.message}`});
        return;
      }
      const losses = (result.losses || []).map((item) => item.detail || String(item)).join(' ');
      setImportNote({status: result.fidelity === 'exact' ? 'info' : 'warning',
        text: result.fidelity === 'exact' ? 'The SQL was read into the form without loss.' :
          `The SQL was read with some loss. ${losses}`});
      setPreview('');
    } catch(failure) {
      setError(requestError(failure));
    } finally {
      setBusy(false);
    }
  };
  const apply = async () => {
    const written = await write();
    if(!written) return;
    onApply({model: toModel(draft), source: written.source, languageProfile: written.language_profile});
    onClose();
  };
  const insert = async () => {
    const written = await write();
    if(!written) return;
    onInsert({source: written.source, languageProfile: written.language_profile});
    onClose();
  };
  const setCte = (index, next) => setDraft((current) => ({...current, ctes: replaceAt(current.ctes, index, next)}));
  return <Dialog open={open} title={title} size="large" busy={busy}
    onClose={() => !busy && onClose()} validationError={error || loadError}
    actions={<>
      <Button disabled={busy} onClick={onClose}>Cancel</Button>
      <Button disabled={busy || !draft} onClick={showPreview}>Preview SQL</Button>
      {info?.explain && <Button disabled={busy || !draft} onClick={explain}>Explain</Button>}
      {onApply ? <Button intent="primary" loading={busy} disabled={!draft} onClick={apply}>Use this query</Button> :
        <Button intent="primary" loading={busy} disabled={!draft} onClick={insert}>Insert into editor</Button>}
    </>}>
    <div ref={top} />
    <FormReference formKey="sql-builder" />
    {!info && !loadError && <Box component="p">Reading this connection&apos;s options and tables…</Box>}
    {info && draft && <Box sx={{display: 'grid', gap: 1}}>
      <Box component="p" sx={{m: 0}}>
        The query is written in this connection&apos;s SQL and put in the editor; nothing is run unless
        you request a bounded stage preview. Options this connection lacks are disabled with the reason
        {info.runtime_version ? ` (runtime ${info.runtime_version})` : ''}.
      </Box>
      {importNote && <Banner status={importNote.status}>{importNote.text}</Banner>}
      <Box component="details" aria-label="Read existing SQL">
        <summary>Read existing SQL into the form</summary>
        <Box sx={{display: 'grid', gap: 0.5, mt: 0.5}}>
          <TextField size="small" label="SQL to read" multiline minRows={3} value={importText}
            onChange={(event) => setImportText(event.target.value)} />
          <Box><Button size="small" disabled={busy || !importText.trim()} onClick={importSql}>Read into form</Button></Box>
        </Box>
      </Box>
      <Box component="details" aria-label="Options for this connection">
        <summary>Options for this connection</summary>
        <Box component="ul" sx={{m: 0, pl: 3}}>
          {Object.entries(options).map(([id, entry]) => <Box component="li" key={id}
            data-option={id} data-available={entry.available ? 'true' : 'false'}
            sx={{color: entry.available ? 'text.primary' : 'text.disabled'}}>
            {entry.label}{entry.available ? '' : ` — ${entry.reason}`}
          </Box>)}
        </Box>
      </Box>
      <Row>
        <Checkbox label="Show system objects" checked={showSystemObjects}
          onChange={(next) => setShowSystemObjects(next)} />
      </Row>
      {visibleRelations.length === 0 && <Box component="p" sx={{m: 0}}>
        {relations.length > 0
          ? 'No user tables or views are listed (enable "Show system objects" to browse system relations).'
          : 'This connection\u2019s catalog lists no tables or views.'}</Box>}
      <Section title="Query & CTE Dataflow">
        <Row>
          <Box role="group" aria-label="Query dataflow stages"
            sx={{display: 'flex', gap: 0.75, flexWrap: 'wrap', alignItems: 'center', flex: 1}}>
            {flowStages.map((stage) => <Button key={stage.key} size="small"
              intent={focusedStage === stage.key ? 'primary' : 'neutral'}
              onClick={() => focusStage(stage.key)}>
              {stage.label}
              {stage.joins > 0 ? ` · ${stage.joins} join${stage.joins === 1 ? '' : 's'}` : ''}
              {stage.selectBranches > 1 ? ` · ${stage.selectBranches} branches` : ''}
              {stage.recursive ? ' · RECURSIVE' : ''}
              {stage.cycle ? ' · CYCLE' : ''}
              {stage.materialized ? ` · ${stage.materialized}` : ''}
            </Button>)}
          </Box>
          <Button size="small" disabled={busy} onClick={renderDdnFlow}>
            {ddnFlow ? 'Refresh DDN dataflow' : 'Render DDN dataflow'}
          </Button>
          {ddnFlow && <Button size="small" disabled={busy} onClick={() => setDdnFlow(null)}>
            Hide diagram
          </Button>}
        </Row>
        {(ddnFlow?.fanout_warnings || []).map((warning, idx) => <Banner key={`${warning.code}-${idx}`}
          status={warning.severity === 'warning' ? 'warning' : 'info'}>
          {warning.stage ? `${warning.stage}: ${warning.detail}` : warning.detail}
        </Banner>)}
        {ddnFlow?.files && <Box aria-label="Query DDN dataflow"
          sx={{height: 260, border: '1px solid', borderColor: 'divider'}}>
          <DDNViewerSurface snapshot={ddnFlow} entry={ddnFlow.entry} view={ddnFlow.view}
            showViewSelector={false} />
        </Box>}
      </Section>
      <Section title="WITH (common table expressions)">
        <Checkbox label={gated(options, 'cte.recursive', 'RECURSIVE').label} checked={draft.recursive}
          disabled={!available(options, 'cte.recursive') || ctes.length === 0}
          onChange={(recursive) => setDraft((current) => ({...current, recursive}))} />
        {ctes.map((cte, index) => {
          // A CTE reads the ones before it; a recursive one also reads itself.
          const visible = named.filter((other, position) => position < index ||
            (draft.recursive && other.key === cte.key));
          return <Box key={cte.key}
            ref={(el) => {
              if(el) stageRefs.current.set(cte.key, el);
              else stageRefs.current.delete(cte.key);
            }}
            sx={{display: 'grid', gap: 1, borderLeft: '3px solid',
              borderColor: focusedStage === cte.key ? 'secondary.main' : 'primary.main', pl: 1}}>
            <Row>
              <TextField size="small" required label={`CTE ${index + 1} name`} value={cte.name}
                onChange={(event) => setCte(index, {...cte, name: event.target.value})} />
              <TextField size="small" label={`CTE ${index + 1} column names`} value={cte.columns}
                helperText="Optional, separated by commas."
                onChange={(event) => setCte(index, {...cte, columns: event.target.value})} />
              <Select size="small" label={`CTE ${index + 1} materialization`}
                value={cte.materialized} {...gatedField(options, 'cte.materialized')}
                options={[{value: '', label: 'Engine decides'}, {value: 'yes', label: 'MATERIALIZED'},
                  {value: 'no', label: 'NOT MATERIALIZED'}]}
                onChange={(materialized) => setCte(index, {...cte, materialized})} />
              <Button size="small" disabled={busy || !cte.name.trim()}
                onClick={() => previewStage(cte.name.trim())}>Preview stage rows</Button>
              <Button size="small" onClick={() => setDraft((current) => ({...current,
                ctes: removeAt(current.ctes, index),
                recursive: current.ctes.length > 1 && current.recursive}))}>Remove</Button>
            </Row>
            {draft.recursive && <Row>
              <Checkbox label={gated(options, 'cte.cycle', 'CYCLE detection').label}
                checked={Boolean(cte.cycleEnabled)} disabled={!available(options, 'cte.cycle')}
                onChange={(cycleEnabled) => setCte(index, {...cte, cycleEnabled})} />
              {cte.cycleEnabled && available(options, 'cte.cycle') && <>
                <TextField size="small" required label={`CTE ${index + 1} CYCLE columns`}
                  value={cte.cycleColumns || ''}
                  helperText="Columns checked for cycles, separated by commas."
                  onChange={(event) => setCte(index, {...cte, cycleColumns: event.target.value})} />
                <TextField size="small" required label={`CTE ${index + 1} CYCLE SET column`}
                  value={cte.cycleSetColumn || ''}
                  onChange={(event) => setCte(index, {...cte, cycleSetColumn: event.target.value})} />
                <TextField size="small" required label={`CTE ${index + 1} CYCLE USING column`}
                  value={cte.cycleUsingColumn || ''}
                  onChange={(event) => setCte(index, {...cte, cycleUsingColumn: event.target.value})} />
              </>}
            </Row>}
            <CompoundEditor label={cte.name.trim() || `CTE ${index + 1}`} compound={cte.query}
              scope={scopeFor(visible)} onChange={(query) => setCte(index, {...cte, query})} />
          </Box>;
        })}
        <Box><GatedButton options={options} option="cte"
          onClick={() => setDraft((current) => ({...current, ctes: [...current.ctes,
            emptyCte(`cte${current.ctes.length + 1}`, current.query.selects[0].source)]}))}>
          Add common table expression</GatedButton></Box>
      </Section>
      <Box ref={(el) => {
        if(el) stageRefs.current.set('__query__', el);
        else stageRefs.current.delete('__query__');
      }}>
        <Section title="Query">
          <Row>
            <Button size="small" disabled={busy} onClick={() => previewStage('__query__')}>
              Preview query rows
            </Button>
          </Row>
          <CompoundEditor label="Query" compound={draft.query} scope={scopeFor(named)}
            onChange={(query) => setDraft((current) => ({...current, query}))} />
        </Section>
      </Box>
      {stagePreview && <Box aria-label="Stage preview" sx={{border: '1px solid', borderColor: 'divider',
        p: 1, display: 'grid', gap: 1}}>
        <Row>
          <Box component="strong">
            Stage preview: {stagePreview.stage === '__query__' ? 'Final Query' : stagePreview.stage}
          </Box>
          <Badge status={stagePreview.truncated ? 'warning' : 'info'}
            label={`${stagePreview.row_count ?? (stagePreview.rows || []).length} row(s)${stagePreview.truncated ? ' (capped)' : ''}`} />
          <Button size="small" onClick={() => setStagePreview(null)}>Close stage preview</Button>
        </Row>
        {stagePreview.source && <Box component="pre" sx={{m: 0, p: 0.75, bgcolor: 'action.hover',
          fontSize: '0.75rem', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere'}}>{stagePreview.source}</Box>}
        <Box sx={{overflowX: 'auto'}}>
          <Box component="table" role="table" aria-label="Stage preview rows"
            sx={{width: '100%', borderCollapse: 'collapse', fontSize: '0.8125rem'}}>
            <Box component="thead">
              <Box component="tr">
                {(stagePreview.columns || []).map((col, idx) => <Box key={`${col.name || idx}-${idx}`}
                  component="th" scope="col"
                  sx={{textAlign: 'left', borderBottom: '1px solid', borderColor: 'divider', p: 0.5}}>
                  {col.name || String(col)}
                </Box>)}
              </Box>
            </Box>
            <Box component="tbody">
              {(stagePreview.rows || []).map((row, rIdx) => <Box key={rIdx} component="tr">
                {(Array.isArray(row) ? row : []).map((cell, cIdx) => <Box key={cIdx} component="td"
                  sx={{borderBottom: '1px solid', borderColor: 'divider', p: 0.5}}>
                  {cell === null || cell === undefined ? <em>NULL</em> : String(cell)}
                </Box>)}
              </Box>)}
            </Box>
          </Box>
        </Box>
      </Box>}
      {preview && <Box component="pre" aria-label="SQL preview" sx={{m: 0, p: 1, border: '1px solid',
        borderColor: 'divider', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere'}}>{preview}</Box>}
    </Box>}
  </Dialog>;
}

SqlBuilderDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  post: PropTypes.func.isRequired,
  onInsert: PropTypes.func,
  onApply: PropTypes.func,
  initialModel: PropTypes.object,
  title: PropTypes.string,
};
