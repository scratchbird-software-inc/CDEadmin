/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/data_developer/cdc';

// Transport for pgadmin/cdeadmin/data_developer/cdc_routes.py. Every refusal is the host's and travels as the error text.
export class CaptureClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _post(action, body) {
    const response = await this.api.post(`${BASE}/${action}`, body);
    return response?.data?.data || null;
  }

  list() { return this._post('flows', {}); }

  get(id) { return this._post('get', {id}); }

  save(flow, id) { return this._post('save', {flow, id: id || undefined}); }

  remove(id) { return this._post('delete', {id}); }

  baseline(id) { return this._post('baseline', {id}); }

  capture(id, typed) { return this._post('pass', {id, typed}); }

  decide(id, choice) { return this._post('decide', {id, choice}); }

  events(id, range) { return this._post('events', {id, ...range}); }

  exportEvents(id, range) { return this._post('export', {id, ...range}); }

  deliver(id, typed) { return this._post('deliver', {id, typed}); }

  replay(id, range, typed) { return this._post('replay', {id, ...range, typed}); }

  settle(id, deliveredSeq) { return this._post('settle', {id, delivered_seq: deliveredSeq}); }

  logSetup(id, typed) { return this._post('log/setup', {id, typed}); }

  logTeardown(id, typed) { return this._post('log/teardown', {id, typed}); }

  scheduleGet(id) { return this._post('schedule/get', {id}); }

  scheduleAuthorize(id, body) { return this._post('schedule/authorize', {id, ...body}); }

  scheduleAct(action, id) { return this._post(`schedule/${action}`, {id}); }
}
