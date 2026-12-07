/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/reports';

// What a refusal says, for a person: the host's own message and, for an invalid template, where it is wrong.
export function reportError(error) {
  const data = error?.response?.data;
  if (data?.errormsg) return {message: data.errormsg, path: data.path || '', status: error.response.status};
  return {message: error?.message || 'The request failed.', path: '', status: 0};
}

// Transport for pgadmin/cdeadmin/report_templates/routes.py (docs/REPORTING.md RP-TPL). It carries no credential.
export class ReportClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _data(promise) {
    const response = await promise;
    return response?.data?.data || null;
  }

  list() { return this._data(this.api.get(`${BASE}/templates`)); }

  catalog() { return this._data(this.api.get(`${BASE}/catalog`)); }

  get(id) { return this._data(this.api.get(`${BASE}/templates/${encodeURIComponent(id)}`)); }

  create(name, template) { return this._data(this.api.post(`${BASE}/templates`, {name, template})); }

  importText(text, name) { return this._data(this.api.post(`${BASE}/templates/import`, {text, name})); }

  // Save the content; ``revision`` is the revision read, and a template that moved on is refused.
  save(id, template, revision) { return this._data(this.api.put(`${BASE}/templates/${encodeURIComponent(id)}`, {template, expected_revision: revision})); }

  remove(id, revision) {
    return this._data(this.api.delete(`${BASE}/templates/${encodeURIComponent(id)}`, {params: {expected_revision: revision}}));
  }

  setStatus(id, to, revision) {
    return this._data(this.api.post(`${BASE}/templates/${encodeURIComponent(id)}/status`, {to, expected_revision: revision}));
  }

  duplicate(id, name) { return this._data(this.api.post(`${BASE}/templates/${encodeURIComponent(id)}/duplicate`, {name})); }

  events(id) { return this._data(this.api.get(`${BASE}/templates/${encodeURIComponent(id)}/events`)); }

  version(id, version) { return this._data(this.api.get(`${BASE}/templates/${encodeURIComponent(id)}/versions/${version}`)); }

  exportUrl(id, version) {
    return `${BASE}/templates/${encodeURIComponent(id)}/export${version ? `?version=${version}` : ''}`;
  }

  // A preview of the template as it is now (saved or not): sample data, or real data the person may read. It writes nothing.
  preview(template, {parameters = {}, mode = 'sample', includeSensitive = false, version = null} = {}) {
    return this._data(this.api.post(`${BASE}/templates/preview`, {template, parameters, mode, include_sensitive: includeSensitive, version}));
  }
}
