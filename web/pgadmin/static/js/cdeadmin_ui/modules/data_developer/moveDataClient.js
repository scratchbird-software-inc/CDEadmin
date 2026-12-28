/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/data_developer/move/import';

// Transport for pgadmin/cdeadmin/data_developer/move_routes.py. The file is sent as base64 with each request: the host keeps nothing between the preview and the run.
export class MoveDataClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _post(action, body) {
    const response = await this.api.post(`${BASE}/${action}`, body);
    return response?.data?.data || null;
  }

  preview(request) { return this._post('preview', request); }

  run(request) { return this._post('run', request); }
}
