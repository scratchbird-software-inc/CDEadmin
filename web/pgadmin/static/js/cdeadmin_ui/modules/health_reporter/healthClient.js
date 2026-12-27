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

// Transport for pgadmin/cdeadmin/health_reporter/routes.py (docs/HEALTH_REPORTER.md 5.6). Read-only; it carries no credential.
export class HealthClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _data(promise) {
    const response = await promise;
    return response?.data?.data || null;
  }

  status() { return this._data(this.api.get(`${BASE}/status`)); }

  detail(key) { return this._data(this.api.get(`${BASE}/detail/${encodeURIComponent(key)}`)); }
}
