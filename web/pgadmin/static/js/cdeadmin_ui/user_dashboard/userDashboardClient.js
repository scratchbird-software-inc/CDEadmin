/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const SUMMARY = '/cdeadmin/user_dashboard/summary';

// Transport for pgadmin/cdeadmin/user_dashboard/routes.py. It carries no credential.
export class UserDashboardClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async summary() {
    const response = await this.api.get(SUMMARY);
    return response?.data?.data || null;
  }
}
