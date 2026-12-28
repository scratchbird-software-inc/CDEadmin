/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/data_developer/replication';

// Transport for pgadmin/cdeadmin/data_developer/repl_routes.py. Every refusal is the host's and travels as the error text.
export class ReplicationClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _post(action, body) {
    const response = await this.api.post(`${BASE}/${action}`, body);
    return response?.data?.data || null;
  }

  observe(side, lagSeconds) { return this._post('observe', {side, lag_seconds: lagSeconds}); }

  history(side) { return this._post('history', {side}); }

  plan(side) { return this._post('plan', {side}); }

  scheduleGet(id) { return this._post('schedule/get', {id}); }

  scheduleAuthorize(id, body) { return this._post('schedule/authorize', {id, ...body}); }

  scheduleLimit(id, lagSeconds) { return this._post('schedule/limit', {id, lag_seconds: lagSeconds}); }

  scheduleAct(action, id) { return this._post(`schedule/${action}`, {id}); }
}
