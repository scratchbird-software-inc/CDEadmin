/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The designer's pure helpers over a report template (docs/REPORTING.md RP-TPL-01). A template is a tree of blocks; a block is found by a path of indexes
// (``[2, 0]`` is the first block inside the third block). Everything returns new objects. The host validates every template (report_templates/model.py);
// these helpers only build forms and keep the tree tidy, so the designer never has to type code.

export const BLOCK_LABELS = {
  heading: 'Heading', text: 'Text', table: 'Table', chart: 'Chart', image: 'Image', page_break: 'Page break', sign_off: 'Sign-off',
  toc: 'Table of contents', prompt: 'Prompted field', conditional: 'Show only if', repeat: 'Repeat for each',
};
export const STATUS_WORDS = {WIP: 'Work in progress', DRAFT: 'Draft', PENDING: 'Awaiting approval', APPROVED: 'Approved'};
export const OPERATOR_WORDS = {equals: 'is', not_equals: 'is not', less: 'is less than', greater: 'is greater than', contains: 'contains'};
export const CONDITION_WORDS = {rows_exist: 'The source has rows', compare: 'A value in the source compares to a constant', parameter_equals: 'A parameter equals a value'};

const uid = () => Math.random().toString(36).slice(2, 12);

export function newSample() {
  return {columns: ['Name', 'Value'], rows: [['Example', '1'], ['Another', '2']]};
}

// A new block with defaults the host accepts once its required choices are made. ``ctx`` is {samples, assetTypes}.
export function newBlock(type, ctx = {}) {
  const id = `b${uid()}`;
  const firstSample = Object.keys(ctx.samples || {})[0] || 'sample_data';
  const source = {kind: 'sample', name: firstSample};
  switch (type) {
  case 'heading': return {id, type, level: 2, text: [{text: 'Heading'}], sensitive: false};
  case 'text': return {id, type, content: [{text: 'Write here.'}], sensitive: false};
  case 'table': return {id, type, source, columns: [{field: 'Name', label: 'Name', format: 'text', align: 'left'}], sort: [], group_by: null, totals: [],
    caption: '', max_rows: 200, sensitive: false};
  case 'chart': return {id, type, display: {job_id: '', display: ''}, width: 100, alt: '', caption: '', sensitive: false};
  case 'image': return {id, type, alt: '', caption: '', media_type: 'image/png', data: '', sensitive: false};
  case 'page_break': return {id, type, sensitive: false};
  case 'toc': return {id, type, max_level: 3, sensitive: false};
  case 'sign_off': return {id, type, approvers: [{name: '', role: ''}], sensitive: false};
  case 'prompt': return {id, type, label: 'Impact', guidance: '', needed_to_send: false, sensitive: false};
  case 'conditional': return {id, type, condition: {kind: 'rows_exist', source, negate: false}, blocks: [], sensitive: false};
  case 'repeat': return {id, type, source, group_by: '', blocks: [], sensitive: false};
  default: throw new Error(`Unknown block type ${type}`);
  }
}

const nest = (block) => (block.blocks ? block.blocks : null);

export function blockAt(blocks, path) {
  let list = blocks;
  let found = null;
  path.forEach((index, depth) => {
    found = list[index];
    if (depth < path.length - 1) list = nest(found) || [];
  });
  return found;
}

// Where the block with this id sits: its path, its index among its siblings and how many siblings it has (null when it is not in the tree).
export function locateBlock(blocks, id, path = []) {
  for (let i = 0; i < blocks.length; i += 1) {
    if (blocks[i].id === id) return {path: [...path, i], index: i, count: blocks.length};
    const inside = nest(blocks[i]) ? locateBlock(blocks[i].blocks, id, [...path, i]) : null;
    if (inside) return inside;
  }
  return null;
}

// Replace the list that holds the block at ``path`` (``fn`` gets that list and the index of the block in it).
function withList(blocks, path, fn) {
  if (path.length === 1) return fn(blocks, path[0]);
  const [head, ...rest] = path;
  return blocks.map((block, i) => (i === head ? {...block, blocks: withList(block.blocks || [], rest, fn)} : block));
}

export const updateBlock = (blocks, path, patch) => withList(blocks, path, (list, i) => list.map((b, j) => (j === i ? {...b, ...patch} : b)));

export const removeBlock = (blocks, path) => withList(blocks, path, (list, i) => list.filter((_, j) => j !== i));

export function moveBlock(blocks, path, delta) {
  return withList(blocks, path, (list, i) => {
    const to = i + delta;
    if (to < 0 || to >= list.length) return list;
    const next = [...list];
    [next[i], next[to]] = [next[to], next[i]];
    return next;
  });
}

// Add a block at the end of the template (``parent`` is null) or of a conditional or repeat (``parent`` is its path).
export function addBlock(blocks, parent, block) {
  if (!parent || parent.length === 0) return [...blocks, block];
  const [head, ...rest] = parent;
  return blocks.map((b, i) => (i === head ? {...b, blocks: addBlock(b.blocks || [], rest, block)} : b));
}

export function duplicateBlock(blocks, path) {
  return withList(blocks, path, (list, i) => {
    const copy = JSON.parse(JSON.stringify(list[i]));
    const fresh = (b) => ({...b, id: `b${uid()}`, ...(b.blocks ? {blocks: b.blocks.map(fresh)} : {})});
    return [...list.slice(0, i + 1), fresh(copy), ...list.slice(i + 1)];
  });
}

// The kinds of block that may be added inside the conditional or repeat at ``path``: two levels at most, and a repeat never inside a repeat.
export function typesInside(path, holder, inRepeat = false) {
  return Object.keys(BLOCK_LABELS).filter((type) => {
    const holds = ['conditional', 'repeat'].includes(type);
    if (holds && path.length >= 2) return false;
    if (type === 'repeat' && (holder.type === 'repeat' || inRepeat)) return false;
    return true;
  });
}

// The fields a person may pick in text: the template's parameters, facts about the report, and the current group inside a repeat.
export function fieldChoices(template, {inRepeat = false, footer = false} = {}) {
  const meta = ['title', 'template', 'version', 'generated_at', 'as_of', 'author', 'classification'];
  const words = {title: 'Report title', template: 'Template name', version: 'Template version', generated_at: 'Generated time', as_of: 'Data as of',
    author: 'Author', classification: 'Classification'};
  const out = (template.parameters || []).map((p) => ({value: `param:${p.key}`, label: `Parameter: ${p.label}`}));
  meta.forEach((m) => out.push({value: `meta:${m}`, label: words[m]}));
  if (inRepeat) out.push({value: 'group:value', label: 'The current group'});
  if (footer) { out.push({value: 'page', label: 'Page number'}); out.push({value: 'pages', label: 'Number of pages'}); }
  return out;
}

export const fieldLabel = (template, value, opts = {}) => fieldChoices(template, opts).find((c) => c.value === value)?.label || value;

// Text with fields as a person reads it: fields in braces.
export const segmentsText = (template, parts = [], opts = {}) => parts.map((p) => ('text' in p ? p.text : `{${fieldLabel(template, p.field, opts)}}`)).join('');

export function renameSample(template, from, to) {
  if (!to || from === to || template.samples[to]) return template;
  const samples = Object.fromEntries(Object.entries(template.samples).map(([k, v]) => [k === from ? to : k, v]));
  const retarget = (src) => (src && src.kind === 'sample' && src.name === from ? {...src, name: to} : src);
  const walk = (blocks) => blocks.map((b) => ({
    ...b, ...(b.source ? {source: retarget(b.source)} : {}),
    ...(b.condition?.source ? {condition: {...b.condition, source: retarget(b.condition.source)}} : {}),
    ...(b.blocks ? {blocks: walk(b.blocks)} : {}),
  }));
  return {...template, samples, blocks: walk(template.blocks)};
}

// Which blocks use a sample data set (so removing it can say what it would break).
export function samplesInUse(template) {
  const used = new Set();
  const walk = (blocks) => blocks.forEach((b) => {
    if (b.source?.kind === 'sample') used.add(b.source.name);
    if (b.condition?.source?.kind === 'sample') used.add(b.condition.source.name);
    if (b.blocks) walk(b.blocks);
  });
  walk(template.blocks);
  return used;
}

// Which blocks read an imported spreadsheet (so removing it can say what it would break).
export function importsInUse(template) {
  const used = new Set();
  const walk = (blocks) => blocks.forEach((b) => {
    if (b.source?.kind === 'imported') used.add(b.source.name);
    if (b.condition?.source?.kind === 'imported') used.add(b.condition.source.name);
    if (b.blocks) walk(b.blocks);
  });
  walk(template.blocks);
  return used;
}

// A template that differs from the saved one (the designer's dirty flag).
export const sameTemplate = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// The status buttons a person may use, in the words the screen shows (the host decides again, and approval needs its own permission).
export function statusActions(status, {canEdit, canApprove}) {
  const all = {
    WIP: [{to: 'DRAFT', label: 'Mark as draft', need: 'edit'}],
    DRAFT: [{to: 'PENDING', label: 'Send for approval', need: 'edit'}, {to: 'WIP', label: 'Back to work in progress', need: 'edit'}],
    PENDING: [{to: 'APPROVED', label: 'Approve', need: 'approve'}, {to: 'DRAFT', label: 'Send back', need: 'edit'}],
    APPROVED: [{to: 'WIP', label: 'Start a new version', need: 'edit'}],
  };
  return (all[status] || []).filter((a) => (a.need === 'approve' ? canApprove : canEdit));
}

// Where a table, a condition or a repeat may read: the template's own sample data sets and the Project Manager asset types the host lists.
export const JOURNAL_COLUMNS = ['When', 'Kind', 'Outcome', 'What happened', 'Engine', 'Target', 'Duration (ms)'];
export const CONNECTION_COLUMNS = ['Connection', 'Engine', 'State'];
export const HEALTH_COLUMNS = {
  availability: ['Object', 'Kind', 'Available (%)', 'Problem time (min)', 'Scheduled downtime (min)', 'Unknown time (min)'],
  alerts: ['When (UTC)', 'Object', 'Event', 'State', 'Detail'],
  trends: ['Day (UTC)', 'Object', 'Kind', 'Available (%)', 'Scheduled downtime (min)', 'Unknown time (min)'],
};
export const INCIDENT_COLUMNS = {
  list: ['Started (UTC)', 'Title', 'Severity', 'State', 'Cause', 'To acknowledge (min)', 'To mitigate (min)', 'To resolve (min)'],
  timeline: ['When (UTC)', 'Source', 'What', 'State', 'Detail'],
  causes: ['Cause', 'Incidents', 'Resolved', 'Mean time to resolve (min)', 'Longest to resolve (min)'],
};
export const BACKUP_COLUMNS = {
  records: ['When (UTC)', 'Server', 'Database', 'Kind', 'Result', 'Recorded', 'Detail'],
  latest: ['Server', 'Last backup (UTC)', 'Backup result', 'Last restore test (UTC)', 'Restore test result', 'Proof'],
};
export const PRINCIPAL_COLUMNS = ['Name', 'Host', 'Kind', 'Administrator', 'Locked', 'Roles held', 'System privileges'];

export function sourceOptions(template, catalog) {
  const out = Object.keys(template.samples || {}).map((name) => ({value: `sample:${name}`, label: `Sample data: ${name}`}));
  (catalog?.asset_types || []).forEach((t) => out.push({value: `assets:${t.name}`, label: `Assets: ${t.name}`}));
  [7, 30, 90].forEach((days) => out.push({value: `journal:${days}:`, label: `Your activity in the last ${days} days`}));
  [7, 30, 90].forEach((days) => { out.push({value: `health:availability:${days}`, label: `Health Reporter availability, last ${days} days`}); out.push({value: `health:alerts:${days}`, label: `Health Reporter alerts, last ${days} days`}); });
  [7, 30, 90].forEach((days) => out.push({value: `health:trends:${days}`, label: `Health Reporter trends by day, last ${days} days`}));
  [30, 90].forEach((days) => { out.push({value: `incidents:list:${days}`, label: `Your incidents, last ${days} days`}); out.push({value: `incidents:causes:${days}`, label: `Incident causes, last ${days} days`}); });
  (template.parameters || []).forEach((p) => out.push({value: `incidents:timeline:${p.key}`, label: `Timeline of the incident in parameter "${p.label || p.key}"`}));
  out.push({value: 'backup:latest:90', label: 'Backup proof: the newest of each server'});
  [30, 90, 365].forEach((days) => out.push({value: `backup:records:${days}`, label: `Backup and restore record, last ${days} days`}));
  Object.entries(template.imports || {}).forEach(([name, set]) => out.push({value: `imported:${name}`, label: `Imported spreadsheet: ${name}${set.file ? ` (${set.file})` : ''}`}));
  out.push({value: 'connections', label: 'Registered connections'});
  return out;
}

export function sourceValue(src) {
  if (!src) return '';
  if (src.kind === 'sample') return `sample:${src.name}`;
  if (src.kind === 'assets') return `assets:${src.asset_type}`;
  if (src.kind === 'journal') return `journal:${src.days}:${src.category || ''}`;
  if (src.kind === 'health') return `health:${src.report}:${src.days}`;
  if (src.kind === 'incidents') return src.report === 'timeline' ? `incidents:timeline:${src.param}` : `incidents:${src.report}:${src.days}`;
  if (src.kind === 'backup') return `backup:${src.report}:${src.days}`;
  if (src.kind === 'imported') return `imported:${src.name}`;
  if (src.kind === 'connections') return 'connections';
  if (src.kind === 'principals') return `principals:${src.sid}`;
  return `display:${src.job_id}:${src.display}`;
}

export function sourceLabel(src) {
  if (!src) return '';
  if (src.kind === 'sample') return `Sample data: ${src.name}`;
  if (src.kind === 'assets') return `Assets: ${src.asset_type}`;
  if (src.kind === 'journal') return `Your activity in the last ${src.days} days${src.category ? ` (${src.category})` : ''}`;
  if (src.kind === 'health') return `Health Reporter ${src.report}, last ${src.days} days`;
  if (src.kind === 'incidents') return src.report === 'timeline' ? `Timeline of the incident in parameter ${src.param}` : `Your incidents (${src.report}), last ${src.days} days`;
  if (src.kind === 'backup') return src.report === 'latest' ? 'Backup proof: the newest of each server' : `Backup and restore record, last ${src.days} days`;
  if (src.kind === 'imported') return `Imported spreadsheet: ${src.name}`;
  if (src.kind === 'connections') return 'Registered connections';
  if (src.kind === 'principals') return `Accounts of server ${src.sid}`;
  return `Analytics display: ${src.display}`;
}

export function parseSource(value) {
  const [kind, ...rest] = String(value).split(':');
  const name = rest.join(':');
  if (kind === 'sample') return {kind: 'sample', name};
  if (kind === 'journal') { const [days, category] = name.split(':'); return {kind: 'journal', days: Number(days) || 7, category: category || null}; }
  if (kind === 'health') { const [report, days] = name.split(':'); return {kind: 'health', report: ['alerts', 'trends'].includes(report) ? report : 'availability', days: Number(days) || 7}; }
  if (kind === 'incidents') { const [report, rest] = name.split(':'); return report === 'timeline' ? {kind: 'incidents', report, param: rest} : {kind: 'incidents', report: report === 'causes' ? 'causes' : 'list', days: Number(rest) || 30}; }
  if (kind === 'backup') { const [report, days] = name.split(':'); return {kind: 'backup', report: report === 'records' ? 'records' : 'latest', days: Number(days) || 90}; }
  if (kind === 'imported') return {kind: 'imported', name};
  if (kind === 'connections') return {kind: 'connections'};
  if (kind === 'principals') return {kind: 'principals', sid: Number(name) || 1};
  if (kind === 'display') { const [job, ...d] = name.split(':'); return {kind: 'display', job_id: job, display: d.join(':')}; }
  return {kind: 'assets', asset_type: name};
}

// The columns a source offers, for the pickers (a sample's own columns; an asset type's Name, Status and fields).
export function sourceColumns(src, template, catalog) {
  if (!src) return [];
  if (src.kind === 'sample') return template.samples?.[src.name]?.columns || [];
  if (src.kind === 'assets') {
    const found = (catalog?.asset_types || []).find((t) => t.name === src.asset_type);
    return found ? ['Name', 'Status', ...found.fields] : [];
  }
  if (src.kind === 'journal') return JOURNAL_COLUMNS;
  if (src.kind === 'health') return HEALTH_COLUMNS[src.report] || [];
  if (src.kind === 'incidents') return INCIDENT_COLUMNS[src.report] || [];
  if (src.kind === 'backup') return BACKUP_COLUMNS[src.report] || [];
  if (src.kind === 'imported') return template.imports?.[src.name]?.columns || [];
  if (src.kind === 'connections') return CONNECTION_COLUMNS;
  if (src.kind === 'principals') return PRINCIPAL_COLUMNS;
  return [];
}
