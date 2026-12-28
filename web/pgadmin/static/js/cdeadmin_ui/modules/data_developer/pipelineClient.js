/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/data_developer/etl';

// Transport for pgadmin/cdeadmin/data_developer/etl_routes.py. Every refusal is the host's and travels as the error text.
export class PipelineClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _post(action, body) {
    const response = await this.api.post(`${BASE}/${action}`, body);
    return response?.data?.data || null;
  }

  list() { return this._post('pipelines', {}); }

  get(id) { return this._post('get', {id}); }

  save(definition, id) { return this._post('save', {definition, id: id || undefined}); }

  remove(id) { return this._post('delete', {id}); }

  preview(definition) { return this._post('preview', {definition}); }

  run(id, body) { return this._post('run', {id, ...body}); }

  runs(id) { return this._post('runs', {id}); }

  settle(run) { return this._post('settle', {run}); }

  scheduleGet(id) { return this._post('schedule/get', {id}); }

  scheduleAuthorize(id, body) { return this._post('schedule/authorize', {id, ...body}); }

  scheduleAct(action, id) { return this._post(`schedule/${action}`, {id}); }
}
