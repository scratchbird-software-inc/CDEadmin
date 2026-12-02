/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Embeds of a job (docs/ANALYTICS_MODULE.md AN-DLV-08 to AN-DLV-10, mockup 29): the form state and the API definition. A parameter is exposed with one of three modes:
 * locked (the token's value is applied and the viewer cannot change it), editable (the viewer may), hidden (applied, not shown). A parameter that is not listed is
 * simply not exposed; there is no `off` mode.
 */

import gettext from 'sources/gettext';

export const PARAMETER_MODES = [
  {value: 'locked', label: gettext('locked: the token decides')},
  {value: 'editable', label: gettext('editable: the viewer may change it')},
  {value: 'hidden', label: gettext('hidden: applied, not shown')},
];
export const THEMES = [{value: 'auto', label: gettext('automatic')}, {value: 'light', label: gettext('light')}, {value: 'dark', label: gettext('dark')}];

export function emptyEmbed(job) {
  const first = job?.dashboards?.[0] ? {kind: 'dashboard', name: job.dashboards[0].name} : {kind: 'display', name: job?.displays?.[0]?.name || ''};
  return {id: null, revision: null, name: '', targetKind: first.kind, targetName: first.name, origins: '', parameters: [], lifetime: 600, theme: 'auto', title: true, border: true,
    download: false, requireJti: false};
}

export function stateFromEmbed(e) {
  const d = e.definition || {};
  return {id: e.id, revision: e.revision, name: d.name || e.name, targetKind: d.target?.kind || 'display', targetName: d.target?.name || '', origins: (d.origins || []).join('\n'),
    parameters: (d.parameters || []).map((p) => ({id: p.id, mode: p.mode})), lifetime: d.max_token_lifetime_seconds || 600, theme: d.display?.theme || 'auto',
    title: d.display?.title !== false, border: d.display?.border !== false, download: !!d.display?.download, requireJti: !!d.require_jti};
}

export const parseOrigins = (text) => String(text || '').split(/[\s,]+/).filter(Boolean);

/** The definition the API takes. Only what differs from the server's defaults is sent for the display options. */
export function embedFromState(s) {
  const out = {
    name: s.name.trim(), target: {kind: s.targetKind, name: s.targetName}, origins: parseOrigins(s.origins),
    parameters: s.parameters.filter((p) => p.id.trim()).map((p) => ({id: p.id.trim(), mode: p.mode})), max_token_lifetime_seconds: Number(s.lifetime),
  };
  if (s.requireJti) out.require_jti = true;
  const display = {};
  if (s.theme !== 'auto') display.theme = s.theme;
  if (!s.title) display.title = false;
  if (!s.border) display.border = false;
  if (s.download) display.download = true;
  if (Object.keys(display).length) out.display = display;
  return out;
}

export function problems(s) {
  const out = [];
  if (!s.name.trim()) out.push(gettext('Give it a name.'));
  if (!s.targetName) out.push(gettext('Choose what it shows.'));
  const origins = parseOrigins(s.origins);
  if (origins.some((o) => !/^https:\/\/[A-Za-z0-9.-]+(:\d+)?$/.test(o) && !/^http:\/\/localhost(:\d+)?$/.test(o))) out.push(gettext('An origin is exact, such as https://intranet.example.org (no wildcard, path or credentials).'));
  const ids = s.parameters.map((p) => p.id.trim()).filter(Boolean);
  if (new Set(ids).size !== ids.length) out.push(gettext('A parameter is listed once.'));
  if (!(Number(s.lifetime) >= 30)) out.push(gettext('A token lives at least 30 seconds.'));
  return out;
}

/** Why an embed is off, in words. */
export function statusText(e) {
  if (e.status === 'enabled') return gettext('on');
  if (e.status === 'revoked') return gettext('revoked');
  const why = {new: gettext('new: not switched on yet'), changed: gettext('changed: review it again'), user: gettext('switched off'),
    owner_lost_access: gettext('its owner lost access'), target_missing: gettext('what it showed was removed')}[e.disabled_reason];
  return `${gettext('off')}${why ? `: ${why}` : ''}`;
}
