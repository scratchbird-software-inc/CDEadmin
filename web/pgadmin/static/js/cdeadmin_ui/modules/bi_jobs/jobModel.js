/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Pure helpers for the BI job screens (docs/ANALYTICS_JOB_MODEL.md): labels, the shape of a datasource in the dialog, and its
 * conversion to and from the API form. No React and no network. A datasource never carries a credential: it names a
 * connection reference and an identity choice.
 */

import gettext from 'sources/gettext';

export const JOB_TYPES = [
  {id: 'private_local', label: gettext('Private local'), available: true},
  {id: 'private_common', label: gettext('Private common'), available: false},
  {id: 'private_shared', label: gettext('Private shared'), available: false},
  {id: 'public_common', label: gettext('Public common'), available: false},
];

export const CHART_TYPES = [
  {value: 'table', label: gettext('Table')}, {value: 'bar', label: gettext('Bar')}, {value: 'line', label: gettext('Line')},
  {value: 'area', label: gettext('Area')}, {value: 'pie', label: gettext('Pie')}, {value: 'scatter', label: gettext('Scatter')},
  {value: 'funnel', label: gettext('Funnel')},
  {value: 'histogram', label: gettext('Histogram')}, {value: 'timeline', label: gettext('Timeline')}, {value: 'pivot', label: gettext('Pivot')},
  {value: 'donut', label: gettext('Donut')}, {value: 'gauge', label: gettext('Gauge')}, {value: 'progress', label: gettext('Progress')},
  {value: 'number', label: gettext('Number')}, {value: 'trend', label: gettext('Trend')}, {value: 'row', label: gettext('Row (horizontal bar)')},
  {value: 'heatmap', label: gettext('Heatmap')}, {value: 'boxplot', label: gettext('Box plot')}, {value: 'treemap', label: gettext('Treemap')},
  {value: 'combo', label: gettext('Combo (bars and lines)')}, {value: 'waterfall', label: gettext('Waterfall')}, {value: 'pareto', label: gettext('Pareto')},
  {value: 'bubble', label: gettext('Bubble')},
];

// kpi and metric are the same chart as number (docs/ANALYTICS_MODULE.md 14.1); a display saved or imported under either name is shown as number, so the picker lists it once.
export const CHART_ALIASES = Object.freeze({kpi: 'number', metric: 'number'});

export const JOB_STATUSES = ['WIP', 'DRAFT', 'PENDING', 'APPROVED'];
export const MODES = [
  {value: 'live', label: gettext('Live: query the remote engine on use')},
  {value: 'cached', label: gettext('Cached: copy into the local BI database')},
  {value: 'local', label: gettext('Local: a table kept only here, editable')},
];
export const OBJECT_KINDS = [
  {value: 'table', label: gettext('Table')},
  {value: 'view', label: gettext('View')},
  {value: 'procedure', label: gettext('Selectable procedure')},
  {value: 'query', label: gettext('Query built with the query builder')},
];
export const QUERY_RUNS = [
  {value: 'remote', label: gettext('On the connection: the remote engine runs it')},
  {value: 'local', label: gettext('Locally: over cached copies of this job\'s datasources')},
];
export const FILTER_OPS = [
  {value: 'eq', label: '='}, {value: 'ne', label: '<>'}, {value: 'gt', label: '>'}, {value: 'gte', label: '>='},
  {value: 'lt', label: '<'}, {value: 'lte', label: '<='}, {value: 'like', label: 'LIKE'}, {value: 'in', label: 'IN'},
  {value: 'is_null', label: 'IS NULL'}, {value: 'not_null', label: 'IS NOT NULL'},
];
export const TRIGGER_KINDS = [
  {value: 'interval', label: gettext('Interval')},
  {value: 'schedule', label: gettext('Schedule')},
  {value: 'event', label: gettext('Server event')},
  {value: 'kafka', label: gettext('Kafka topic (beta)')},
  {value: 'manual', label: gettext('Manual')},
];

/** A connection reference the job stores: server and database target, never a host or a credential. */
export function connectionRefFor(entry) {
  return `${entry.serverId}:${entry.databaseTargetId || 'main'}`;
}

export function statusTone(status) {
  return {WIP: 'neutral', DRAFT: 'warning', PENDING: 'warning', APPROVED: 'success'}[status] || 'neutral';
}

const toInt = (value) => {
  const n = parseInt(value, 10);
  return Number.isFinite(n) && n > 0 ? n : null;
};

/** The dialog's starting state for a new datasource on a connection. */
export function emptyDatasourceState(connectionRef = '') {
  return {
    name: '', mode: 'cached', connectionRef, objectKind: 'table', objectName: '', columns: [],
    filter: [], sort: [], limit: '', identity: 'current_user', accountRef: '', policies: '',
    cache: {
      share: 'private', retentionDays: '', maxRows: '', onLimit: 'stop', snapshots: '0', stale: '', drift: 'stop',
      method: 'replace', key: '', incremental: '', triggers: [{kind: 'manual'}], retries: '3', backoff: '300',
      alertAfter: '3', encrypt: false, firstPull: '',
    },
    writable: false,
    queryModel: null, queryRun: 'remote', queryInputs: [], querySource: '',
  };
}

/** A saved datasource (API form) back to the dialog's state. */
export function stateFromDatasource(ds) {
  const base = emptyDatasourceState(ds.connection_ref || '');
  const cache = ds.cache || {};
  const refresh = cache.refresh || {};
  return {
    ...base, name: ds.name, mode: ds.mode, objectKind: ds.object?.kind || 'table', objectName: ds.object?.name || '',
    columns: (ds.columns || []).map((c) => ({name: c.name, type: c.type || '', use: !c.hidden, redacted: !!c.redacted,
      primaryKey: !!c.primary_key})),
    filter: flattenFilter(ds.filter), sort: (ds.sort || []).map((s) => ({column: s.column, direction: s.direction})),
    limit: ds.limit ? String(ds.limit) : '', identity: ds.identity || 'current_user', accountRef: ds.account_ref || '',
    policies: ((ds.security || {}).policies || []).join(', '), writable: !!ds.writable,
    queryModel: ds.object?.model || null, queryRun: ds.run || 'remote', queryInputs: ds.inputs || [], querySource: ds.object?.sql || '',
    cache: ds.mode === 'cached' ? {
      ...base.cache, share: cache.share || 'private', retentionDays: cache.retention_days ? String(cache.retention_days) : '',
      maxRows: cache.max_size?.rows ? String(cache.max_size.rows) : '', onLimit: cache.max_size?.on_limit || 'stop',
      snapshots: String(cache.history?.snapshots || 0), stale: cache.stale_after_seconds ? String(cache.stale_after_seconds) : '',
      drift: cache.schema_drift || 'stop', method: refresh.method || 'replace', key: (refresh.key || []).join(', '),
      incremental: refresh.incremental_column || '', triggers: refresh.triggers?.length ? refresh.triggers : [{kind: 'manual'}],
      retries: String(cache.failure?.retries ?? 3), backoff: String(cache.failure?.backoff_seconds ?? 300),
      alertAfter: String(cache.failure?.alert_after ?? 3), encrypt: !!cache.protect?.encrypt,
      firstPull: cache.first_pull_limit ? String(cache.first_pull_limit) : '',
    } : base.cache,
  };
}

function flattenFilter(filter) {
  if (!filter) return [];
  const list = filter.all || filter.any || [filter];
  return list.filter((c) => c.column).map((c) => ({column: c.column, op: c.op, value: c.value === undefined ? '' : c.value}));
}

const splitList = (text) => String(text || '').split(',').map((s) => s.trim()).filter(Boolean);

/** The dialog's state to the API form (docs/ANALYTICS_JOB_MODEL.md section 5). */
export function datasourceFromState(s) {
  const ds = {name: s.name.trim(), mode: s.mode, identity: s.identity, security: {policies: splitList(s.policies)}};
  if (s.identity === 'as_user') ds.account_ref = s.accountRef.trim();
  ds.columns = s.columns.filter((c) => c.use || s.mode === 'local').map((c) => ({
    name: c.name, type: c.type || undefined, redacted: !!c.redacted, primary_key: !!c.primaryKey}));
  if (s.mode !== 'local') {
    ds.connection_ref = s.connectionRef;
    ds.object = {kind: s.objectKind, name: s.objectName.trim()};
    const conds = s.filter.filter((c) => c.column).map((c) => ({column: c.column, op: c.op,
      ...(c.op === 'is_null' || c.op === 'not_null' ? {} : {value: c.op === 'in' ? splitList(c.value) : c.value})}));
    ds.filter = conds.length ? {all: conds} : null;
    ds.sort = s.sort.filter((x) => x.column).map((x) => ({column: x.column, direction: x.direction}));
    const limit = toInt(s.limit);
    if (limit) ds.limit = limit;
    if (s.objectKind === 'query') {
      ds.object = {kind: 'query', name: ds.name, ...(s.queryModel ? {model: s.queryModel} : {sql: s.querySource})};
      ds.run = s.queryRun;
      if (s.queryRun === 'local') {                 // computed when read, over the cached copies: no connection, never cached itself
        ds.mode = 'live';
        ds.connection_ref = '';
        ds.inputs = s.queryInputs;
        delete ds.filter; delete ds.sort; delete ds.limit;
      }
    }
  }
  if (s.mode === 'cached') {
    const c = s.cache;
    ds.writable = s.writable;
    ds.cache = {
      share: c.share,
      refresh: {method: c.method, key: splitList(c.key), incremental_column: c.incremental.trim() || null,
        triggers: c.triggers.map(cleanTrigger)},
      retention_days: toInt(c.retentionDays),
      max_size: {rows: toInt(c.maxRows), on_limit: c.onLimit},
      history: {snapshots: parseInt(c.snapshots, 10) || 0},
      failure: {retries: parseInt(c.retries, 10) || 0, backoff_seconds: parseInt(c.backoff, 10) || 0,
        alert_after: parseInt(c.alertAfter, 10) || 0},
      stale_after_seconds: toInt(c.stale), schema_drift: c.drift, protect: {encrypt: !!c.encrypt},
      first_pull_limit: toInt(c.firstPull),
    };
  }
  if (s.mode === 'local') ds.writable = s.writable;
  return ds;
}

function cleanTrigger(t) {
  const out = {kind: t.kind};
  if (t.kind === 'interval') out.seconds = parseInt(t.seconds, 10) || 0;
  if (t.kind === 'schedule') { out.cron = String(t.cron || '').trim(); out.time_zone = t.time_zone || 'UTC'; }
  if (t.kind === 'event') out.event = String(t.event || '').trim();
  if (t.kind === 'kafka') out.topic = String(t.topic || '').trim();
  return out;
}

export function triggerLabel(t) {
  if (t.kind === 'interval') return gettext('every %s seconds').replace('%s', t.seconds);
  if (t.kind === 'schedule') return `${t.cron} (${t.time_zone || 'UTC'})`;
  if (t.kind === 'event') return `${gettext('event')} ${t.event}`;
  if (t.kind === 'kafka') return `${gettext('Kafka')} ${t.topic}`;
  return gettext('manual');
}

/** One line for a datasource's cache: its state, size and age. */
export function cacheSummary(row) {
  if (row?.mode === 'joined') {
    const inputs = row.inputs || [];
    const bad = inputs.find((i) => i.stale || (i.state && i.state !== 'current'));
    return `${gettext('computed on use')} · ${bad ? `${bad.name}: ${bad.stale ? gettext('stale') : bad.state}` : gettext('inputs current')}`;
  }
  if (!row || row.mode === 'live') return gettext('queried on use');
  const state = row.stale ? gettext('stale') : (row.state || 'empty');
  return `${state} · ${row.num_rows ?? 0} ${gettext('rows')}`;
}

/** Local mode lists its own columns; any other mode takes them from the remote object. */
export function columnsFromCatalog(remote, previous = []) {
  const known = new Map(previous.map((c) => [c.name, c]));
  return remote.map((c) => ({name: c.name, type: c.type, primaryKey: !!c.primary_key,
    use: known.has(c.name) ? known.get(c.name).use : true, redacted: known.get(c.name)?.redacted || false}));
}

/** Entries of the Data Navigator's connection registry, as the job's connection rows. */
export function connectionRowFromEntry(entry, node = {}) {
  return {
    connection_ref: connectionRefFor(entry), server_id: Number(entry.serverId),
    database_target_id: entry.databaseTargetId ? String(entry.databaseTargetId) : null,
    label: entry.label, engine: entry.engine || '', account_name: node.username || '', database_name: node.db || '',
  };
}

/**
 * The navigator's tree as plain nodes in the shape the Data Navigator's row expects (depth, parent, children, expanded):
 * "My jobs" at the top, the job types under it, the jobs under their type. Only the visible rows are returned.
 */
/** Groups still waiting for their phase (the Cube connection point, phase 9). */
const FUTURE_GROUPS = [
  {id: 'models', label: gettext('Models'), icon: 'object.cube'},
];

function jobLeaf(job, depth, parent, extra = {}) {
  return {id: `${extra.prefix || ''}${job.job_id}`, jobId: job.job_id, label: job.name, depth, inode: false, has_children: false, icon_key: 'tool.bi',
    object_type: extra.objectType || 'job',
    info_label: extra.info ?? (job.deprecated ? gettext('DEPRECATED') : (job.is_owner === false ? `${job.status} · ${job.level}` : job.status)),
    children: [], parent, job};
}

/**
 * The Library navigator (docs/ANALYTICS_MODULE.md 4.1, AN-LIB-01, 15, 17, 23): "My jobs" with the job types under it, then Collections,
 * Favourites, Recents, Shared with me and Trash, each a view over the same jobs; Models waits for the Cube connection point (phase 9).
 * `library` carries what the server knows beyond the jobs: ``{collections, recents, trashed}``. A job's ``collection_id``, ``pinned``,
 * ``bookmarked`` and ``is_owner`` come with the job. Only the visible rows are returned.
 */
export function buildNavigatorTree(jobs, expanded, library = {}) {
  const open = (id) => expanded.has(id);
  const collections = library.collections || [];
  const recents = library.recents || [];
  const trashed = library.trashed || [];
  const mine = jobs.filter((j) => j.is_owner !== false);
  const byRecent = new Map(recents.map((id, i) => [id, i]));
  const pinnedFirst = (list) => [...list].sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)));

  const root = {id: 'my-jobs', label: gettext('My jobs'), depth: 1, inode: true, has_children: true, expanded: open('my-jobs'),
    icon_key: 'object.user', object_type: 'group', children: [], parent: null};
  JOB_TYPES.forEach((type) => {
    const ofType = pinnedFirst(mine.filter((j) => j.type === type.id));
    const node = {id: `type:${type.id}`, label: type.available ? type.label : `${type.label} (${gettext('beta')})`, depth: 2,
      inode: ofType.length > 0, has_children: ofType.length > 0, expanded: open(`type:${type.id}`), icon_key: 'object.schema',
      object_type: 'group', info_label: type.available ? String(ofType.length) : '', children: [], parent: root,
      disabled: !type.available, typeId: type.id};
    ofType.forEach((job) => node.children.push(jobLeaf(job, 3, node)));
    root.children.push(node);
  });
  const rows = [root];
  if (root.expanded) {
    root.children.forEach((node) => {
      rows.push(node);
      if (node.expanded) node.children.forEach((leaf) => rows.push(leaf));
    });
  }

  const group = (id, label, icon, children, info = '') => {
    const node = {id: `group:${id}`, label, depth: 1, inode: children.length > 0, has_children: children.length > 0, expanded: open(`group:${id}`),
      icon_key: icon, object_type: 'group', info_label: info, children: [], parent: null, groupId: id};
    children.forEach((c) => { c.parent = node; node.children.push(c); });
    rows.push(node);
    if (node.expanded) {
      const walk = (kids) => kids.forEach((k) => { rows.push(k); if (k.expanded && k.children) walk(k.children); });
      walk(node.children);
    }
    return node;
  };

  // Collections: a tree of folders; a job sits in one. Folders the user may see, whoever owns them.
  const placeIn = (parentId, depth, parentNode) => collections.filter((c) => (c.parent_id || null) === parentId).map((c) => {
    const node = {id: `collection:${c.collection_id}`, collectionId: c.collection_id, label: c.name, depth, inode: true, has_children: true,
      expanded: open(`collection:${c.collection_id}`), icon_key: 'object.schema', object_type: 'collection', info_label: c.level === 'manage' ? '' : c.level,
      children: [], parent: parentNode, collection: c};
    node.children = [...placeIn(c.collection_id, depth + 1, node),
      ...pinnedFirst(jobs.filter((j) => j.collection_id === c.collection_id)).map((j) => jobLeaf(j, depth + 1, node, {prefix: `c:${c.collection_id}:`}))];
    node.inode = node.has_children = node.children.length > 0;
    return node;
  });
  const filed = jobs.filter((j) => j.collection_id).length;
  group('collections', gettext('Collections'), 'object.schema', placeIn(null, 2, null), filed ? String(filed) : '');
  group('favourites', gettext('Favourites'), 'object.user',
    jobs.filter((j) => j.bookmarked).map((j) => jobLeaf(j, 2, null, {prefix: 'f:'})), String(jobs.filter((j) => j.bookmarked).length || ''));
  group('recents', gettext('Recents'), 'tib.history',
    jobs.filter((j) => byRecent.has(j.job_id)).sort((a, b) => byRecent.get(a.job_id) - byRecent.get(b.job_id)).map((j) => jobLeaf(j, 2, null, {prefix: 'r:'})));
  const shared = jobs.filter((j) => j.is_owner === false);
  group('shared', gettext('Shared with me'), 'object.user', shared.map((j) => jobLeaf(j, 2, null, {prefix: 's:'})), String(shared.length || ''));
  FUTURE_GROUPS.forEach((g) => rows.push({id: `group:${g.id}`, label: g.label, depth: 1, inode: false, has_children: false, expanded: false,
    icon_key: g.icon, object_type: 'group', info_label: '', children: [], parent: null, disabled: true, groupId: g.id}));
  group('trash', gettext('Trash'), 'tib.record_delete',
    trashed.map((j) => jobLeaf(j, 2, null, {prefix: 't:', objectType: 'trashed_job', info: gettext('trashed')})), String(trashed.length || ''));
  return {root, rows};
}

/** A display's dialog state to the API form (one datasource in this version). */
export function displayFromState(s) {
  const mapping = {};
  if (s.x) mapping.x = s.x;
  if (s.y) mapping.y = s.y;
  if (s.size) mapping.size = s.size;
  if (s.series) mapping.series = s.series;
  return {id: s.id || undefined, name: s.name.trim(), title: (s.title || '').trim() || s.name.trim(), chart_type: s.chartType,
    datasources: s.datasource ? [s.datasource] : [], mapping, ...(s.click && s.click !== 'cross_filter' ? {click: s.click} : {}),
    ...(Object.keys(optionsFromState(s)).length ? {options: optionsFromState(s)} : {}),
    ...(Object.keys(policyFromState(s)).length ? {result_policy: policyFromState(s)} : {}),
    ...(s.aggFunction ? {aggregate: {...(s.groupBy ? {group_by: s.groupBy} : {}), ...(s.groupBy && s.seriesBy ? {series_by: s.seriesBy} : {}), function: s.aggFunction, ...(s.aggValue && s.aggFunction !== 'count' ? {value: s.aggValue} : {})}} : {})};
}

export const AGGREGATE_FUNCTIONS = [
  {value: 'count', label: gettext('Count')}, {value: 'sum', label: gettext('Sum')}, {value: 'avg', label: gettext('Average')},
  {value: 'min', label: gettext('Minimum')}, {value: 'max', label: gettext('Maximum')},
];

export function stateFromDisplay(d, firstDatasource = '') {
  return {id: d?.id || '', name: d?.name || '', title: d?.title || '', chartType: CHART_ALIASES[d?.chart_type] || d?.chart_type || 'bar',
    datasource: d?.datasources?.[0] || firstDatasource, x: d?.mapping?.x || '', y: d?.mapping?.y || '', size: d?.mapping?.size || '', series: d?.mapping?.series || '',
    click: d?.click || 'cross_filter', ...optionsToState(d?.options), ...policyToState(d?.result_policy), groupBy: d?.aggregate?.group_by || '', seriesBy: d?.aggregate?.series_by || '', aggFunction: d?.aggregate?.function || '', aggValue: d?.aggregate?.value || ''};
}

/** Dashboard dialog state to the API form; filters are the chosen columns. */
export function dashboardFromState(s) {
  const out = {id: s.id || undefined, name: s.name.trim(), title: (s.title || '').trim() || s.name.trim(), tabs: s.tabs, cards: s.cards,
    filters: s.filters, links: s.links || [], auto_refresh: Number(s.autoRefresh) || 0};
  if (s.columns) out.columns = s.columns;
  return out;
}

/** The designer's state from a saved dashboard (always the card form: the server reads the earlier form as cards in columns). */
export function stateFromDashboard(b) {
  return {id: b?.id || '', name: b?.name || '', title: b?.title || '', columns: b?.columns || 2,
    tabs: b?.tabs?.length ? b.tabs : [{id: 'main', title: 'Main'}], cards: b?.cards || [],
    filters: (b?.filters || []).map((f) => ({type: 'values', widget: 'select', label: f.column, ...f})),
    links: b?.links || [], autoRefresh: b?.auto_refresh || 0};
}

/** The chosen filter values as the API's choice lists: a list is kept as is, a single value is one choice; empty ones are dropped. */
export function filterChoices(chosen) {
  const out = {};
  Object.entries(chosen || {}).forEach(([column, value]) => {
    if (value && typeof value === 'object' && !Array.isArray(value)) {      // a search or a range: kept as it is when it says anything
      const kept = Object.fromEntries(Object.entries(value).map(([k, v]) => [k, String(v ?? '').trim()]).filter(([, v]) => v));
      if (Object.keys(kept).length) out[column] = kept;
      return;
    }
    const values = (Array.isArray(value) ? value : [value]).map((v) => String(v ?? '').trim()).filter(Boolean);
    if (values.length) out[column] = values;
  });
  return out;
}

/** What a filter control holds when the dashboard opens: the author's default of each filter. */
export function defaultFilterValues(dashboard) {
  const out = {};
  (dashboard?.filters || []).forEach((f) => {
    if (f.default === undefined || f.default === null || f.default === '') return;
    if (f.widget === 'search') out[f.column] = {contains: String(f.default)};
    else if (f.widget === 'range') { const [from, to] = String(f.default).split(/\s*\.\.\s*|\s*,\s*/); out[f.column] = {from: from || '', to: to || ''}; }
    else out[f.column] = f.widget === 'multi' ? [].concat(f.default) : String(f.default);
  });
  return out;
}

/** Columns a dashboard can filter on: those of the datasources its displays use. */
export function dashboardColumns(job, displayNames) {
  const sources = new Set((job?.displays || []).filter((d) => displayNames.includes(d.name)).flatMap((d) => d.datasources || []));
  const names = [];
  (job?.datasources || []).filter((d) => sources.has(d.name)).forEach((d) => (d.columns || []).forEach((c) => { if (!names.includes(c.name)) names.push(c.name); }));
  return names;
}

/** The import result as a headline and the report lines grouped by level (not imported, left out, notes). */
export function summariseImport(result) {
  const counts = result?.counts || {};
  const total = (counts.datasources || 0) + (counts.displays || 0) + (counts.dashboards || 0);
  const groups = ['lost', 'skipped', 'info']
    .map((level) => ({level, items: (result?.report || []).filter((r) => r.level === level)}))
    .filter((g) => g.items.length);
  const text = `${counts.datasources || 0} ${gettext('datasources')}, ${counts.displays || 0} ${gettext('displays')}, ${counts.dashboards || 0} ${gettext('dashboards')}`;
  return {total, groups, text};
}

/** Starts the browser download of an exported bundle (a base64 ZIP from the server). */
export function downloadBundle(result, doc = document) {
  const bytes = Uint8Array.from(atob(result.content_b64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], {type: result.media_type || 'application/zip'}));
  const link = doc.createElement('a');
  link.href = url;
  link.download = result.filename;
  doc.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

/** Project choices for the conversion dialog from the project list (a list, or an object holding one). */
export function projectChoices(list) {
  const items = Array.isArray(list) ? list : (list?.projects || list?.data || []);
  return items.map((p) => {
    const value = p.project_key || p.project_id || p.key || p.id;
    return {value, label: p.name || p.title || value};
  }).filter((p) => p.value);
}

export const JOIN_TYPES = [
  {value: 'inner', label: gettext('Inner (matching rows only)')}, {value: 'left', label: gettext('Left (all rows of the left side)')},
  {value: 'right', label: gettext('Right (all rows of the right side)')}, {value: 'full', label: gettext('Full (all rows of both)')},
];

export const CARDINALITIES = [
  {value: 'undeclared', label: gettext('Not declared')}, {value: 'many_to_one', label: gettext('Many to one (safe)')},
  {value: 'one_to_one', label: gettext('One to one')}, {value: 'one_to_many', label: gettext('One to many (repeats left rows)')},
  {value: 'many_to_many', label: gettext('Many to many (repeats rows)')},
];

/** The datasources a join can read: cached or local ones that list their columns. */
export function joinInputs(job) {
  return (job?.datasources || []).filter((d) => (d.mode === 'cached' || d.mode === 'local') && (d.columns || []).length);
}

/** Output column choices for a left and a right datasource; a column name used twice is prefixed by its datasource. */
export function joinOutputs(left, right) {
  const all = [left, right].filter(Boolean).flatMap((d) => (d.columns || []).filter((c) => !c.hidden && !c.redacted).map((c) => ({source: d.name, column: c.name})));
  const count = {};
  all.forEach((o) => { count[o.column] = (count[o.column] || 0) + 1; });
  return all.map((o) => ({...o, as: count[o.column] > 1 ? `${o.source}_${o.column}` : o.column, on: true}));
}

/** The join dialog state as a datasource definition (one join of a right datasource to a left one). */
export function joinFromState(s) {
  return {name: s.name.trim(), description: (s.description || '').trim(), mode: 'joined', derived: {
    kind: 'join', base: s.left,
    joins: [{source: s.right, type: s.type, cardinality: s.cardinality,
      on: (s.pairs || []).filter((p) => p.left && p.right).map((p) => ({left: {source: s.left, column: p.left}, right: {source: s.right, column: p.right}}))}],
    select: (s.outputs || []).filter((o) => o.on).map((o) => ({source: o.source, column: o.column, as: o.as || o.column})),
  }};
}

export function stateFromJoin(ds, job) {
  const inputs = joinInputs(job);
  if (!ds) {
    const [left, right] = inputs;
    return {name: '', description: '', left: left?.name || '', right: right?.name || '', type: 'left', cardinality: 'undeclared',
      pairs: [{left: '', right: ''}], outputs: joinOutputs(left, right)};
  }
  const j = ds.derived.joins[0];
  const chosen = new Map(ds.derived.select.map((c) => [`${c.source}.${c.column}`, c.as]));
  const outputs = joinOutputs(inputs.find((d) => d.name === ds.derived.base), inputs.find((d) => d.name === j.source))
    .map((o) => ({...o, on: chosen.has(`${o.source}.${o.column}`), as: chosen.get(`${o.source}.${o.column}`) || o.as}));
  return {name: ds.name, description: ds.description || '', left: ds.derived.base, right: j.source, type: j.type, cardinality: j.cardinality,
    pairs: j.on.map((c) => ({left: c.left.column, right: c.right.column})), outputs};
}

export const SORT_CHOICES = [
  {value: 'none', label: gettext('In the order of the data')}, {value: 'value_desc', label: gettext('Largest first')}, {value: 'value_asc', label: gettext('Smallest first')},
  {value: 'label_asc', label: gettext('A to Z')}, {value: 'label_desc', label: gettext('Z to A')},
];

/** The presentation options of the display dialog as the API's `options`: only what the user set, so the defaults stay unstored. */
/** Currencies offered for a number format (AD-12): the symbol goes before the number, with the decimals the currency uses. */
export const CURRENCIES = [
  ['USD', '$', 2], ['EUR', '€', 2], ['GBP', '£', 2], ['CAD', 'CA$', 2], ['AUD', 'A$', 2], ['NZD', 'NZ$', 2], ['CHF', 'CHF ', 2], ['JPY', '¥', 0],
  ['CNY', 'CN¥', 2], ['HKD', 'HK$', 2], ['SGD', 'S$', 2], ['KRW', '₩', 0], ['INR', '₹', 2], ['MXN', 'MX$', 2], ['BRL', 'R$', 2], ['ZAR', 'R ', 2],
  ['SEK', 'kr ', 2], ['NOK', 'kr ', 2], ['DKK', 'kr ', 2], ['ILS', '₪', 2],
].map(([code, symbol, decimals]) => ({code, symbol, decimals}));

/** The currency whose symbol is the number's prefix, when there is exactly one such (the codes sharing a symbol are not guessed). */
export function currencyOfPrefix(prefix) {
  const found = CURRENCIES.filter((c) => c.symbol === prefix);
  return found.length === 1 ? found[0].code : '';
}

export const DATE_GRAIN_CHOICES = [{value: 'auto', label: gettext('As they are')}, {value: 'day', label: gettext('Day')}, {value: 'week', label: gettext('Week')},
  {value: 'month', label: gettext('Month')}, {value: 'quarter', label: gettext('Quarter')}, {value: 'year', label: gettext('Year')}];

export function optionsFromState(s) {
  const out = {};
  if (s.dateGrain && s.dateGrain !== 'auto') out.date_grain = s.dateGrain;
  if (s.sort && s.sort !== 'none') out.sort = s.sort;
  if (String(s.topN || '').trim() !== '') out.top_n = Number(s.topN);
  if (s.showValues === false) out.show_values = false;
  if (s.stack && s.stack !== 'stacked') out.stack = s.stack;
  if (s.legend === false) out.legend = false;
  if ((s.color || '').trim()) out.color = s.color.trim();
  ['yMin', 'yMax'].forEach((k) => {
    if (String(s[k] ?? '').trim() !== '' && !Number.isNaN(Number(s[k]))) out[k === 'yMin' ? 'y_min' : 'y_max'] = Number(s[k]);
  });
  if (String(s.goalValue ?? '').trim() !== '' && !Number.isNaN(Number(s.goalValue))) {
    out.goal = {value: Number(s.goalValue), ...((s.goalLabel || '').trim() ? {label: s.goalLabel.trim()} : {})};
  }
  if ((s.xTitle || '').trim()) out.x_title = s.xTitle.trim();
  if ((s.yTitle || '').trim()) out.y_title = s.yTitle.trim();
  const nf = {};
  if (String(s.decimals ?? '').trim() !== '') nf.decimals = Number(s.decimals);
  if (s.prefix) nf.prefix = s.prefix;
  if (s.suffix) nf.suffix = s.suffix;
  if (s.compact) nf.compact = true;
  if (s.percent) nf.percent = true;
  if (Object.keys(nf).length) out.number_format = nf;
  const rules = rulesFromState(s.rules);
  if (rules.length) out.conditional_formatting = rules;
  return out;
}

export const EXPORT_FORMATS = ['csv', 'json', 'jsonl', 'xlsx', 'svg', 'pdf'];

/** The display's result policy (AN-Q-11) from the dialog's fields; only what differs from the defaults is sent. */
export function policyFromState(s) {
  const out = {};
  if ((s.redact || []).length) out.redact = s.redact;
  if (s.exportAllowed && (s.exportFormats || []).length) out.export = {allowed: true, formats: s.exportFormats};
  if (String(s.cacheTtl ?? '').trim() !== '' && Number(s.cacheTtl) !== 300) out.cache_ttl = Number(s.cacheTtl);
  if (String(s.pageSize ?? '').trim() !== '' && Number(s.pageSize) !== 100) out.page_size = Number(s.pageSize);
  return out;
}

export function policyToState(p) {
  const v = p || {};
  return {redact: v.redact || [], exportAllowed: Boolean(v.export?.allowed), exportFormats: v.export?.formats || [], cacheTtl: v.cache_ttl ?? 300, pageSize: v.page_size ?? 100};
}

export function optionsToState(o) {
  const v = o || {};
  const nf = v.number_format || {};
  return {dateGrain: v.date_grain || 'auto', sort: v.sort || 'none', topN: v.top_n ?? '', showValues: v.show_values !== false, stack: v.stack || 'stacked', legend: v.legend !== false, color: v.color || '', yMin: v.y_min ?? '', yMax: v.y_max ?? '', goalValue: v.goal ? v.goal.value : '', goalLabel: v.goal?.label || '', xTitle: v.x_title || '', yTitle: v.y_title || '', decimals: nf.decimals ?? '',
    prefix: nf.prefix || '', suffix: nf.suffix || '', compact: !!nf.compact, percent: !!nf.percent,
    rules: (v.conditional_formatting || []).map((r) => ({column: r.column, operator: r.operator, value: String(r.value ?? ''), value2: String(r.value2 ?? ''), color: r.color, row: !!r.row}))};
}

export const RULE_OPERATORS = [
  {value: '>', label: gettext('is greater than')}, {value: '>=', label: gettext('is at least')}, {value: '<', label: gettext('is less than')},
  {value: '<=', label: gettext('is at most')}, {value: '=', label: gettext('is')}, {value: '!=', label: gettext('is not')},
  {value: 'between', label: gettext('is between')}, {value: 'contains', label: gettext('contains')}, {value: 'starts_with', label: gettext('starts with')},
  {value: 'ends_with', label: gettext('ends with')}, {value: 'is_empty', label: gettext('is empty')}, {value: 'not_empty', label: gettext('is not empty')},
];
const NUMERIC_RULES = ['>', '>=', '<', '<=', 'between'];
const NO_VALUE_RULES = ['is_empty', 'not_empty'];

export function newRule() {
  return {column: '', operator: '>', value: '', value2: '', color: '#fde68a', row: false};
}

/** Whether a rule of this operator takes a value, and a second one. */
export function ruleNeeds(operator) {
  return {value: !NO_VALUE_RULES.includes(operator), value2: operator === 'between'};
}

/** The columns a table's rules can name: what the table shows, which for a summary is its grouping column and its measure. */
export function ruleColumns(state, datasource) {
  if (state?.aggFunction) {
    const measure = state.aggFunction === 'count' || !state.aggValue ? 'count' : `${state.aggFunction}_${state.aggValue}`;
    return [...(state.groupBy ? [state.groupBy] : []), ...(state.groupBy && state.seriesBy ? [state.seriesBy] : []), measure];
  }
  return (datasource?.columns || []).map((c) => c.name);
}

/** The API's rules from the dialog's: a rule that is not complete yet is left out, and numbers are sent as numbers. */
export function rulesFromState(rules) {
  const out = [];
  (rules || []).forEach((r) => {
    if (!r.column || !r.color || !r.operator) return;
    const rule = {column: r.column, operator: r.operator, color: String(r.color).trim()};
    if (NUMERIC_RULES.includes(r.operator)) {
      if (String(r.value).trim() === '' || Number.isNaN(Number(r.value))) return;
      rule.value = Number(r.value);
      if (r.operator === 'between') {
        if (String(r.value2).trim() === '' || Number.isNaN(Number(r.value2))) return;
        rule.value2 = Number(r.value2);
      }
    } else if (!NO_VALUE_RULES.includes(r.operator)) {
      if (String(r.value).trim() === '') return;
      rule.value = String(r.value);
    }
    if (r.row) rule.row = true;
    out.push(rule);
  });
  return out;
}

export const STACK_CHOICES = [
  {value: 'stacked', label: gettext('Stacked')}, {value: 'grouped', label: gettext('Side by side')}, {value: 'percent', label: gettext('Stacked to 100%')},
];

export const CLICK_MODES = [
  {value: 'cross_filter', label: gettext('Filter the other cards')}, {value: 'highlight', label: gettext('Only highlight it')},
  {value: 'none', label: gettext('Nothing')},
];

/** Dashboard interaction state: cross filters by column (`{column: {value, source}}`) and highlighted marks by display. */
export const NO_INTERACTION = {cross: {}, highlight: {}};

/** What a click on a mark does, by the display's own setting (cross-filtering when it has none). */
export function applyMarkClick(state, {display, column, value}) {
  const mode = display.click || 'cross_filter';
  const label = String(value);
  if (mode === 'none') return state;
  if (mode === 'highlight') {
    const highlight = {...state.highlight};
    if (highlight[display.name] === label) delete highlight[display.name]; else highlight[display.name] = label;
    return {...state, highlight};
  }
  if (!column) return state;
  const cross = {...state.cross};
  if (cross[column] && cross[column].value === label && cross[column].source === display.name) delete cross[column];
  else cross[column] = {value: label, source: display.name};
  return {...state, cross};
}

export function removeCrossFilter(state, column) {
  const cross = {...state.cross};
  delete cross[column];
  return {...state, cross};
}

/** The filters a display is drawn with: the dashboard's own choices, then every cross filter except the ones its own marks made. */
export function filtersFor(displayName, choices, state, dashboard = null) {
  const out = {};
  const targeted = new Map((dashboard?.filters || []).filter((f) => f.targets && f.targets.length).map((f) => [f.column, f.targets]));
  Object.entries(choices).forEach(([column, value]) => {
    if (!targeted.has(column) || targeted.get(column).includes(displayName)) out[column] = value;   // a filter with targets reaches only those displays
  });
  Object.entries(state.cross).forEach(([column, f]) => { if (f.source !== displayName) out[column] = [f.value]; });
  return out;
}

/** The mark of a display to keep at full strength: its own cross filter, or the one it highlights. */
export function selectedMarkFor(display, state) {
  const own = Object.values(state.cross).find((f) => f.source === display.name);
  return own ? own.value : (state.highlight[display.name] || '');
}

/** The chips under the dashboard's filter bar, one per active cross filter. */
export function crossFilterChips(state) {
  return Object.entries(state.cross).map(([column, f]) => ({column, value: f.value, source: f.source, text: `${column} = ${f.value}`}));
}

/** The filters of a drill-through from a card: the dashboard's choices, every cross filter (this card's own included) and its highlighted mark. */
export function drillFilters(display, choices, state, category) {
  const out = filtersFor('', choices, state);
  const mark = state.highlight[display.name];
  if (mark && category) out[category] = [mark];
  return out;
}

/** "approved by <who> on <date>" for an approved job that has an approval record; empty otherwise. */
export function approvalText(job) {
  const a = job?.status === 'APPROVED' ? job.approval : null;
  return a ? `${gettext('approved by')} ${a.by} ${gettext('on')} ${String(a.at || '').slice(0, 10)}` : '';
}

/** The Git settings dialog state from the stored application settings (defaults for any key not set). */
export function gitStateFromSettings(s) {
  const v = s || {};
  return {enabled: !!v.enabled, repository: v.repository || '', branch: v.branch || 'main', directory: v.directory ?? 'jobs',
    commitOnStatus: v.commit_on_status ?? true, remote: v.remote || ''};
}

export function gitSettingsFromState(st) {
  return {enabled: !!st.enabled, repository: (st.repository || '').trim(), branch: (st.branch || '').trim() || 'main',
    directory: (st.directory || '').trim(), commit_on_status: !!st.commitOnStatus, remote: (st.remote || '').trim()};
}

export const GIT_KEYS = ['enabled', 'repository', 'remote', 'branch', 'directory', 'commit_on_status'];

/** The form state of one project scope: each key either inherits or has its own value (shown, when inheriting, from what is in force). */
export function projectGitState(info, scope) {
  const stored = (scope === 'project_override' ? info?.override : info?.project) || {};
  const effective = info?.effective || {};
  return Object.fromEntries(GIT_KEYS.map((k) => [k, {inherit: !(k in stored), value: k in stored ? stored[k] : effective[k] ?? (k === 'enabled' || k === 'commit_on_status' ? false : '')}]));
}

/** The settings to save for a scope: only the keys that do not inherit, so every other key follows the scope below it. */
export function projectGitSettings(state) {
  const out = {};
  GIT_KEYS.forEach((k) => {
    const f = state?.[k];
    if (!f || f.inherit) return;
    out[k] = (k === 'enabled' || k === 'commit_on_status') ? !!f.value : String(f.value ?? '').trim();
  });
  return out;
}

/** What to tell the user after a pull or a push. */
export function syncNote(kind, result) {
  if (kind === 'pull') return result.state === 'updated' ? gettext('Brought up to date with the remote.') : gettext('Already up to date.');
  return result.state === 'pushed' ? gettext('Sent to the remote.') : gettext('Nothing new to send.');
}

/** The host a remote address is for (empty for a folder), to suggest it when a credential is added. */
export function remoteHost(remote) {
  const m = /^https:\/\/([^/:@]+)/i.exec(String(remote || '').trim());
  return m ? m[1].toLowerCase() : '';
}

/** A commit as one line of the history: the short id, the day, and the status and approver it recorded. */
export function commitLine(c) {
  return {short: String(c.commit || '').slice(0, 8), day: String(c.at || '').slice(0, 10), status: c.status || '', revision: c.revision || '',
    approvedBy: c.approved_by || '', author: c.author || '', subject: c.subject || ''};
}

/** What to tell the user when a status change went through but the commit that follows it did not (empty when there is nothing to tell). */
export function gitProblem(moved) {
  const g = moved?.git;
  return g && g.state === 'failed' ? `${gettext('The status changed, but the history in Git was not updated')}: ${g.error}` : '';
}

/** The projects a job can be attached to: those the user may add to (editor access or more). */
export function attachableProjects(list) {
  const items = Array.isArray(list) ? list : (list?.projects || list?.data || []);
  const rank = {viewer: 1, editor: 2, manager: 3, owner: 4};
  return items.filter((p) => (rank[p.access] || 0) >= rank.editor).map((p) => {
    const value = p.project_key || p.project_id || p.key || p.id;
    return {value, label: p.name || p.title || value};
  }).filter((p) => p.value);
}

/** The project of a job as shown in the status line ("project <name>"), or nothing. */
export function projectText(job, projects = []) {
  if (!job?.project_ref) return '';
  const known = (projects || []).find((p) => p.value === job.project_ref);
  return `${gettext('project')} ${known ? known.label : job.project_ref}`;
}
