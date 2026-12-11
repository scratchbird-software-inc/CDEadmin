/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

// Transport for pgadmin/cdeadmin/estate/routes.py, /cdeadmin/environments (DM-ENV-01). It carries no credential.
export class EnvironmentsClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async read() {
    const response = await this.api.get('/cdeadmin/environments');
    return response?.data?.data || null;
  }

  async save(path) {
    const response = await this.api.put('/cdeadmin/environments', {path});
    return response?.data?.data || null;
  }

  async reset() {
    const response = await this.api.delete('/cdeadmin/environments');
    return response?.data?.data || null;
  }
}
