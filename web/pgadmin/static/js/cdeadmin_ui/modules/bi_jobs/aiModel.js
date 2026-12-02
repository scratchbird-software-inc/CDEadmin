/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * AI drafting of a display (docs/ANALYTICS_MODULE.md AN-AI-01). Pure: the provider form, what a draft says in words, and which providers a person may pick. A provider never holds a
 * key; the key is typed for a request, lives only in the dialog's memory and is never stored.
 */

import gettext from 'sources/gettext';

export const emptyProvider = () => ({id: '', label: '', family: 'openai.chat@1', baseUrl: '', models: '', defaultModel: '', timeout: 60, maxTokens: 4096, headers: ''});

export function stateFromProvider(p) {
  return {id: p.id, label: p.label, family: p.family, baseUrl: p.base_url, models: (p.models || []).join(', '), defaultModel: p.default_model || '', timeout: p.timeout || 60,
    maxTokens: p.max_tokens || 4096, headers: Object.entries(p.headers || {}).map(([k, v]) => `${k}: ${v}`).join('\n')};
}

const parseHeaders = (text) => Object.fromEntries(String(text || '').split('\n').map((l) => l.split(/:(.*)/s)).filter((p) => p[0].trim() && (p[1] || '').trim())
  .map(([k, v]) => [k.trim(), v.trim()]));

export function providerFromState(s) {
  const models = s.models.split(/[\s,]+/).filter(Boolean);
  const out = {id: s.id.trim(), label: s.label.trim() || s.id.trim(), family: s.family, base_url: s.baseUrl.trim(), models, timeout: Number(s.timeout), max_tokens: Number(s.maxTokens)};
  if (s.defaultModel.trim()) out.default_model = s.defaultModel.trim();
  const headers = parseHeaders(s.headers);
  if (Object.keys(headers).length) out.headers = headers;
  return out;
}

export function providerProblems(s) {
  const out = [];
  if (!/^[a-z][a-z0-9_-]{1,39}$/.test(s.id.trim())) out.push(gettext('An id is 2 to 40 characters: a-z, 0-9, dash or underscore, starting with a letter.'));
  if (!/^https?:\/\/[^\s/?#@]+(\/[^\s?#]*)?$/.test(s.baseUrl.trim())) out.push(gettext('The base address is an http or https address with no credentials or query.'));
  if (!(Number(s.timeout) >= 5 && Number(s.timeout) <= 120)) out.push(gettext('The timeout is 5 to 120 seconds.'));
  if (!(Number(s.maxTokens) >= 256 && Number(s.maxTokens) <= 32768)) out.push(gettext('Maximum tokens is 256 to 32768.'));
  return out;
}

/** Providers the person may pick, available ones first. */
export const pickable = (providers) => [...(providers || [])].sort((a, b) => Number(b.available) - Number(a.available) || a.label.localeCompare(b.label));

/** Is the AI control worth showing at all: the server has AI on and at least one provider can be used. */
export const aiAvailable = (catalog) => !!catalog?.enabled && (catalog.items || []).some((p) => p.available);

/** What a draft says, in a few lines for a person to review. */
export function draftLines(draft) {
  if (!draft) return [];
  const m = draft.mapping || {};
  const a = draft.aggregate;
  const lines = [`${gettext('Name')}: ${draft.name}`, `${gettext('Chart')}: ${draft.chart_type}`, `${gettext('Datasource')}: ${(draft.datasources || [])[0] || ''}`];
  const axes = Object.entries(m).map(([k, v]) => `${k.toUpperCase()} = ${v}`).join(', ');
  if (axes) lines.push(`${gettext('Columns')}: ${axes}`);
  if (a) lines.push(`${gettext('Aggregate')}: ${a.function}${a.value ? `(${a.value})` : ''}${a.group_by ? ` ${gettext('by')} ${a.group_by}` : ''}`);
  return lines;
}

/** A change to an existing display of the same name, in words. */
export const diffLines = (diff) => Object.entries(diff || {}).map(([k, v]) => `${k}: ${JSON.stringify(v.was)} → ${JSON.stringify(v.draft)}`);
