/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Forms for the expressions, conditions and windows of the query builder
 * (docs/ANALYTICS_MODULE.md SQ-03, SQ-04, SQ-09, SQ-10, SQ-15). They edit the
 * draft nodes of queryExpr.js; an option the connection lacks is disabled with
 * the reason it declares. No form holds JSON or SQL text.
 */

import PropTypes from 'prop-types';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {TextField} from '../primitives/Field';
import {Checkbox, Select} from '../primitives/Choice';
import {available} from './sqlBuilderModel';
import {
  ColumnPicker, GatedButton, Row, Section, gated, removeAt, replaceAt,
} from './queryBuilderParts';
import {
  AGGREGATE_FUNCTIONS, ARITHMETIC, CAST_TYPES, COMPARES, CONDITION_KINDS, ENGINE_FUNCTIONS, EXPRESSION_KINDS,
  FRAME_BOUNDS, FRAME_EXCLUDES, FRAME_UNITS, PARAM_TYPES, RANK_EXTRA, RANKING, VALUE_WINDOWS, WINDOW_FUNCTIONS,
  emptyCondition, emptyExpr, emptyFrame, emptyOrderItem, functionArguments, resize,
} from './queryExpr';

const WORDS = {
  unbounded_preceding: 'Unbounded preceding', preceding: 'Rows or values preceding', current_row: 'Current row',
  following: 'Rows or values following', unbounded_following: 'Unbounded following',
  no_others: 'No others', group: 'Current group', ties: 'Ties',
};

function kindOptions(kinds, options) {
  return EXPRESSION_KINDS.filter((item) => kinds.includes(item.value)).map((item) => {
    const option = {function: 'function', cast: 'cast', aggregate: 'aggregate', window: 'window'}[item.value];
    return {value: item.value, ...(option ? gated(options, option, item.label) : {label: item.label})};
  });
}

export const ALL_EXPRESSION_KINDS = EXPRESSION_KINDS.map((item) => item.value);
export const FILTER_KINDS = ALL_EXPRESSION_KINDS.filter((kind) => kind !== 'window' && kind !== 'aggregate');
export const HAVING_KINDS = ALL_EXPRESSION_KINDS.filter((kind) => kind !== 'window');

/* One expression of any kind; a part that is itself an expression is edited by this same form, one level in. */
export function ExpressionEditor({label, node, onChange, choices, options, kinds = ALL_EXPRESSION_KINDS, windowNames = [],
  depth = 0}) {
  const set = (patch) => onChange({...node, ...patch});
  const child = (key, name, childKinds = kinds) => <ExpressionEditor label={`${label} ${name}`} node={node[key]}
    choices={choices} options={options} kinds={childKinds} windowNames={windowNames} depth={depth + 1}
    onChange={(next) => set({[key]: next})} />;
  const noWindow = kinds.filter((kind) => kind !== 'window');
  const list = (key, name, minimum, kindsForList = noWindow) => <Box sx={{display: 'grid', gap: 0.5, pl: 1,
    borderLeft: '2px solid', borderColor: 'divider'}}>
    {node[key].map((item, index) => <Row key={index}>
      <ExpressionEditor label={`${label} ${name} ${index + 1}`} node={item} choices={choices} options={options}
        kinds={kindsForList} windowNames={windowNames} depth={depth + 1}
        onChange={(next) => set({[key]: replaceAt(node[key], index, next)})} />
      {node[key].length > minimum && <Button size="small"
        onClick={() => set({[key]: removeAt(node[key], index)})}>Remove {name} {index + 1}</Button>}
    </Row>)}
    <Box><Button size="small" onClick={() => set({[key]: [...node[key], emptyExpr('value')]})}>Add {name}</Button></Box>
  </Box>;
  return <Box sx={{display: 'grid', gap: 0.5, minWidth: 0}}>
    <Row>
      <Select size="small" label={`${label} kind`} value={node.kind} options={kindOptions(kinds, options)}
        onChange={(kind) => onChange(emptyExpr(kind))} />
      {node.kind === 'column' && <ColumnPicker label={label} value={node.column} choices={choices}
        onChange={(column) => set({column})} />}
      {node.kind === 'value' && <>
        <Select size="small" label={`${label} value type`} value={node.type}
          options={[{value: 'text', label: 'Text'}, {value: 'number', label: 'Number'},
            {value: 'boolean', label: 'True or false'}, {value: 'null', label: 'NULL'}]}
          onChange={(type) => set({type, value: type === 'boolean' ? 'true' : ''})} />
        {node.type === 'boolean' && <Select size="small" label={`${label} value`} value={String(node.value)}
          options={[{value: 'true', label: 'True'}, {value: 'false', label: 'False'}]}
          onChange={(value) => set({value})} />}
        {(node.type === 'text' || node.type === 'number') && <TextField size="small" label={`${label} value`}
          value={node.value} type={node.type === 'number' ? 'number' : 'text'}
          onChange={(event) => set({value: event.target.value})} />}
      </>}
      {node.kind === 'param' && <>
        <TextField size="small" label={`${label} parameter name`} value={node.name}
          onChange={(event) => set({name: event.target.value})} />
        <Select size="small" label={`${label} parameter type`} value={node.type}
          options={PARAM_TYPES.map((type) => ({value: type, label: type}))} onChange={(type) => set({type})} />
      </>}
      {node.kind === 'binary' && <Select size="small" label={`${label} operator`} value={node.op}
        options={ARITHMETIC.map((op) => ({value: op, label: op}))} onChange={(op) => set({op})} />}
      {node.kind === 'func' && <Select size="small" label={`${label} function`} value={node.name}
        options={ENGINE_FUNCTIONS.map((name) => ({value: name, label: name}))}
        onChange={(name) => set({name, args: resize(node.args, functionArguments(name))})} />}
      {node.kind === 'cast' && <Select size="small" label={`${label} converts to`} value={node.type}
        options={CAST_TYPES.map((type) => ({value: type, label: type}))} onChange={(type) => set({type})} />}
      {node.kind === 'aggregate' && <>
        <Select size="small" label={`${label} aggregate`} value={node.func}
          options={AGGREGATE_FUNCTIONS.map((name) => ({value: name, label: name}))}
          onChange={(func) => set({func, star: func === 'count' ? node.star : false})} />
        {node.func === 'count' && <Checkbox label="All rows (*)" checked={node.star}
          onChange={(star) => set({star, distinct: star ? false : node.distinct, arg: star ? null : node.arg})} />}
        {!node.star && <Checkbox label={gated(options, 'aggregate.distinct', 'Distinct values').label}
          disabled={!available(options, 'aggregate.distinct')} checked={node.distinct}
          onChange={(distinct) => set({distinct})} />}
      </>}
    </Row>
    {depth < 6 && <>
      {node.kind === 'binary' && <>{child('left', 'left', noWindow)}{child('right', 'right', noWindow)}</>}
      {node.kind === 'neg' && child('arg', 'value', noWindow)}
      {node.kind === 'concat' && list('items', 'part', 2)}
      {node.kind === 'coalesce' && list('items', 'value', 2)}
      {node.kind === 'nullif' && <>{child('left', 'first', noWindow)}{child('right', 'second', noWindow)}</>}
      {node.kind === 'cast' && child('arg', 'value', noWindow)}
      {node.kind === 'func' && node.args.map((item, index) => <ExpressionEditor key={index}
        label={`${label} argument ${index + 1}`} node={item} choices={choices} options={options} kinds={noWindow}
        windowNames={windowNames} depth={depth + 1}
        onChange={(next) => set({args: replaceAt(node.args, index, next)})} />)}
      {node.kind === 'aggregate' && !node.star && child('arg', 'argument', noWindow.filter((kind) => kind !== 'aggregate'))}
      {node.kind === 'aggregate' && <Box>{node.filter ?
        <ConditionTreeEditor label={`${label} filter`} node={node.filter} choices={choices} options={options}
          onChange={(filter) => set({filter})} onRemove={() => set({filter: null})} /> :
        <GatedButton options={options} option="aggregate.filter"
          onClick={() => set({filter: {kind: 'group', combine: 'all', negate: false, items: [emptyCondition()]}})}>
          Add FILTER condition</GatedButton>}</Box>}
      {node.kind === 'case' && <CaseEditor label={label} node={node} choices={choices} options={options}
        kinds={noWindow} windowNames={windowNames} depth={depth} onChange={onChange} />}
      {node.kind === 'window' && <WindowCallEditor label={label} node={node} choices={choices} options={options}
        windowNames={windowNames} depth={depth} onChange={onChange} />}
    </>}
  </Box>;
}
ExpressionEditor.propTypes = {label: PropTypes.string, node: PropTypes.object, onChange: PropTypes.func,
  choices: PropTypes.array, options: PropTypes.object, kinds: PropTypes.array, windowNames: PropTypes.array,
  depth: PropTypes.number};

function CaseEditor({label, node, choices, options, kinds, windowNames, depth, onChange}) {
  const set = (patch) => onChange({...node, ...patch});
  const simple = Boolean(node.operand);
  return <Box sx={{display: 'grid', gap: 0.5, pl: 1, borderLeft: '2px solid', borderColor: 'divider'}}>
    <Checkbox label="Compare one value (simple case)" checked={simple}
      onChange={(on) => set({operand: on ? emptyExpr('column') : null,
        whens: node.whens.map((branch) => ({...branch, when: on ? emptyExpr('value') : emptyCondition()}))})} />
    {simple && <ExpressionEditor label={`${label} compared value`} node={node.operand} choices={choices}
      options={options} kinds={kinds} windowNames={windowNames} depth={depth + 1}
      onChange={(operand) => set({operand})} />}
    {node.whens.map((branch, index) => <Box key={index} sx={{display: 'grid', gap: 0.5}}>
      {simple ? <ExpressionEditor label={`${label} when ${index + 1}`} node={branch.when} choices={choices}
        options={options} kinds={kinds} windowNames={windowNames} depth={depth + 1}
        onChange={(when) => set({whens: replaceAt(node.whens, index, {...branch, when})})} /> :
        <ConditionTreeEditor label={`${label} when ${index + 1}`} node={branch.when} choices={choices}
          options={options} onChange={(when) => set({whens: replaceAt(node.whens, index, {...branch, when})})} />}
      <ExpressionEditor label={`${label} then ${index + 1}`} node={branch.then} choices={choices} options={options}
        kinds={kinds} windowNames={windowNames} depth={depth + 1}
        onChange={(then) => set({whens: replaceAt(node.whens, index, {...branch, then})})} />
      {node.whens.length > 1 && <Box><Button size="small"
        onClick={() => set({whens: removeAt(node.whens, index)})}>Remove branch {index + 1}</Button></Box>}
    </Box>)}
    <Row>
      <Button size="small" onClick={() => set({whens: [...node.whens,
        {when: simple ? emptyExpr('value') : emptyCondition(), then: emptyExpr('value')}]})}>Add branch</Button>
      <Checkbox label="Else" checked={Boolean(node.otherwise)}
        onChange={(on) => set({otherwise: on ? emptyExpr('value') : null})} />
    </Row>
    {node.otherwise && <ExpressionEditor label={`${label} else`} node={node.otherwise} choices={choices}
      options={options} kinds={kinds} windowNames={windowNames} depth={depth + 1}
      onChange={(otherwise) => set({otherwise})} />}
  </Box>;
}
CaseEditor.propTypes = {label: PropTypes.string, node: PropTypes.object, choices: PropTypes.array,
  options: PropTypes.object, kinds: PropTypes.array, windowNames: PropTypes.array, depth: PropTypes.number,
  onChange: PropTypes.func};

// -- windows ------------------------------------------------------------
function BoundEditor({label, bound, onChange, ends, options}) {
  const kinds = FRAME_BOUNDS.filter((kind) => (ends === 'start' ? kind !== 'unbounded_following' : kind !== 'unbounded_preceding'));
  return <Row>
    <Select size="small" label={label} value={bound.kind} options={kinds.map((kind) => ({value: kind, label: WORDS[kind]}))}
      onChange={(kind) => onChange({kind, n: kind === 'preceding' || kind === 'following' ? bound.n || '1' : ''})} />
    {(bound.kind === 'preceding' || bound.kind === 'following') && <TextField size="small" label={`${label} distance`}
      type="number" value={bound.n} onChange={(event) => onChange({...bound, n: event.target.value})} />}
  </Row>;
}
BoundEditor.propTypes = {label: PropTypes.string, bound: PropTypes.object, onChange: PropTypes.func,
  ends: PropTypes.string, options: PropTypes.object};

export function FrameEditor({label, frame, onChange, options, ordered}) {
  const set = (patch) => onChange({...frame, ...patch});
  const unitOptions = FRAME_UNITS.map((unit) => {
    const option = unit === 'rows' ? 'window.frame' : `window.frame.${unit}`;
    return {value: unit, ...gated(options, option, unit.toUpperCase())};
  });
  return <Box sx={{display: 'grid', gap: 0.5, pl: 1, borderLeft: '2px solid', borderColor: 'divider'}}>
    <Row>
      <Select size="small" label={`${label} frame unit`} value={frame.unit} options={unitOptions}
        onChange={(unit) => set({unit})} />
      <Select size="small" label={`${label} frame exclude`} value={frame.exclude || ''}
        options={[{value: '', label: 'Exclude nothing'}, ...FRAME_EXCLUDES.map((kind) => ({value: kind,
          ...gated(options, 'window.frame.exclude', `Exclude ${(WORDS[kind] || 'current row').toLowerCase()}`)}))]}
        onChange={(exclude) => set({exclude})} />
    </Row>
    {frame.unit !== 'rows' && !ordered && <Box component="small" sx={{color: 'warning.main'}}>
      A {frame.unit.toUpperCase()} frame needs a window ORDER BY.</Box>}
    <BoundEditor label={`${label} frame start`} bound={frame.start} ends="start" options={options}
      onChange={(start) => set({start})} />
    <Checkbox label="Give an end bound (BETWEEN ... AND ...)" checked={Boolean(frame.end)}
      onChange={(on) => set({end: on ? {kind: 'current_row', n: ''} : null})} />
    {frame.end && <BoundEditor label={`${label} frame end`} bound={frame.end} ends="end" options={options}
      onChange={(end) => set({end})} />}
  </Box>;
}
FrameEditor.propTypes = {label: PropTypes.string, frame: PropTypes.object, onChange: PropTypes.func,
  options: PropTypes.object, ordered: PropTypes.bool};

export function OrderListEditor({label, items, onChange, choices, options, option = 'order_by', nullsOption = 'order_by.nulls'}) {
  return <Box sx={{display: 'grid', gap: 0.5}}>
    {items.map((item, index) => <Row key={index}>
      <ExpressionEditor label={`${label} ${index + 1}`} node={item.expr} choices={choices} options={options}
        kinds={ALL_EXPRESSION_KINDS.filter((kind) => kind !== 'window')} depth={3}
        onChange={(expr) => onChange(replaceAt(items, index, {...item, expr}))} />
      <Select size="small" label={`${label} ${index + 1} direction`} value={item.direction}
        options={[{value: 'asc', label: 'Ascending'}, {value: 'desc', label: 'Descending'}]}
        onChange={(direction) => onChange(replaceAt(items, index, {...item, direction}))} />
      <Select size="small" label={`${label} ${index + 1} nulls`} value={item.nulls || ''}
        options={[{value: '', label: 'Nulls: engine default'},
          {value: 'first', ...gated(options, nullsOption, 'Nulls first')},
          {value: 'last', ...gated(options, nullsOption, 'Nulls last')}]}
        onChange={(nulls) => onChange(replaceAt(items, index, {...item, nulls}))} />
      <Button size="small" onClick={() => onChange(removeAt(items, index))}>Remove {label} {index + 1}</Button>
    </Row>)}
    <Box><GatedButton options={options} option={option}
      onClick={() => onChange([...items, emptyOrderItem()])}>Add {label}</GatedButton></Box>
  </Box>;
}
OrderListEditor.propTypes = {label: PropTypes.string, items: PropTypes.array, onChange: PropTypes.func,
  choices: PropTypes.array, options: PropTypes.object, option: PropTypes.string, nullsOption: PropTypes.string};

/* PARTITION BY, ORDER BY, and the frame of a window call or a named window; `ref` names the window it extends. */
export function OverEditor({label, spec, onChange, choices, options, windowNames}) {
  const set = (patch) => onChange({...spec, ...patch});
  const ordered = spec.order.length > 0;
  return <Box sx={{display: 'grid', gap: 0.5}}>
    {windowNames.length > 0 && <Select size="small" label={`${label} based on window`} value={spec.ref || ''}
      options={[{value: '', label: 'No named window'}, ...windowNames.map((name) => ({value: name,
        ...gated(options, 'window.named', name)}))]} onChange={(ref) => set({ref})} />}
    <Section title={`${label} PARTITION BY`}>
      {spec.partition.map((item, index) => <Row key={index}>
        <ExpressionEditor label={`${label} partition ${index + 1}`} node={item} choices={choices} options={options}
          kinds={ALL_EXPRESSION_KINDS.filter((kind) => kind !== 'window')} depth={3}
          onChange={(next) => set({partition: replaceAt(spec.partition, index, next)})} />
        <Button size="small" onClick={() => set({partition: removeAt(spec.partition, index)})}>
          Remove partition {index + 1}</Button>
      </Row>)}
      <Box><GatedButton options={options} option="window.partition_by"
        onClick={() => set({partition: [...spec.partition, emptyExpr('column')]})}>Add partition</GatedButton></Box>
    </Section>
    <Section title={`${label} ORDER BY`}>
      <OrderListEditor label={`${label} order`} items={spec.order} onChange={(order) => set({order})}
        choices={choices} options={options} option="window.order_by" />
    </Section>
    <Section title={`${label} frame`}>
      {spec.frame ? <>
        <FrameEditor label={label} frame={spec.frame} ordered={ordered} options={options}
          onChange={(frame) => set({frame})} />
        <Box><Button size="small" onClick={() => set({frame: null})}>Remove frame</Button></Box>
      </> : <Box><GatedButton options={options} option="window.frame"
        onClick={() => set({frame: emptyFrame()})}>Add frame</GatedButton></Box>}
    </Section>
  </Box>;
}
OverEditor.propTypes = {label: PropTypes.string, spec: PropTypes.object, onChange: PropTypes.func,
  choices: PropTypes.array, options: PropTypes.object, windowNames: PropTypes.array};

function WindowCallEditor({label, node, choices, options, windowNames, depth, onChange}) {
  const set = (patch) => onChange({...node, ...patch});
  const fn = node.func;
  const noArgument = RANKING.includes(fn) || fn === 'percent_rank' || fn === 'cume_dist' || fn === 'ntile';
  const argKinds = ALL_EXPRESSION_KINDS.filter((kind) => kind !== 'window');
  const functionOptions = WINDOW_FUNCTIONS.map((name) => {
    const option = VALUE_WINDOWS.includes(name) ? 'window.value' : RANK_EXTRA.includes(name) ? 'window.rank_extra' : 'window';
    return {value: name, ...gated(options, option, name)};
  });
  return <Box sx={{display: 'grid', gap: 0.5, pl: 1, borderLeft: '2px solid', borderColor: 'divider'}}>
    <Row>
      <Select size="small" label={`${label} window function`} value={fn} options={functionOptions}
        onChange={(next) => set({func: next, star: next === 'count' ? node.star : false,
          arg: node.arg, offset: '', defaultValue: null, n: '', ignoreNulls: false})} />
      {fn === 'count' && <Checkbox label="All rows (*)" checked={node.star} onChange={(star) => set({star})} />}
      {(fn === 'ntile' || fn === 'nth_value') && <TextField size="small" label={`${label} ${fn === 'ntile' ? 'buckets' : 'n'}`}
        type="number" value={node.n} onChange={(event) => set({n: event.target.value})} />}
      {(fn === 'lag' || fn === 'lead') && <TextField size="small" label={`${label} offset`} type="number"
        value={node.offset} onChange={(event) => set({offset: event.target.value})} />}
      {['lag', 'lead', 'first_value', 'last_value', 'nth_value'].includes(fn) &&
        <Checkbox label={gated(options, 'window.ignore_nulls', 'Ignore nulls').label} checked={node.ignoreNulls}
          disabled={!available(options, 'window.ignore_nulls')} onChange={(ignoreNulls) => set({ignoreNulls})} />}
      {AGGREGATE_FUNCTIONS.includes(fn) && !node.star &&
        <Checkbox label={gated(options, 'aggregate.distinct', 'Distinct values').label} checked={node.distinct}
          disabled={!available(options, 'aggregate.distinct')} onChange={(distinct) => set({distinct})} />}
    </Row>
    {!noArgument && !node.star && <ExpressionEditor label={`${label} argument`} node={node.arg || emptyExpr('column')}
      choices={choices} options={options} kinds={argKinds} windowNames={windowNames} depth={depth + 1}
      onChange={(arg) => set({arg})} />}
    {(fn === 'lag' || fn === 'lead') && <Box>{node.defaultValue ?
      <Box sx={{display: 'grid', gap: 0.5}}>
        <ExpressionEditor label={`${label} default`} node={node.defaultValue} choices={choices} options={options}
          kinds={argKinds} windowNames={windowNames} depth={depth + 1} onChange={(defaultValue) => set({defaultValue})} />
        <Box><Button size="small" onClick={() => set({defaultValue: null})}>Remove default</Button></Box>
      </Box> : <GatedButton options={options} option="window.lag_default"
        onClick={() => set({defaultValue: emptyExpr('value')})}>Add default</GatedButton>}</Box>}
    <OverEditor label={label} spec={node} choices={choices} options={options} windowNames={windowNames}
      onChange={(next) => onChange({...node, ...next})} />
  </Box>;
}
WindowCallEditor.propTypes = {label: PropTypes.string, node: PropTypes.object, choices: PropTypes.array,
  options: PropTypes.object, windowNames: PropTypes.array, depth: PropTypes.number, onChange: PropTypes.func};

// -- conditions ---------------------------------------------------------
export function ConditionTreeEditor({label, node, onChange, onRemove, choices, options, allowWindow = false, allowAggregate = false,
  depth = 0}) {
  const set = (patch) => onChange({...node, ...patch});
  const exprKinds = allowWindow ? ALL_EXPRESSION_KINDS.filter((kind) => kind !== 'aggregate') :
    (allowAggregate ? HAVING_KINDS : FILTER_KINDS);
  const expr = (key, name) => <ExpressionEditor label={`${label} ${name}`} node={node[key]} choices={choices}
    options={options} kinds={exprKinds} depth={2} onChange={(next) => set({[key]: next})} />;
  const kindChoices = CONDITION_KINDS.map((item) => {
    const needs = {distinct_from: 'predicate.distinct_from'}[item.value];
    return {value: item.value, ...(needs ? gated(options, needs, item.label) : {label: item.label})};
  });
  return <Box sx={{display: 'grid', gap: 0.5, borderLeft: '2px solid', borderColor: 'divider', pl: 1, minWidth: 0}}>
    <Row>
      <Select size="small" label={`${label} kind`} value={node.kind} options={kindChoices}
        onChange={(kind) => onChange(emptyCondition(kind))} />
      {node.kind !== 'group' && node.kind !== 'compare' && <Checkbox label="Not" checked={Boolean(node.negate)}
        onChange={(negate) => set({negate})} />}
      {node.kind === 'compare' && <Select size="small" label={`${label} comparison`} value={node.op}
        options={COMPARES.map((op) => ({value: op, label: op}))} onChange={(op) => set({op})} />}
      {node.kind === 'like' && <Checkbox label={gated(options, 'predicate.ilike', 'Ignore case').label}
        disabled={!available(options, 'predicate.ilike')} checked={Boolean(node.caseInsensitive)}
        onChange={(caseInsensitive) => set({caseInsensitive})} />}
      {onRemove && <Button size="small" onClick={onRemove}>Remove {label}</Button>}
    </Row>
    {node.kind === 'compare' && <>{expr('left', 'left')}{expr('right', 'right')}</>}
    {node.kind === 'null' && expr('expr', 'value')}
    {node.kind === 'between' && <>{expr('expr', 'value')}{expr('low', 'from')}{expr('high', 'to')}</>}
    {node.kind === 'like' && <>{expr('expr', 'value')}{expr('pattern', 'pattern')}</>}
    {node.kind === 'distinct_from' && <>{expr('left', 'left')}{expr('right', 'right')}</>}
    {node.kind === 'in' && <>
      {expr('expr', 'value')}
      {node.values.map((item, index) => <Row key={index}>
        <ExpressionEditor label={`${label} list item ${index + 1}`} node={item} choices={choices} options={options}
          kinds={FILTER_KINDS} depth={3}
          onChange={(next) => set({values: replaceAt(node.values, index, next)})} />
        {node.values.length > 1 && <Button size="small"
          onClick={() => set({values: removeAt(node.values, index)})}>Remove list item {index + 1}</Button>}
      </Row>)}
      <Box><Button size="small" onClick={() => set({values: [...node.values, emptyExpr('value')]})}>
        Add list item</Button></Box>
    </>}
    {node.kind === 'group' && <>
      <Row>
        <Select size="small" label={`${label} combine`} value={node.combine}
          options={[{value: 'all', label: 'All must hold (AND)'},
            {value: 'any', ...gated(options, 'where.or', 'Any may hold (OR)')}]}
          onChange={(combine) => set({combine})} />
        <Checkbox label="Not (the whole group)" checked={Boolean(node.negate)} onChange={(negate) => set({negate})} />
      </Row>
      {depth < 6 && node.items.map((item, index) => <ConditionTreeEditor key={index} label={`${label} ${index + 1}`}
        node={item} choices={choices} options={options} allowWindow={allowWindow} allowAggregate={allowAggregate}
        depth={depth + 1}
        onChange={(next) => set({items: replaceAt(node.items, index, next)})}
        onRemove={() => set({items: removeAt(node.items, index)})} />)}
      <Box><Button size="small" onClick={() => set({items: [...node.items, emptyCondition()]})}>
        Add condition to {label}</Button></Box>
    </>}
  </Box>;
}
ConditionTreeEditor.propTypes = {label: PropTypes.string, node: PropTypes.object, onChange: PropTypes.func,
  onRemove: PropTypes.func, choices: PropTypes.array, options: PropTypes.object, allowWindow: PropTypes.bool,
  allowAggregate: PropTypes.bool, depth: PropTypes.number};
