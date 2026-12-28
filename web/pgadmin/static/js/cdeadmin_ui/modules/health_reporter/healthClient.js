/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/health';

export function healthError(error) {
  const data = error?.response?.data;
  if (data?.errormsg) return {message: data.errormsg, status: error.response.status};
  return {message: error?.message || 'The request failed.', status: 0};
}

// Transport for pgadmin/cdeadmin/health_reporter/routes.py (docs/HEALTH_REPORTER.md 5.6). It carries no credential; the control, configuration and import calls change state and are checked by the routes.
export class HealthClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _data(promise) {
    const response = await promise;
    return response?.data?.data || null;
  }

  status() { return this._data(this.api.get(`${BASE}/status`)); }

  // path: a main configuration file on this machine. apply false is a preview and keeps nothing.
  importConfiguration(path, apply = false) { return this._data(this.api.post(`${BASE}/import`, {path, apply})); }

  exportUrl() { return `${BASE}/export`; }

  acknowledge(key, comment, sticky) { return this._data(this.api.post(`${BASE}/control/acknowledge`, {key, comment, sticky})); }

  removeAcknowledgement(key) { return this._data(this.api.delete(`${BASE}/control/acknowledge`, {data: {key}})); }

  addComment(key, text) { return this._data(this.api.post(`${BASE}/control/comment`, {key, text})); }

  deleteComment(id) { return this._data(this.api.delete(`${BASE}/control/comment`, {data: {id}})); }

  scheduleDowntime(key, start, end, comment, children, flexible = false, duration = null) {
    return this._data(this.api.post(`${BASE}/control/downtime`, {key, start, end, comment, children, ...(flexible ? {flexible: true, duration} : {})}));
  }

  submitPassive(key, state, output) { return this._data(this.api.post(`${BASE}/control/passive`, {key, state, output})); }

  cancelDowntime(id) { return this._data(this.api.delete(`${BASE}/control/downtime`, {data: {id}})); }

  checkNow(keys) { return this._data(this.api.post(`${BASE}/control/check`, {keys})); }

  notifications(key) { return this._data(this.api.get(`${BASE}/notifications`, {params: key ? {key} : {}})); }

  options() { return this._data(this.api.get(`${BASE}/config/options`)); }

  setOption(name, value) { return this._data(this.api.put(`${BASE}/config/option`, {name, value})); }

  resetOption(name) { return this._data(this.api.delete(`${BASE}/config/option`, {data: {name}})); }

  setSwitch(key, name, value) { return this._data(this.api.post(`${BASE}/control/switch`, {key, name, value})); }

  switches() { return this._data(this.api.get(`${BASE}/control/switches`)); }

  engine() { return this._data(this.api.get(`${BASE}/engine`)); }

  availabilityReport(start, end, type, place) { return this._data(this.api.get(`${BASE}/reports/availability`, {params: {start, end, ...(type ? {type} : {}), ...(place ? {place} : {})}})); }

  alertReport(start, end, place) { return this._data(this.api.get(`${BASE}/reports/alerts`, {params: {start, end, ...(place ? {place} : {})}})); }

  eventReport(start, end, kinds, place) { return this._data(this.api.get(`${BASE}/reports/events`, {params: {start, end, ...(kinds ? {kinds} : {}), ...(place ? {place} : {})}})); }

  hierarchy() { return this._data(this.api.get(`${BASE}/hierarchy`)); }

  setLevels(names) { return this._data(this.api.put(`${BASE}/hierarchy/levels`, {names})); }

  addPlace(name, parent) { return this._data(this.api.post(`${BASE}/hierarchy/place`, {name, parent})); }

  changePlace(id, body) { return this._data(this.api.put(`${BASE}/hierarchy/place/${id}`, body)); }

  deletePlace(id) { return this._data(this.api.delete(`${BASE}/hierarchy/place/${id}`)); }

  placeHosts(id, keys) { return this._data(this.api.post(`${BASE}/hierarchy/place/${id}/objects`, {keys})); }

  configSummary() { return this._data(this.api.get(`${BASE}/config`)); }

  configNames() { return this._data(this.api.get(`${BASE}/config/names`)); }

  configObjects(type, templates = false) { return this._data(this.api.get(`${BASE}/config/objects`, {params: {type, templates: templates ? 1 : 0}})); }

  configObject(index) { return this._data(this.api.get(`${BASE}/config/object/${index}`)); }

  configAdd(type, attrs) { return this._data(this.api.post(`${BASE}/config/object`, {type, attrs})); }

  configSave(index, attrs) { return this._data(this.api.put(`${BASE}/config/object/${index}`, {attrs})); }

  configDelete(index) { return this._data(this.api.delete(`${BASE}/config/object/${index}`)); }

  configDuplicate(index, name) { return this._data(this.api.post(`${BASE}/config/object/${index}/duplicate`, {name})); }

  detail(key) { return this._data(this.api.get(`${BASE}/detail/${encodeURIComponent(key)}`)); }
}
