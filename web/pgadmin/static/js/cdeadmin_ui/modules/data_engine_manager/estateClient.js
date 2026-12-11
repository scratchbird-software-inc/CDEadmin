/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

// Transport for pgadmin/cdeadmin/estate/routes.py (DM-VER-01, DM-OPS-06). It carries no credential.
export class EstateClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async estate() {
    const response = await this.api.get('/cdeadmin/estate');
    return response?.data?.data || {rows: []};
  }

  async record(entry) {
    const response = await this.api.post('/cdeadmin/estate/records', entry);
    return response?.data?.data || null;
  }
}
