/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Publication of a job's dashboard to the dashboard server, and its devices (docs/ANALYTICS_MODULE.md AN-DASH-10, AN-DLV-12; mockup 29). Pure: the form state, the API
 * definition, and the address a device opens. A publication runs as the person who publishes it, and a device can only narrow what it shows.
 */

import gettext from 'sources/gettext';
import {parseFilters} from './deliveryModel';

export const THEMES = [{value: 'auto', label: gettext('automatic')}, {value: 'light', label: gettext('light')}, {value: 'dark', label: gettext('dark')}];

export function emptyPublication(job) {
  return {id: null, revision: null, name: '', dashboard: job?.dashboards?.[0]?.name || '', refresh: 60, theme: 'auto', title: true, border: true, filters: ''};
}

const filtersText = (f) => Object.entries(f || {}).map(([k, v]) => `${k} = ${typeof v === 'string' ? v : JSON.stringify(v)}`).join('\n');

export function statePublication(p) {
  const d = p.definition || {};
  return {id: p.id, revision: p.revision, name: d.name || p.name, dashboard: d.dashboard || '', refresh: d.refresh_seconds || 60, theme: d.theme || 'auto', title: d.show_title !== false,
    border: d.border !== false, filters: filtersText(d.fixed_filters)};
}

export function publicationFromState(s) {
  const out = {name: s.name.trim(), dashboard: s.dashboard, refresh_seconds: Number(s.refresh)};
  if (s.theme !== 'auto') out.theme = s.theme;
  if (!s.title) out.show_title = false;
  if (!s.border) out.border = false;
  const fixed = parseFilters(s.filters);
  if (Object.keys(fixed).length) out.fixed_filters = fixed;
  return out;
}

export function problems(s) {
  const out = [];
  if (!s.name.trim()) out.push(gettext('Give it a name.'));
  if (!s.dashboard) out.push(gettext('Choose the dashboard to publish.'));
  if (!(Number(s.refresh) >= 10 && Number(s.refresh) <= 3600)) out.push(gettext('A device refreshes every 10 to 3600 seconds.'));
  return out;
}

/** A device's own filters, one per line. They are added to the publication's and can never change them. */
export const deviceFilters = (text) => parseFilters(text);

/** The address to give a device: the token is in the fragment, which a browser never sends to the server, so it is in no log. */
export const deviceAddress = (origin, page, token) => `${origin}${page}#token=${token}`;

export function statusText(p) {
  if (p.status === 'enabled') return gettext('on');
  const why = {new: gettext('new: not switched on yet'), changed: gettext('changed: review it again'), user: gettext('switched off'),
    publisher_lost_access: gettext('its publisher lost access'), dashboard_missing: gettext('the dashboard was removed')}[p.disabled_reason];
  return `${gettext('off')}${why ? `: ${why}` : ''}`;
}
