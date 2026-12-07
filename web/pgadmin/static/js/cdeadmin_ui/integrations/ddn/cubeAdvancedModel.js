/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the cube designer's calculated-measure, KPI, hierarchy and bridge forms read and write (docs/CUBES.md CB-MOD-06, 08, 09, 11). Pure functions over the semantic model: each returns the
// next model, or says in words what is wrong. The host validates the whole model when it is saved (semantic_models/models.py), so these checks only spare a round trip and name the field.

export const OPERATORS = Object.freeze([
  {value: 'add', label: '+ add', symbol: '+'}, {value: 'subtract', label: '− subtract', symbol: '−'},
  {value: 'multiply', label: '× multiply', symbol: '×'}, {value: 'divide', label: '÷ divide (a zero divisor gives no value)', symbol: '÷'},
]);
export const ALLOCATIONS = Object.freeze([
  {value: 'flag_double_count', label: 'Leave as it is and flag that totals can double count'},
  {value: 'split_equally', label: 'Split equally across the members'}, {value: 'weighted_by_measure', label: 'Weighted by a column of the bridge'},
]);
export const DIRECTIONS = Object.freeze([{value: 'higher_is_better', label: 'Higher is better'}, {value: 'lower_is_better', label: 'Lower is better'}]);

export const slug = (raw, fallback = 'item') => {
  const cleaned = String(raw || '').trim().toLowerCase().replace(/[^a-z0-9_]+/g, '_').replace(/^_+|_+$/g, '');
  if (!cleaned) return fallback;
  return /^[a-z]/.test(cleaned) ? cleaned : `${fallback}_${cleaned}`;
};
const num = (text) => (text === '' || text === null || text === undefined ? NaN : Number(text));

// -- calculated measures (CB-MOD-08) --------------------------------------------------------------------------------------------------------------------------------------------------
// An expression is a tree; the form edits a chain read left to right (a + b × c means (a + b) × c, shown as written). A tree that is not a left-leaning chain is shown, not edited.
export function chainToExpression(terms, operators) {
  const leaf = (t) => (t.kind === 'literal' ? {literal: Number(t.value)} : {measure: t.value});
  let tree = leaf(terms[0]);
  for (let i = 1; i < terms.length; i += 1) tree = {operator: operators[i - 1], left: tree, right: leaf(terms[i])};
  return tree;
}

export function expressionToChain(expression) {
  const terms = [];
  const operators = [];
  let node = expression;
  const stack = [];
  while (node && node.operator) {
    if (node.right.operator) return null;                      // a branch on the right: not a chain
    stack.push([node.operator, node.right]);
    node = node.left;
  }
  if (!node || node.operator) return null;
  const leaf = (n) => ('literal' in n ? {kind: 'literal', value: String(n.literal)} : {kind: 'measure', value: n.measure});
  terms.push(leaf(node));
  for (let i = stack.length - 1; i >= 0; i -= 1) { operators.push(stack[i][0]); terms.push(leaf(stack[i][1])); }
  return {terms, operators};
}

export const expressionText = (expression, names = {}) => {
  const chain = expressionToChain(expression);
  if (!chain) return JSON.stringify(expression);
  const word = (t) => (t.kind === 'literal' ? t.value : (names[t.value] || t.value));
  return chain.terms.map((t, i) => (i === 0 ? word(t) : `${OPERATORS.find((o) => o.value === chain.operators[i - 1]).symbol} ${word(t)}`)).join(' ');
};

export function calculatedMeasures(model) { return (model?.measures || []).filter((m) => m.expression); }

export function emptyCalculated() { return {existing: '', id: '', name: '', format: '#,##0.00', displayFolder: '', terms: [{kind: 'measure', value: ''}, {kind: 'measure', value: ''}], operators: ['divide']}; }

export function calculatedToDraft(measure) {
  const chain = expressionToChain(measure.expression);
  return {existing: measure.id, id: measure.id, name: measure.name, format: measure.format || '', displayFolder: measure.display_folder || '',
    terms: chain ? chain.terms : [], operators: chain ? chain.operators : [], notEditable: !chain};
}

// The next model with this calculated measure saved, or {error}.
export function saveCalculated(model, draft) {
  const name = draft.name.trim();
  if (!name) return {error: 'A calculated measure needs a name.'};
  if (draft.notEditable) return {error: 'This expression is not a simple chain and cannot be edited here.'};
  const id = draft.existing || slug(draft.id || name, 'calc');
  if (!draft.existing && (model.measures || []).some((m) => m.id === id)) return {error: `A measure with the id ${id} already exists.`};
  if (draft.terms.length < 2) return {error: 'Give it at least two terms.'};
  for (const [i, t] of draft.terms.entries()) {
    if (t.kind === 'measure') {
      if (!t.value) return {error: `Choose the measure for term ${i + 1}.`};
      if (t.value === id) return {error: 'A calculated measure cannot use itself.'};
      if (!(model.measures || []).some((m) => m.id === t.value)) return {error: `Term ${i + 1} names a measure that does not exist.`};
    } else if (t.value === '' || Number.isNaN(Number(t.value))) return {error: `Term ${i + 1} must be a number.`};
  }
  const measure = {id, name, aggregation: 'none', field: null, expression: chainToExpression(draft.terms, draft.operators), format: draft.format || '#,##0.00'};
  if (draft.displayFolder.trim()) measure.display_folder = draft.displayFolder.trim();
  const list = model.measures || [];
  const measures = list.some((m) => m.id === id) ? list.map((m) => (m.id === id ? measure : m)) : [...list, measure];
  return {model: {...model, measures}};
}

// A calculated measure is removed only when nothing uses it (another expression, a KPI, a perspective).
export function usedBy(model, measureId) {
  const used = [];
  (model.measures || []).forEach((m) => { if (m.id !== measureId && m.expression && JSON.stringify(m.expression).includes(`"measure":"${measureId}"`)) used.push(`measure ${m.name}`); });
  (model.kpis || []).forEach((k) => { if (k.value_measure === measureId || k.target?.measure === measureId) used.push(`KPI ${k.name}`); });
  (model.perspectives || []).forEach((p) => { if ((p.measures || []).includes(measureId)) used.push(`perspective ${p.name}`); });
  return used;
}

export function removeMeasure(model, measureId) {
  const users = usedBy(model, measureId);
  if (users.length) return {error: `It is used by ${users.join(', ')}. Remove that first.`};
  return {model: {...model, measures: (model.measures || []).filter((m) => m.id !== measureId)}};
}

// -- KPIs (CB-MOD-09) ----------------------------------------------------------------------------------------------------------------------------------------------------------------------
export function emptyKpi() {
  return {existing: '', id: '', name: '', description: '', valueMeasure: '', targetKind: 'measure', targetMeasure: '', targetValue: '', direction: 'higher_is_better',
    good: '1', warning: '0.9', trendOn: false, tolerance: '0.02', unit: ''};
}

export function kpiToDraft(kpi) {
  return {existing: kpi.id, id: kpi.id, name: kpi.name, description: kpi.description || '', valueMeasure: kpi.value_measure, targetKind: kpi.target.kind,
    targetMeasure: kpi.target.measure || '', targetValue: kpi.target.kind === 'constant' ? String(kpi.target.value) : '', direction: kpi.direction,
    good: String(kpi.status.good), warning: String(kpi.status.warning), trendOn: Boolean(kpi.trend), tolerance: kpi.trend ? String(kpi.trend.tolerance) : '0.02', unit: kpi.unit || ''};
}

export function saveKpi(model, draft) {
  const name = draft.name.trim();
  if (!name) return {error: 'A KPI needs a name.'};
  const id = draft.existing || slug(draft.id || name, 'kpi');
  if (!draft.existing && (model.kpis || []).some((k) => k.id === id)) return {error: `A KPI with the id ${id} already exists.`};
  const measureIds = new Set((model.measures || []).map((m) => m.id));
  if (!measureIds.has(draft.valueMeasure)) return {error: 'Choose the measure the KPI reports.'};
  let target = {kind: 'none'};
  if (draft.targetKind === 'measure') {
    if (!measureIds.has(draft.targetMeasure)) return {error: 'Choose the target measure.'};
    if (draft.targetMeasure === draft.valueMeasure) return {error: 'The target measure must differ from the value measure.'};
    target = {kind: 'measure', measure: draft.targetMeasure};
  } else if (draft.targetKind === 'constant') {
    const value = num(draft.targetValue);
    if (Number.isNaN(value) || value === 0) return {error: 'The target is a number other than zero (attainment divides by it).'};
    target = {kind: 'constant', value};
  }
  const good = num(draft.good);
  const warning = num(draft.warning);
  if (Number.isNaN(good) || Number.isNaN(warning)) return {error: 'Give the good and warning limits as numbers.'};
  if ((draft.direction === 'higher_is_better' && warning > good) || (draft.direction === 'lower_is_better' && warning < good)) {
    return {error: 'The warning limit must be on the bad side of the good limit for this direction.'};
  }
  const kpi = {id, name, description: draft.description.trim(), value_measure: draft.valueMeasure, target, direction: draft.direction, status: {good, warning}, trend: null, unit: draft.unit.trim() || null};
  if (draft.trendOn) {
    const tolerance = num(draft.tolerance);
    if (Number.isNaN(tolerance) || tolerance < 0 || tolerance > 1) return {error: 'The trend tolerance is a fraction from 0 to 1.'};
    kpi.trend = {tolerance};
  }
  const list = model.kpis || [];
  const at = list.findIndex((k) => k.id === id);
  const kpis = at >= 0 ? list.map((k) => (k.id === id ? kpi : k)) : [...list, kpi];
  return {model: {...model, kpis}};
}

export function removeKpi(model, kpiId) { return {...model, kpis: (model.kpis || []).filter((k) => k.id !== kpiId)}; }

// -- hierarchies (CB-MOD-06) -------------------------------------------------------------------------------------------------------------------------------------------------------------
export function listHierarchies(model) {
  return (model?.dimensions || []).flatMap((d) => (d.hierarchies || []).map((h) => ({dimensionId: d.id, dimensionName: d.name, hierarchy: h})));
}

const sourceOf = (dimension) => dimension.field?.source_id || dimension.hierarchies?.[0]?.levels?.[0]?.field?.source_id || dimension.hierarchies?.[0]?.child_field?.source_id || '';

export function emptyHierarchy(dimension) {
  return {dimensionId: dimension?.id || '', existing: '', id: '', name: '', kind: 'level', ragged: false, levels: [{name: '', column: '', relationshipType: 'changing'}], childColumn: '', parentColumn: '', nameColumn: '', maxDepth: '8'};
}

export function hierarchyToDraft(dimensionId, h) {
  return {dimensionId, existing: h.id, id: h.id, name: h.name, kind: h.hierarchy_kind || 'level', ragged: Boolean(h.ragged),
    levels: (h.levels || []).map((l) => ({id: l.id, name: l.name, column: l.field?.field || '', relationshipType: l.relationship_type || 'changing'})),
    childColumn: h.child_field?.field || '', parentColumn: h.parent_field?.field || '', nameColumn: h.name_field?.field || '', maxDepth: String(h.max_depth || 8)};
}

export function moveLevel(levels, index, delta) {
  const to = index + delta;
  if (to < 0 || to >= levels.length) return levels;
  const next = [...levels];
  [next[index], next[to]] = [next[to], next[index]];
  return next;
}

export function saveHierarchy(model, draft) {
  const dimension = (model.dimensions || []).find((d) => d.id === draft.dimensionId);
  if (!dimension) return {error: 'Choose the dimension the hierarchy belongs to.'};
  const name = draft.name.trim();
  if (!name) return {error: 'A hierarchy needs a name.'};
  const id = draft.existing || slug(draft.id || `${dimension.id}_${name}`, 'hier');
  if (!draft.existing && (dimension.hierarchies || []).some((h) => h.id === id)) return {error: `A hierarchy with the id ${id} already exists in this dimension.`};
  const sourceId = sourceOf(dimension);
  if (!sourceId) return {error: 'The dimension has no source to take the columns from.'};
  const ref = (column) => ({source_id: sourceId, field: column});
  let hierarchy;
  if (draft.kind === 'parent_child') {
    if (!draft.childColumn.trim() || !draft.parentColumn.trim()) return {error: 'A parent-child hierarchy needs the child key and the parent key columns.'};
    if (draft.childColumn.trim() === draft.parentColumn.trim()) return {error: 'The child and parent columns must differ.'};
    const depth = Number(draft.maxDepth);
    if (!Number.isInteger(depth) || depth < 1 || depth > 64) return {error: 'The maximum depth is a whole number from 1 to 64.'};
    hierarchy = {id, name, hierarchy_kind: 'parent_child', child_field: ref(draft.childColumn.trim()), parent_field: ref(draft.parentColumn.trim()), max_depth: depth, ragged: Boolean(draft.ragged)};
    if (draft.nameColumn.trim()) hierarchy.name_field = ref(draft.nameColumn.trim());
  } else {
    const filled = draft.levels.filter((l) => l.column.trim());
    if (!filled.length) return {error: 'A level hierarchy needs at least one level with a column.'};
    const seen = new Set();
    const levels = filled.map((l) => {
      const label = (l.name || l.column).trim();
      let lid = l.id || `${id}_${slug(label, 'lvl')}`;
      while (seen.has(lid)) lid = `${lid}_2`;
      seen.add(lid);
      return {id: lid, name: label, field: ref(l.column.trim()), relationship_type: l.relationshipType || 'changing'};
    });
    hierarchy = {id, name, hierarchy_kind: 'level', ragged: Boolean(draft.ragged), levels};
  }
  const dimensions = model.dimensions.map((d) => {
    if (d.id !== dimension.id) return d;
    const list = d.hierarchies || [];
    const at = list.findIndex((h) => h.id === id);
    return {...d, hierarchies: at >= 0 ? list.map((h) => (h.id === id ? hierarchy : h)) : [...list, hierarchy]};
  });
  return {model: {...model, dimensions}};
}

export function removeHierarchy(model, dimensionId, hierarchyId) {
  const dimension = (model.dimensions || []).find((d) => d.id === dimensionId);
  if (!dimension) return {error: 'That dimension does not exist.'};
  if ((dimension.hierarchies || []).length <= 1) return {error: 'A dimension keeps at least one hierarchy.'};
  const used = (model.perspectives || []).filter((p) => (p.hierarchies || []).includes(hierarchyId)).map((p) => p.name);
  if (used.length) return {error: `It is used by perspective ${used.join(', ')}. Remove that first.`};
  return {model: {...model, dimensions: model.dimensions.map((d) => (d.id === dimensionId ? {...d, hierarchies: d.hierarchies.filter((h) => h.id !== hierarchyId)} : d))}};
}

// -- many-to-many bridges (CB-MOD-11) ----------------------------------------------------------------------------------------------------------------------------------------------------
export function listUsages(model) {
  return (model?.measure_groups || []).flatMap((g) => (g.dimension_usage || []).map((u) => ({groupId: g.id, groupName: g.name, dimensionId: u.dimension_id, usage: u})));
}

export function emptyBridge(model) {
  return {groupId: '', dimensionId: '', sourceId: (model?.sources?.[1] || model?.sources?.[0])?.id || '', factKey: '', dimensionKey: '', weightField: '', allocation: 'flag_double_count'};
}

export function bridgeToDraft(entry) {
  const b = entry.usage.bridge || {};
  return {groupId: entry.groupId, dimensionId: entry.dimensionId, sourceId: b.source_id || '', factKey: b.fact_key?.field || '', dimensionKey: b.dimension_key?.field || '',
    weightField: b.weight_field?.field || '', allocation: b.allocation || 'flag_double_count'};
}

export function saveBridge(model, draft) {
  const entry = listUsages(model).find((u) => u.groupId === draft.groupId && u.dimensionId === draft.dimensionId);
  if (!entry) return {error: 'Choose a measure group and a dimension it uses.'};
  if (!(model.sources || []).some((s) => s.id === draft.sourceId)) return {error: 'Choose the bridge table (one of the model\'s sources).'};
  if (!draft.factKey.trim() || !draft.dimensionKey.trim()) return {error: 'Name the bridge column that holds the fact key and the one that holds the dimension key.'};
  if (draft.allocation === 'weighted_by_measure' && !draft.weightField.trim()) return {error: 'A weighted allocation needs the bridge column that holds the weight.'};
  const ref = (column) => ({source_id: draft.sourceId, field: column.trim()});
  const bridge = {source_id: draft.sourceId, fact_key: ref(draft.factKey), dimension_key: ref(draft.dimensionKey), allocation: draft.allocation};
  if (draft.weightField.trim()) bridge.weight_field = ref(draft.weightField);
  return {model: {...model, measure_groups: model.measure_groups.map((g) => (g.id !== draft.groupId ? g : {...g, dimension_usage: g.dimension_usage.map((u) => (
    u.dimension_id === draft.dimensionId ? {...u, relationship_kind: 'many_to_many', bridge} : u))}))}};
}

export function removeBridge(model, groupId, dimensionId) {
  return {...model, measure_groups: model.measure_groups.map((g) => (g.id !== groupId ? g : {...g, dimension_usage: g.dimension_usage.map((u) => {
    if (u.dimension_id !== dimensionId) return u;
    const {bridge, ...rest} = u;                                    // eslint-disable-line no-unused-vars
    return {...rest, relationship_kind: 'regular'};
  })}))};
}
