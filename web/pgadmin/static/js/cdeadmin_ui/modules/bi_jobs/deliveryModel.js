/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Alerts and subscriptions of a job (docs/ANALYTICS_MODULE.md AN-DLV-01 to AN-DLV-07, mockup 28): the form state and the API definition, and the words
 * the list shows. Pure: the server validates again (bi_jobs/delivery.py); here a form only avoids sending what cannot be valid.
 */

import gettext from 'sources/gettext';

export const PRESETS = [
  {value: '0 * * * *', label: gettext('Every hour')},
  {value: '0 8 * * *', label: gettext('Every day at 08:00')},
  {value: '0 8 * * 1-5', label: gettext('Weekdays at 08:00')},
  {value: '0 8 * * 1', label: gettext('Mondays at 08:00')},
  {value: '*/15 * * * *', label: gettext('Every 15 minutes')},
];
export const OPERATORS = ['>', '>=', '<', '<=', '==', '!=', 'between'];
export const AGGREGATES = [
  {value: 'first', label: gettext('first value')}, {value: 'sum', label: gettext('sum')}, {value: 'avg', label: gettext('average')},
  {value: 'min', label: gettext('minimum')}, {value: 'max', label: gettext('maximum')},
];
export const AGAINST = [
  {value: 'constant', label: gettext('a constant')}, {value: 'previous_change', label: gettext('the change from the last check')},
  {value: 'previous_percent', label: gettext('the percent change from the last check')},
];
export const FORMATS = ['csv', 'xlsx', 'pdf', 'svg', 'json', 'jsonl'];
export const MUTES = [
  {minutes: 60, label: gettext('1 hour')}, {minutes: 60 * 8, label: gettext('8 hours')}, {minutes: 60 * 24, label: gettext('1 day')},
  {minutes: 60 * 24 * 7, label: gettext('1 week')},
];

const EMPTY_CHANNELS = {
  inApp: {on: true},
  email: {on: false, profileId: '', recipients: ''},
  s3: {on: false, profileId: '', objectName: ''},
  webhook: {on: false, url: ''},
};

/** A new form: an alert on the first display, or a subscription to the first display. */
export function emptyDelivery(kind, job) {
  const first = job?.displays?.[0]?.name || '';
  return {
    id: null, revision: null, kind, name: '', targetKind: 'display', targetName: first, endpointId: '', cron: '0 8 * * 1-5', timezone: 'UTC', filters: '',
    metric: 'column', aggregate: 'sum', column: '', against: 'constant', operator: '>', value: '', value2: '', resultsState: 'exist', fireOn: 'transition',
    format: kind === 'subscription' ? 'csv' : '', channels: JSON.parse(JSON.stringify(EMPTY_CHANNELS)),
  };
}

const filtersText = (filters) => Object.entries(filters || {}).map(([k, v]) => `${k} = ${typeof v === 'string' ? v : JSON.stringify(v)}`).join('\n');

/** The form state of a delivery the server returned with its definition. */
export function stateFromDelivery(d) {
  const def = d.definition || {};
  const s = emptyDelivery(def.kind || d.kind, null);
  Object.assign(s, {
    id: d.id, revision: d.revision, name: def.name || d.name, targetKind: def.target?.kind || 'display', targetName: def.target?.name || '', endpointId: def.endpoint_id || '',
    cron: def.schedule?.expression || s.cron, timezone: def.schedule?.timezone || 'UTC', filters: filtersText(def.filters), fireOn: def.fire_on || 'transition', format: def.format || '',
  });
  const c = def.condition;
  if (c?.type === 'results') {
    Object.assign(s, {metric: 'results', resultsState: c.state});
  } else if (c) {
    Object.assign(s, {metric: c.metric.kind, aggregate: c.metric.aggregate || 'sum', column: c.metric.column || '', against: c.against, operator: c.operator});
    if (c.operator === 'between') Object.assign(s, {value: String(c.value[0]), value2: String(c.value[1])});
    else s.value = String(c.value);
  }
  s.channels = JSON.parse(JSON.stringify(EMPTY_CHANNELS));
  s.channels.inApp.on = false;
  for (const ch of def.channels || []) {
    if (ch.type === 'in_app') s.channels.inApp.on = true;
    if (ch.type === 'email') s.channels.email = {on: true, profileId: ch.profile_id, recipients: ch.recipients.map((r) => (r.type === 'email' ? r.address : 'me')).join(', ')};
    if (ch.type === 's3') s.channels.s3 = {on: true, profileId: ch.profile_id, objectName: ch.object_name};
    if (ch.type === 'webhook') s.channels.webhook = {on: true, url: ch.url};
  }
  return s;
}

const number = (text) => (String(text).trim() === '' ? NaN : Number(text));

/** Lines such as `region = EMEA` as a filter object; a value that parses as JSON (a number, a list) keeps its type. */
export function parseFilters(text) {
  const out = {};
  for (const line of String(text || '').split('\n')) {
    const at = line.indexOf('=');
    if (at < 1) continue;
    const key = line.slice(0, at).trim();
    const raw = line.slice(at + 1).trim();
    if (!key || raw === '') continue;
    try { out[key] = JSON.parse(raw); } catch (e) { out[key] = raw; }
  }
  return out;
}

/** The recipients of an email channel: `me` is the owner, anything else an address. */
export function parseRecipients(text) {
  return String(text || '').split(/[,;\s]+/).filter(Boolean).map((r) => (r.toLowerCase() === 'me' ? {type: 'self'} : {type: 'email', address: r}));
}

/** The definition the API takes, built from the form state. */
export function deliveryFromState(s) {
  const channels = [];
  if (s.channels.inApp.on) channels.push({type: 'in_app', recipients: [{type: 'self'}]});
  if (s.channels.email.on) channels.push({type: 'email', profile_id: s.channels.email.profileId, recipients: parseRecipients(s.channels.email.recipients)});
  if (s.channels.s3.on) channels.push({type: 's3', profile_id: s.channels.s3.profileId, object_name: s.channels.s3.objectName});
  if (s.channels.webhook.on) channels.push({type: 'webhook', url: s.channels.webhook.url});
  const out = {
    kind: s.kind, name: s.name.trim(), target: {kind: s.targetKind, name: s.targetName}, schedule: {expression: s.cron.trim(), timezone: s.timezone.trim() || 'UTC'}, channels,
  };
  if (s.endpointId) out.endpoint_id = s.endpointId;
  const filters = parseFilters(s.filters);
  if (Object.keys(filters).length) out.filters = filters;
  if (s.kind === 'alert') {
    out.fire_on = s.fireOn;
    if (s.metric === 'results') {
      out.condition = {type: 'results', state: s.resultsState};
    } else {
      out.condition = {
        type: 'metric', metric: s.metric === 'row_count' ? {kind: 'row_count'} : {kind: 'column', aggregate: s.aggregate, column: s.column},
        against: s.against, operator: s.operator, value: s.operator === 'between' ? [number(s.value), number(s.value2)] : number(s.value),
      };
    }
  } else if (s.format) {
    out.format = s.format;
  }
  return out;
}

/** What is wrong with the form, in words; empty when it can be sent. */
export function problems(s) {
  const out = [];
  if (!s.name.trim()) out.push(gettext('Give it a name.'));
  if (!s.targetName) out.push(gettext('Choose what it watches.'));
  if (!s.cron.trim() || s.cron.trim().split(/\s+/).length !== 5) out.push(gettext('The schedule is a five-field cron expression.'));
  const c = s.channels;
  if (!c.inApp.on && !c.email.on && !c.s3.on && !c.webhook.on) out.push(gettext('Choose at least one channel.'));
  if ((c.email.on || c.s3.on) && !s.endpointId) out.push(gettext('Email and object storage use the delivery profiles of an endpoint: choose one.'));
  if (c.email.on && (!c.email.profileId || parseRecipients(c.email.recipients).length === 0)) out.push(gettext('Email needs a profile and at least one recipient.'));
  if (c.s3.on && (!c.s3.profileId || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/.test(c.s3.objectName))) out.push(gettext('Object storage needs a profile and an object name of letters, digits, dot, dash and underscore.'));
  if (c.webhook.on && !/^https:\/\//.test(c.webhook.url)) out.push(gettext('A webhook address starts with https://.'));
  if (s.kind === 'alert' && s.metric !== 'results') {
    if (s.metric === 'column' && !s.column) out.push(gettext('Choose the column the condition looks at.'));
    if (Number.isNaN(number(s.value)) || (s.operator === 'between' && Number.isNaN(number(s.value2)))) out.push(gettext('The condition needs a number.'));
  }
  if (s.kind === 'subscription' && (c.email.on || c.s3.on) && !s.format) out.push(gettext('A subscription sent as a file needs a format.'));
  return out;
}

const CHANNEL_NAMES = {in_app: gettext('in-app'), email: gettext('email'), s3: gettext('object storage'), webhook: gettext('webhook')};

/** `in-app, email (CSV)` for the list. */
export function channelSummary(def) {
  return (def?.channels || []).map((ch) => `${CHANNEL_NAMES[ch.type] || ch.type}${ch.type !== 'in_app' && def.format ? ` (${def.format.toUpperCase()})` : ''}`).join(', ');
}

/** The state word of the list: paused (with the reason), switched off, muted, or the breach state of an alert. */
export function stateText(d) {
  if (d.status === 'paused') return `${gettext('paused')}: ${(d.pause_reason || '').replace(/_/g, ' ')}`;
  if (d.switch?.state !== 'on') return gettext('off');
  if (d.muted_until) return gettext('muted');
  if (d.kind === 'alert') return {breach: gettext('breach'), ok: gettext('ok'), unknown: gettext('not checked')}[d.breach_state] || d.breach_state;
  return gettext('scheduled');
}

/** Two words for a failed run's code (the history shows the raw code beside them). */
export const OUTCOME_TEXT = {
  breach: gettext('breach'), ok: gettext('ok'), sent: gettext('sent'), misfired: gettext('missed (application was closed)'),
  connection_not_open: gettext('connection not open'), read_failed: gettext('could not read the data'), column_redacted: gettext('uses a hidden column'),
  column_missing: gettext('column missing'), result_truncated: gettext('result cut at the row limit'), paused: gettext('paused'), error: gettext('failed'),
};
