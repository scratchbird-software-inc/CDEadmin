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
const LAYOUT = '/cdeadmin/user_dashboard/layout';
const ATTENTION = '/cdeadmin/user_dashboard/attention';

// Transport for pgadmin/cdeadmin/user_dashboard/routes.py. It carries no credential.
export class UserDashboardClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async summary() {
    const response = await this.api.get(SUMMARY);
    return response?.data?.data || null;
  }

  async layout() {
    const response = await this.api.get(LAYOUT);
    return response?.data?.data || null;
  }

  async saveLayout(layout) {
    const response = await this.api.put(LAYOUT, layout);
    return response?.data?.data || null;
  }

  async resetLayout() {
    const response = await this.api.delete(LAYOUT);
    return response?.data?.data || null;
  }

  async markSeen(ids = null) {
    const response = await this.api.post(`${ATTENTION}/seen`, ids ? {ids} : {});
    return response?.data?.data || null;
  }

  async acknowledge(id) {
    const response = await this.api.post(`${ATTENTION}/${encodeURIComponent(id)}/acknowledge`, {});
    return response?.data?.data || null;
  }
}
