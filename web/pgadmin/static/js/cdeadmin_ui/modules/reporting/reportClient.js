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

  // A sheet of an XLSX or ODS the person chose, read as an imported data set (nothing is stored; the template holds it once saved).
  importWorkbook(payload) { return this._data(this.api.post(`${BASE}/templates/import-workbook`, payload)); }

  // A preview of the template as it is now (saved or not): sample data, or real data the person may read. It writes nothing.
  preview(template, {parameters = {}, mode = 'sample', includeSensitive = false, version = null} = {}) {
    return this._data(this.api.post(`${BASE}/templates/preview`, {template, parameters, mode, include_sensitive: includeSensitive, version}));
  }

  // -- standard templates, reports, sending and schedules (docs/REPORTING.md phases 3 to 6) -----------------------------------------------------------------------------
  standard() { return this._data(this.api.get(`${BASE}/standard`)); }

  copyStandard(key, name) { return this._data(this.api.post(`${BASE}/standard/${encodeURIComponent(key)}/copy`, {name})); }

  updatePlan(templateId) { return this._data(this.api.get(`${BASE}/templates/${encodeURIComponent(templateId)}/update-plan`)); }

  applyUpdate(templateId, choices, revision) {
    return this._data(this.api.post(`${BASE}/templates/${encodeURIComponent(templateId)}/apply-update`, {choices, expected_revision: revision}));
  }

  reports(params = {}) { return this._data(this.api.get(`${BASE}/items`, {params})); }

  generate(templateId, parameters, name) { return this._data(this.api.post(`${BASE}/items`, {template_id: templateId, parameters, name})); }

  report(id) { return this._data(this.api.get(`${BASE}/items/${encodeURIComponent(id)}`)); }

  reportEvents(id) { return this._data(this.api.get(`${BASE}/items/${encodeURIComponent(id)}/events`)); }

  removeReport(id, revision) { return this._data(this.api.delete(`${BASE}/items/${encodeURIComponent(id)}`, {params: {expected_revision: revision}})); }

  regenerate(id, revision, only) {
    return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/regenerate`, {expected_revision: revision, ...(only ? {only} : {})}));
  }

  // One edit: ``action`` is edit, revert, resolve, add, edit_written, remove or move (see report_routes.py).
  editPart(id, revision, action, fields = {}) {
    return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/parts`, {expected_revision: revision, action, ...fields}));
  }

  renameReport(id, revision, name) { return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/rename`, {expected_revision: revision, name})); }

  setReportStatus(id, revision, to) { return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/status`, {expected_revision: revision, to})); }

  addApprover(id, revision, name, role) { return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/approvers`, {expected_revision: revision, name, role})); }

  sign(id, revision, decision, note) { return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/sign`, {expected_revision: revision, decision, note})); }

  downloadUrl(id, format, includeSensitive = false) {
    return `${BASE}/items/${encodeURIComponent(id)}/download/${format}${includeSensitive ? '?include_sensitive=1' : ''}`;
  }

  sendPreview(id, request) { return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/send/preview`, request)); }

  send(id, request) { return this._data(this.api.post(`${BASE}/items/${encodeURIComponent(id)}/send`, request)); }

  sends(id) { return this._data(this.api.get(`${BASE}/items/${encodeURIComponent(id)}/sends`)); }

  confirmSend(sendId, delivered) { return this._data(this.api.post(`${BASE}/sends/${encodeURIComponent(sendId)}/confirm`, {delivered})); }

  delivery() { return this._data(this.api.get(`${BASE}/delivery`)); }

  saveGroup(name, addresses) { return this._data(this.api.post(`${BASE}/groups`, {name, addresses})); }

  removeGroup(name) { return this._data(this.api.delete(`${BASE}/groups/${encodeURIComponent(name)}`)); }

  schedules() { return this._data(this.api.get(`${BASE}/schedules`)); }

  createSchedule(name, templateId, definition) { return this._data(this.api.post(`${BASE}/schedules`, {name, template_id: templateId, definition})); }

  updateSchedule(id, revision, fields) { return this._data(this.api.put(`${BASE}/schedules/${encodeURIComponent(id)}`, {expected_revision: revision, ...fields})); }

  removeSchedule(id, revision) { return this._data(this.api.delete(`${BASE}/schedules/${encodeURIComponent(id)}`, {params: {expected_revision: revision}})); }

  runSchedule(id) { return this._data(this.api.post(`${BASE}/schedules/${encodeURIComponent(id)}/run`, {})); }

  gitHistory(templateId) { return this._data(this.api.get(`${BASE}/templates/${encodeURIComponent(templateId)}/git`)); }

  gitSave(templateId) { return this._data(this.api.post(`${BASE}/templates/${encodeURIComponent(templateId)}/git`, {})); }

  gitLoad(templateId, commit, name) { return this._data(this.api.post(`${BASE}/templates/${encodeURIComponent(templateId)}/git/load`, {commit, name})); }

  recipients() { return this._data(this.api.get(`${BASE}/recipients`)); }

  approveRecipient(kind, value) { return this._data(this.api.post(`${BASE}/recipients`, {kind, value})); }

  unapproveRecipient(kind, value) { return this._data(this.api.delete(`${BASE}/recipients`, {params: {kind, value}})); }
}
