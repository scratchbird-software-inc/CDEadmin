/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * "New query datasource" from outside Analytics (docs/ANALYTICS_MODULE.md SQ-15, section 5 AN-Q-01): the table context entry
 * and the SQL Editor hand the Analytics surface an intent, and the surface asks which job takes it. The intent holds names and
 * SQL text typed by the user, never a credential or a connection detail beyond the server id the tree already knows.
 */

export const QUERY_INTENT_EVENT = 'scratchrobin:analytics-query-datasource';
const PENDING_KEY = '__analyticsPendingQueryIntent';

/** The table of a context-menu payload as a catalog path: ['schema', 'table']. */
function relationOf(payload) {
  if (Array.isArray(payload?.relation) && payload.relation.length) return payload.relation.map(String);
  if (payload?.table) return payload.schema ? [String(payload.schema), String(payload.table)] : [String(payload.table)];
  const id = String(payload?.resource_id || payload?.resourceId || '');
  if (id.startsWith('table:')) {
    const parts = id.slice(6).split(':').filter(Boolean);
    if (parts.length) return parts.slice(-2);
  }
  return null;
}

/** An intent from the payload of either entry point, or null when it names neither a table nor SQL. */
export function intentFromPayload(payload) {
  if (!payload) return null;
  const serverId = Number(payload.endpointId ?? payload.server_id ?? 0) || 0;
  if (payload.design_shortcut === 'query_datasource_from_sql' || (typeof payload.sql === 'string' && payload.sql.trim())) {
    return {kind: 'sql', sql: String(payload.sql || '').trim(), serverId, title: String(payload.title || '')};
  }
  const relation = relationOf(payload);
  if (payload.design_shortcut === 'query_datasource_from_table' && relation) {
    return {kind: 'table', relation, serverId, title: String(payload.title || '')};
  }
  return null;
}

/** Keep an intent until the Analytics surface is open to take it. */
export function postIntent(payload) {
  const intent = intentFromPayload(payload);
  if (!intent || typeof window === 'undefined') return false;
  try { window[PENDING_KEY] = intent; } catch { /* a locked-down window object: the event below still carries it */ }
  window.dispatchEvent(new CustomEvent(QUERY_INTENT_EVENT, {detail: intent}));
  return true;
}

export function takePendingIntent() {
  if (typeof window === 'undefined') return null;
  const intent = window[PENDING_KEY] || null;
  window[PENDING_KEY] = null;
  return intent;
}

/** The server id at the end of a workspace URL (``.../cde_workspace/<group>/<server>``, optional query string). */
export function serverIdFromEndpointUrl(url) {
  const match = /\/(\d+)\/?(?:\?.*)?$/.exec(String(url || ''));
  return match ? Number(match[1]) : 0;
}

const NAME = /[^a-z0-9_]/g;

export function datasourceName(intent, taken = []) {
  const base = (intent.kind === 'table' ? intent.relation[intent.relation.length - 1] : 'query')
    .toLowerCase().replace(NAME, '_').replace(/^[^a-z_]+/, '_') || 'query';
  let name = base;
  for (let i = 2; taken.includes(name); i += 1) name = `${base}_${i}`;
  return name;
}

/** The job's connection for the server the intent came from, or null: it has to be added to the job first. */
export function connectionFor(job, intent) {
  return (job?.connections || []).find((c) => Number(c.server_id) === Number(intent.serverId)) || null;
}

/**
 * The datasource the dialog opens with. A table becomes a structured query that reads it; SQL becomes a structured query when
 * the parser reads it without loss (`parsed.model`), and otherwise stays the author's read-only SQL text.
 */
export function presetDatasource(intent, job, parsed = null) {
  const connection = connectionFor(job, intent);
  const name = datasourceName(intent, (job?.datasources || []).map((d) => d.name));
  const object = intent.kind === 'table' ?
    {kind: 'query', name, model: {query: {selects: [{from: {source: {relation: intent.relation}}}]}}} :
    (parsed && parsed.fidelity === 'exact' && parsed.model ?
      {kind: 'query', name, model: parsed.model} : {kind: 'query', name, sql: intent.sql});
  return {name, mode: 'live', connection_ref: connection?.connection_ref || '', object, run: 'remote', columns: [],
    identity: 'current_user', security: {policies: []}, filter: null, sort: [], limit: null, parameters: []};
}
