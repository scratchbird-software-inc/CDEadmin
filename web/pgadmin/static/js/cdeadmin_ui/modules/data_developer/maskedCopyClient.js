/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/data_developer/masked_copy';

// A refusal in the host's own words (it never quotes a data value).
export function maskedCopyError(error) {
  return error?.response?.data?.errormsg || error?.message || 'The request failed.';
}

// Transport for pgadmin/cdeadmin/data_developer/routes.py. It carries no credential: a side is a registered server and a database.
export class MaskedCopyClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _post(action, body) {
    const response = await this.api.post(`${BASE}/${action}`, body);
    return response?.data?.data || null;
  }

  // The person's own data-moving work grouped for the Streams board: {needs_action, running, idle, counts, running_note}.
  async streams() {
    const response = await this.api.get('/cdeadmin/data_developer/streams');
    return response?.data?.data || {needs_action: [], running: [], idle: [], counts: {needs_action: 0, running: 0, idle: 0}};
  }

  // The promotion path, set on the Environments page of Data & Engine Manager; read-only here.
  async environments() {
    const response = await this.api.get('/cdeadmin/environments');
    return response?.data?.data || null;
  }

  // The test-data tool the engine's descriptor declares for a registered server: {engine, tab, label}.
  async testDataTool(sid) {
    const response = await this.api.post('/cdeadmin/data_developer/test_data_tool', {sid});
    return response?.data?.data || null;
  }

  tables(source) { return this._post('tables', {source}); }

  suggest(source, tables) { return this._post('suggest', {source, tables}); }

  check(request) { return this._post('check', request); }

  run(request) { return this._post('run', request); }
}
