/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Expressions, conditions and windows of the query builder
 * (docs/ANALYTICS_MODULE.md SQ-03, SQ-04, SQ-09, SQ-10, SQ-15).
 *
 * A draft node is what the forms edit; toExpr / toCondition turn it into the
 * `sqlmodel@2` model that cdeadmin/sdk/sql_builder.py writes. A node is a
 * plain object with a `kind`; nothing here holds SQL text, and nothing names
 * an engine: which options exist comes from the server's option list.
 */

export class ExprError extends Error {}

export const ARITHMETIC = ['+', '-', '*', '/', '%'];
export const CAST_TYPES = ['integer', 'bigint', 'smallint', 'double', 'text', 'date', 'timestamp', 'boolean'];
export const PARAM_TYPES = ['text', 'integer', 'number', 'boolean', 'date', 'timestamp'];
export const COMPARES = ['=', '<>', '<', '<=', '>', '>=', 'LIKE', 'NOT LIKE'];
export const AGGREGATE_FUNCTIONS = ['count', 'sum', 'avg', 'min', 'max'];
export const RANKING = ['row_number', 'rank', 'dense_rank'];
export const RANK_EXTRA = ['percent_rank', 'cume_dist', 'ntile'];
export const VALUE_WINDOWS = ['lag', 'lead', 'first_value', 'last_value', 'nth_value'];
export const WINDOW_FUNCTIONS = [...RANKING, ...RANK_EXTRA, ...VALUE_WINDOWS, ...AGGREGATE_FUNCTIONS];
export const FRAME_UNITS = ['rows', 'range', 'groups'];
export const FRAME_BOUNDS = ['unbounded_preceding', 'preceding', 'current_row', 'following', 'unbounded_following'];
export const FRAME_EXCLUDES = ['current_row', 'group', 'ties', 'no_others'];
export const ENGINE_FUNCTIONS = ['abs', 'round', 'upper', 'lower', 'length', 'trim', 'replace', 'substr', 'now', 'year',
  'month', 'day'];
const FUNCTION_ARGS = {abs: 1, round: 2, upper: 1, lower: 1, length: 1, trim: 1, replace: 3, substr: 3, now: 0, year: 1,
  month: 1, day: 1};
const TAKES_ARGUMENT = new Set([...AGGREGATE_FUNCTIONS, ...VALUE_WINDOWS]);

/* The option that each kind of node needs; the form greys a kind whose option is missing. */
export const KIND_OPTIONS = {
  func: 'function', cast: 'cast', aggregate: 'aggregate', window: 'window',
};

export const EXPRESSION_KINDS = [
  {value: 'column', label: 'Column'},
  {value: 'value', label: 'Value'},
  {value: 'param', label: 'Parameter'},
  {value: 'binary', label: 'Arithmetic'},
  {value: 'concat', label: 'Join text'},
  {value: 'func', label: 'Function'},
  {value: 'case', label: 'Case'},
  {value: 'coalesce', label: 'First non-null'},
  {value: 'nullif', label: 'Null if equal'},
  {value: 'cast', label: 'Convert type'},
  {value: 'aggregate', label: 'Aggregate'},
  {value: 'window', label: 'Window (OVER)'},
];

export function emptyExpr(kind = 'column') {
  switch(kind) {
  case 'column': return {kind, column: ''};
  case 'value': return {kind, type: 'text', value: ''};
  case 'param': return {kind, name: '', type: 'text'};
  case 'binary': return {kind, op: '+', left: emptyExpr('column'), right: emptyExpr('value')};
  case 'neg': return {kind, arg: emptyExpr('column')};
  case 'concat': return {kind, items: [emptyExpr('column'), emptyExpr('value')]};
  case 'func': return {kind, name: 'upper', args: [emptyExpr('column')]};
  case 'case': return {kind, operand: null, whens: [{when: emptyCondition(), then: emptyExpr('value')}], otherwise: null};
  case 'coalesce': return {kind, items: [emptyExpr('column'), emptyExpr('value')]};
  case 'nullif': return {kind, left: emptyExpr('column'), right: emptyExpr('value')};
  case 'cast': return {kind, arg: emptyExpr('column'), type: 'text'};
  case 'aggregate': return {kind, func: 'count', distinct: false, star: true, arg: null, filter: null};
  case 'window': return emptyWindowCall('row_number');
  default: throw new ExprError(`Unknown expression kind ${kind}.`);
  }
}

export function emptyWindowCall(func = 'row_number') {
  return {kind: 'window', func, distinct: false, star: false, arg: null, offset: '', defaultValue: null, n: '',
    ignoreNulls: false, ref: '', partition: [], order: [], frame: null};
}

export function emptyOrderItem(expr = emptyExpr('column')) {
  return {expr, direction: 'asc', nulls: ''};
}

export function emptyFrame() {
  return {unit: 'rows', start: {kind: 'unbounded_preceding', n: ''}, end: {kind: 'current_row', n: ''}, exclude: ''};
}

/* A named window of a SELECT (the WINDOW clause). */
export function emptyNamedWindow(name = 'w') {
  return {name, ref: '', partition: [], order: [], frame: null};
}

// -- conditions ---------------------------------------------------------
export const CONDITION_KINDS = [
  {value: 'compare', label: 'Compare'},
  {value: 'null', label: 'Is null'},
  {value: 'between', label: 'Between'},
  {value: 'in', label: 'In a list'},
  {value: 'like', label: 'Like'},
  {value: 'distinct_from', label: 'Is distinct from'},
  {value: 'group', label: 'Group (AND / OR)'},
];

export function emptyCondition(kind = 'compare') {
  switch(kind) {
  case 'compare': return {kind, left: emptyExpr('column'), op: '=', right: emptyExpr('value')};
  case 'null': return {kind, expr: emptyExpr('column'), negate: false};
  case 'between': return {kind, expr: emptyExpr('column'), low: emptyExpr('value'), high: emptyExpr('value'), negate: false};
  case 'in': return {kind, expr: emptyExpr('column'), values: [emptyExpr('value')], negate: false};
  case 'like': return {kind, expr: emptyExpr('column'), pattern: emptyExpr('value'), negate: false, caseInsensitive: false};
  case 'distinct_from': return {kind, left: emptyExpr('column'), right: emptyExpr('value'), negate: false};
  case 'group': return {kind, combine: 'all', negate: false, items: [emptyCondition('compare')]};
  default: throw new ExprError(`Unknown condition kind ${kind}.`);
  }
}

/* A group with no items has no condition (toCondition returns undefined). */
export function emptyGroup(combine = 'all') {
  return {kind: 'group', combine, negate: false, items: []};
}

// -- draft to model -----------------------------------------------------
function whole(text, label, minimum = 0) {
  const number = Number(text);
  if(String(text).trim() === '' || !Number.isInteger(number) || number < minimum) {
    throw new ExprError(`${label} must be a whole number of ${minimum} or more.`);
  }
  return number;
}

function columnRef(text, label) {
  if(!text) throw new ExprError(`${label}: choose a column.`);
  return JSON.parse(text);
}

function valueModel(node, label) {
  switch(node.type) {
  case 'null': return {value: null};
  case 'boolean': return {value: node.value === true || node.value === 'true'};
  case 'number': {
    const number = Number(node.value);
    if(String(node.value).trim() === '' || !Number.isFinite(number)) throw new ExprError(`${label}: enter a number.`);
    return {value: number};
  }
  default: return {value: String(node.value ?? '')};
  }
}

function boundModel(bound, label) {
  if(!FRAME_BOUNDS.includes(bound.kind)) throw new ExprError(`${label}: choose a frame bound.`);
  if(bound.kind === 'preceding' || bound.kind === 'following') {
    return {[bound.kind]: whole(bound.n, `${label} distance`)};
  }
  return {[bound.kind]: true};
}

export function frameModel(frame, label = 'Frame') {
  const model = {unit: frame.unit, start: boundModel(frame.start, `${label} start`)};
  if(frame.end) model.end = boundModel(frame.end, `${label} end`);
  if(frame.exclude) model.exclude = frame.exclude;
  return model;
}

function orderModel(item, label) {
  const model = {expr: toExpr(item.expr, label), direction: item.direction || 'asc'};
  if(item.nulls) model.nulls = item.nulls;
  return model;
}

/* The OVER specification keys shared by a window call and a named window. */
function overModel(spec, label) {
  const model = {};
  if(spec.ref) model.window = spec.ref;
  if(spec.partition?.length) model.partition_by = spec.partition.map((item, i) => toExpr(item, `${label} partition ${i + 1}`));
  if(spec.order?.length) model.order_by = spec.order.map((item, i) => orderModel(item, `${label} order ${i + 1}`));
  if(spec.frame) model.frame = frameModel(spec.frame, `${label} frame`);
  return model;
}

export function namedWindowModel(window) {
  const name = window.name.trim();
  if(!name) throw new ExprError('Every named window needs a name.');
  return {name, ...overModel(window, `Window ${name}`)};
}

function windowModel(node, label) {
  const fn = node.func;
  if(!WINDOW_FUNCTIONS.includes(fn)) throw new ExprError(`${label}: choose a window function.`);
  const model = {function: fn};
  if(RANKING.includes(fn) || fn === 'percent_rank' || fn === 'cume_dist') {
    // takes no argument
  } else if(fn === 'ntile') {
    model.n = whole(node.n, `${label} buckets`, 1);
  } else if(TAKES_ARGUMENT.has(fn)) {
    if(fn === 'count' && node.star) {
      model.argument = '*';
    } else {
      if(!node.arg) throw new ExprError(`${label}: choose the argument of ${fn}.`);
      model.argument = toExpr(node.arg, `${label} argument`);
      if(node.distinct && AGGREGATE_FUNCTIONS.includes(fn)) model.distinct = true;
    }
    if(fn === 'lag' || fn === 'lead') {
      if(String(node.offset).trim() !== '') model.offset = whole(node.offset, `${label} offset`);
      if(node.defaultValue) {
        if(model.offset === undefined) model.offset = 1;
        model.default = toExpr(node.defaultValue, `${label} default`);
      }
    }
    if(fn === 'nth_value') model.n = whole(node.n, `${label} n`, 1);
    if(['lag', 'lead', 'first_value', 'last_value', 'nth_value'].includes(fn) && node.ignoreNulls) model.ignore_nulls = true;
  }
  Object.assign(model, overModel(node, label));
  return {window: model};
}

function aggregateModel(node, label) {
  if(!AGGREGATE_FUNCTIONS.includes(node.func)) throw new ExprError(`${label}: choose an aggregate.`);
  const model = {function: node.func};
  if(node.func === 'count' && node.star) {
    model.argument = '*';
  } else {
    if(!node.arg) throw new ExprError(`${label}: choose the argument of ${node.func}.`);
    model.argument = toExpr(node.arg, `${label} argument`);
    if(node.distinct) model.distinct = true;
  }
  if(node.filter) {
    const condition = toCondition(node.filter, `${label} filter`);
    if(condition) model.filter = condition;
  }
  return {aggregate: model};
}

export function toExpr(node, label = 'Expression') {
  if(!node || typeof node !== 'object') throw new ExprError(`${label}: complete the expression.`);
  switch(node.kind) {
  case 'column': return {column: columnRef(node.column, label)};
  case 'value': return valueModel(node, label);
  case 'param': {
    if(!node.name.trim()) throw new ExprError(`${label}: name the parameter.`);
    return {param: {name: node.name.trim(), type: node.type || 'text'}};
  }
  case 'binary': return {binary: {op: node.op, left: toExpr(node.left, label), right: toExpr(node.right, label)}};
  case 'neg': return {neg: toExpr(node.arg, label)};
  case 'concat': {
    if(node.items.length < 2) throw new ExprError(`${label}: join at least two parts.`);
    return {concat: node.items.map((item) => toExpr(item, label))};
  }
  case 'func': {
    const model = {name: node.name, args: node.args.map((item) => toExpr(item, label))};
    return {func: model};
  }
  case 'case': {
    if(!node.whens.length) throw new ExprError(`${label}: add a case branch.`);
    const simple = Boolean(node.operand);
    const model = {whens: node.whens.map((branch, i) => ({
      when: simple ? toExpr(branch.when, `${label} branch ${i + 1}`) :
        toCondition(branch.when, `${label} branch ${i + 1}`) || (() => {
          throw new ExprError(`${label} branch ${i + 1}: complete the condition.`);
        })(),
      then: toExpr(branch.then, `${label} result ${i + 1}`),
    }))};
    if(simple) model.operand = toExpr(node.operand, label);
    if(node.otherwise) model.else = toExpr(node.otherwise, `${label} else`);
    return {case: model};
  }
  case 'coalesce': {
    if(node.items.length < 2) throw new ExprError(`${label}: give at least two values.`);
    return {coalesce: node.items.map((item) => toExpr(item, label))};
  }
  case 'nullif': return {nullif: [toExpr(node.left, label), toExpr(node.right, label)]};
  case 'cast': return {cast: {expr: toExpr(node.arg, label), type: node.type}};
  case 'aggregate': return aggregateModel(node, label);
  case 'window': return windowModel(node, label);
  default: throw new ExprError(`${label}: unknown expression kind.`);
  }
}

export function toCondition(node, label = 'Condition') {
  if(!node || typeof node !== 'object') throw new ExprError(`${label}: complete the condition.`);
  const negated = (model) => (node.negate ? {not: model} : model);
  switch(node.kind) {
  case 'compare':
    return {compare: {left: toExpr(node.left, label), op: node.op, right: toExpr(node.right, label)}};
  case 'null':
    return {[node.negate ? 'is_not_null' : 'is_null']: toExpr(node.expr, label)};
  case 'between':
    return {between: {expr: toExpr(node.expr, label), low: toExpr(node.low, label), high: toExpr(node.high, label),
      ...(node.negate ? {negate: true} : {})}};
  case 'in': {
    if(!node.values.length) throw new ExprError(`${label}: add a value to the list.`);
    return {in: {expr: toExpr(node.expr, label), values: node.values.map((item) => toExpr(item, label)),
      ...(node.negate ? {negate: true} : {})}};
  }
  case 'like':
    return {like: {expr: toExpr(node.expr, label), pattern: toExpr(node.pattern, label),
      ...(node.negate ? {negate: true} : {}), ...(node.caseInsensitive ? {case_insensitive: true} : {})}};
  case 'distinct_from':
    return {distinct_from: {left: toExpr(node.left, label), right: toExpr(node.right, label),
      ...(node.negate ? {negate: true} : {})}};
  case 'group': {
    const items = node.items.map((item, i) => toCondition(item, `${label} ${i + 1}`)).filter(Boolean);
    if(!items.length) return undefined;
    const model = items.length === 1 ? items[0] : {[node.combine === 'any' ? 'any' : 'all']: items};
    return negated(model);
  }
  default: throw new ExprError(`${label}: unknown condition kind.`);
  }
}

// -- what a node needs, for graying options -----------------------------
/* Every option id a node needs, so a form can say what an engine lacks. */
export function neededOptions(node, found = new Set()) {
  if(!node || typeof node !== 'object') return found;
  const visit = (child) => { if(child) neededOptions(child, found); };
  switch(node.kind) {
  case 'func': found.add('function'); node.args.forEach(visit); break;
  case 'cast': found.add('cast'); visit(node.arg); break;
  case 'aggregate':
    found.add('aggregate');
    if(node.distinct && !node.star) found.add('aggregate.distinct');
    if(node.filter) { found.add('aggregate.filter'); neededOptions(node.filter, found); }
    visit(node.arg);
    break;
  case 'window': {
    found.add('window');
    if(VALUE_WINDOWS.includes(node.func)) found.add('window.value');
    if(RANK_EXTRA.includes(node.func)) found.add('window.rank_extra');
    if(node.defaultValue) found.add('window.lag_default');
    if(node.ignoreNulls) found.add('window.ignore_nulls');
    if(node.partition?.length) found.add('window.partition_by');
    if(node.order?.length) found.add('window.order_by');
    if(node.ref) found.add('window.named');
    if(node.frame) {
      found.add('window.frame');
      if(node.frame.unit !== 'rows') found.add(`window.frame.${node.frame.unit}`);
      if(node.frame.exclude) found.add('window.frame.exclude');
    }
    visit(node.arg); visit(node.defaultValue);
    (node.partition || []).forEach(visit);
    (node.order || []).forEach((item) => visit(item.expr));
    break;
  }
  case 'binary': visit(node.left); visit(node.right); break;
  case 'neg': visit(node.arg); break;
  case 'concat': case 'coalesce': node.items.forEach(visit); break;
  case 'nullif': visit(node.left); visit(node.right); break;
  case 'case': {
    visit(node.operand); visit(node.otherwise);
    node.whens.forEach((branch) => { visit(branch.when); visit(branch.then); });
    break;
  }
  case 'compare': visit(node.left); visit(node.right); break;
  case 'null': visit(node.expr); break;
  case 'between': visit(node.expr); visit(node.low); visit(node.high); break;
  case 'in': visit(node.expr); node.values.forEach(visit); break;
  case 'like': visit(node.expr); visit(node.pattern); if(node.caseInsensitive) found.add('predicate.ilike'); break;
  case 'distinct_from': found.add('predicate.distinct_from'); visit(node.left); visit(node.right); break;
  case 'group':
    if(node.combine === 'any') found.add('where.or');
    node.items.forEach(visit);
    break;
  default: break;
  }
  return found;
}

/* True when a node holds a window call anywhere (a window may only be in a column or QUALIFY). */
export function hasWindow(node) {
  if(!node || typeof node !== 'object') return false;
  if(node.kind === 'window') return true;
  return Object.values(node).some((child) => Array.isArray(child) ?
    child.some((item) => hasWindow(item) || (item && hasWindow(item.expr)) || (item && hasWindow(item.when)) ||
      (item && hasWindow(item.then))) : (child && typeof child === 'object' ? hasWindow(child) : false));
}

// -- a short readable text of a node, for lists and the dataflow view ----
export function exprText(node) {
  if(!node) return '';
  switch(node.kind) {
  case 'column': {
    if(!node.column) return '?';
    const parts = JSON.parse(node.column);
    return parts.join('.');
  }
  case 'value': return node.type === 'null' ? 'NULL' : (node.type === 'text' ? `'${node.value}'` : String(node.value));
  case 'param': return `:${node.name || '?'}`;
  case 'binary': return `(${exprText(node.left)} ${node.op} ${exprText(node.right)})`;
  case 'neg': return `-${exprText(node.arg)}`;
  case 'concat': return node.items.map(exprText).join(' || ');
  case 'func': return `${node.name}(${node.args.map(exprText).join(', ')})`;
  case 'case': return 'CASE ... END';
  case 'coalesce': return `COALESCE(${node.items.map(exprText).join(', ')})`;
  case 'nullif': return `NULLIF(${exprText(node.left)}, ${exprText(node.right)})`;
  case 'cast': return `CAST(${exprText(node.arg)} AS ${node.type})`;
  case 'aggregate': return `${node.func}(${node.star ? '*' : exprText(node.arg)})`;
  case 'window': return `${node.func}(${node.star ? '*' : exprText(node.arg)}) OVER (...)`;
  default: return '';
  }
}

/* Function names offered by the portable list, with their argument count. */
export function functionArguments(name) {
  return FUNCTION_ARGS[name] ?? 1;
}

export function resize(args, count) {
  const next = args.slice(0, count);
  while(next.length < count) next.push(emptyExpr('column'));
  return next;
}

// -- model to draft -------------------------------------------------------
/* What the form cannot edit (a scalar subquery, EXISTS, a numeric cast with a scale): the builder says so and keeps the model. */
export class UnsupportedInForm extends Error {}

function only(model, keys, label) {
  const extra = Object.keys(model).filter((key) => !keys.includes(key));
  if(extra.length) throw new UnsupportedInForm(`${label} has ${extra.join(', ')}, which the form does not edit.`);
}

function fromOrder(item) {
  only(item, ['expr', 'direction', 'nulls'], 'An ORDER BY item');
  return {expr: fromExpr(item.expr), direction: item.direction || 'asc', nulls: item.nulls || ''};
}

function fromBound(bound) {
  const [kind] = Object.keys(bound);
  if(kind === 'preceding' || kind === 'following') return {kind, n: String(bound[kind])};
  return {kind, n: ''};
}

function fromFrame(frame) {
  only(frame, ['unit', 'start', 'end', 'exclude'], 'A window frame');
  return {unit: frame.unit, start: fromBound(frame.start), end: frame.end ? fromBound(frame.end) : null,
    exclude: frame.exclude || ''};
}

function fromOver(spec) {
  return {ref: spec.window || '', partition: (spec.partition_by || []).map(fromExpr),
    order: (spec.order_by || []).map(fromOrder), frame: spec.frame ? fromFrame(spec.frame) : null};
}

export function fromNamedWindow(item) {
  only(item, ['name', 'window', 'partition_by', 'order_by', 'frame'], 'A named window');
  return {name: item.name, ...fromOver(item)};
}

export function fromExpr(model) {
  if(!model || typeof model !== 'object') throw new UnsupportedInForm('An expression is missing.');
  const [kind] = Object.keys(model);
  const body = model[kind];
  switch(kind) {
  case 'column': return {kind: 'column', column: JSON.stringify(body)};
  case 'value': {
    if(body === null) return {kind: 'value', type: 'null', value: ''};
    if(typeof body === 'number') return {kind: 'value', type: 'number', value: String(body)};
    if(typeof body === 'boolean') return {kind: 'value', type: 'boolean', value: String(body)};
    return {kind: 'value', type: 'text', value: String(body)};
  }
  case 'param': only(body, ['name', 'type'], 'A parameter'); return {kind: 'param', name: body.name, type: body.type || 'text'};
  case 'binary': return {kind: 'binary', op: body.op, left: fromExpr(body.left), right: fromExpr(body.right)};
  case 'neg': return {kind: 'neg', arg: fromExpr(body)};
  case 'concat': return {kind: 'concat', items: body.map(fromExpr)};
  case 'func': return {kind: 'func', name: body.name, args: (body.args || []).map(fromExpr)};
  case 'coalesce': return {kind: 'coalesce', items: body.map(fromExpr)};
  case 'nullif': return {kind: 'nullif', left: fromExpr(body[0]), right: fromExpr(body[1])};
  case 'cast': {
    if(typeof body.type !== 'string') throw new UnsupportedInForm('A numeric conversion with precision is not edited by the form.');
    return {kind: 'cast', arg: fromExpr(body.expr), type: body.type};
  }
  case 'case': {
    only(body, ['operand', 'whens', 'else'], 'A case');
    const simple = body.operand !== undefined && body.operand !== null;
    return {kind: 'case', operand: simple ? fromExpr(body.operand) : null,
      whens: body.whens.map((branch) => ({when: simple ? fromExpr(branch.when) : fromCondition(branch.when),
        then: fromExpr(branch.then)})),
      otherwise: body.else === undefined || body.else === null ? null : fromExpr(body.else)};
  }
  case 'aggregate': {
    only(body, ['function', 'distinct', 'argument', 'filter'], 'An aggregate');
    const star = body.argument === '*';
    return {kind: 'aggregate', func: body.function, distinct: Boolean(body.distinct), star,
      arg: star ? null : fromExpr(body.argument), filter: body.filter ? fromCondition(body.filter) : null};
  }
  case 'window': {
    only(body, ['function', 'distinct', 'argument', 'offset', 'default', 'n', 'ignore_nulls', 'partition_by', 'order_by',
      'frame', 'window'], 'A window function');
    const star = body.argument === '*';
    return {kind: 'window', func: body.function, distinct: Boolean(body.distinct), star,
      arg: body.argument === undefined || star ? null : fromExpr(body.argument),
      offset: body.offset === undefined ? '' : String(body.offset),
      defaultValue: body.default === undefined ? null : fromExpr(body.default),
      n: body.n === undefined ? '' : String(body.n), ignoreNulls: Boolean(body.ignore_nulls), ...fromOver(body)};
  }
  default: throw new UnsupportedInForm(`${kind} is not edited by the form.`);
  }
}

export function fromCondition(model) {
  if(!model || typeof model !== 'object') throw new UnsupportedInForm('A condition is missing.');
  const [kind] = Object.keys(model);
  const body = model[kind];
  switch(kind) {
  case 'all': case 'any': return {kind: 'group', combine: kind, negate: false, items: body.map(fromCondition)};
  case 'not': return {kind: 'group', combine: 'all', negate: true, items: [fromCondition(body)]};
  case 'compare': return {kind: 'compare', left: fromExpr(body.left), op: body.op, right: fromExpr(body.right)};
  case 'is_null': return {kind: 'null', expr: fromExpr(body), negate: false};
  case 'is_not_null': return {kind: 'null', expr: fromExpr(body), negate: true};
  case 'between': return {kind: 'between', expr: fromExpr(body.expr), low: fromExpr(body.low), high: fromExpr(body.high),
    negate: Boolean(body.negate)};
  case 'in': return {kind: 'in', expr: fromExpr(body.expr),
    values: body.values.map((item) => (item && typeof item === 'object' ? fromExpr(item) : fromExpr({value: item}))),
    negate: Boolean(body.negate)};
  case 'like': {
    only(body, ['expr', 'pattern', 'negate', 'case_insensitive'], 'A LIKE condition');
    return {kind: 'like', expr: fromExpr(body.expr), pattern: fromExpr(body.pattern), negate: Boolean(body.negate),
      caseInsensitive: Boolean(body.case_insensitive)};
  }
  case 'distinct_from': return {kind: 'distinct_from', left: fromExpr(body.left), right: fromExpr(body.right),
    negate: Boolean(body.negate)};
  default: throw new UnsupportedInForm(`${kind} is not edited by the form.`);
  }
}
