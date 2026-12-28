/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/data_developer/move';

// Transport for pgadmin/cdeadmin/data_developer/move_routes.py. The file is sent as base64 with each request: the host keeps nothing between the preview and the run.
export class MoveDataClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _post(action, body) {
    const response = await this.api.post(`${BASE}/${action}`, body);
    return response?.data?.data || null;
  }

  preview(request) { return this._post('import/preview', request); }

  run(request) { return this._post('import/run', request); }

  tables(side) { return this._post('tables', {side}); }

  transferPlan(request) { return this._post('transfer/plan', request); }

  transferRun(request) { return this._post('transfer/run', request); }

  exportTables(request) { return this._post('export', request); }
}
