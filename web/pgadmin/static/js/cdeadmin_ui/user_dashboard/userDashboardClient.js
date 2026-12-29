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
const RETENTION = '/cdeadmin/activity/retention';

// Transport for pgadmin/cdeadmin/user_dashboard/routes.py. It carries no credential.
export class UserDashboardClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  // The dashboard as the host decided to show it in `mode`: ordered tiles, tray, notifications. `notify`
  // says a desktop shell is there to show notifications; the browser's offset from UTC (minutes) lets the
  // host read quiet hours in the user's local time.
  async summary(mode = 'open', {notify = false, tzOffset = null} = {}) {
    const params = {mode};
    if (notify) params.notify = 1;
    if (Number.isInteger(tzOffset)) params.tz_offset = tzOffset;
    const response = await this.api.get(SUMMARY, {params});
    return response?.data?.data || null;
  }

  // {layout, catalog}: the user's layout, completed, and the tiles that exist.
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

  // How long the user's own activity journal is kept: {days, maximum}.
  async retention() {
    const response = await this.api.get(RETENTION);
    return response?.data?.data || null;
  }

  async setRetention(days) {
    const response = await this.api.put(RETENTION, {days});
    return response?.data?.data || null;
  }

  // The whole attention feed and its summary.
  async attention() {
    const response = await this.api.get(ATTENTION);
    return response?.data?.data || null;
  }

  // Mark items read; no ids marks everything in the feed.
  async markAttentionSeen(ids) {
    const response = await this.api.post(`${ATTENTION}/seen`, ids ? {ids} : {});
    return response?.data?.data || null;
  }

  async acknowledge(id) {
    const response = await this.api.post(`${ATTENTION}/${encodeURIComponent(id)}/acknowledge`, {});
    return response?.data?.data || null;
  }
}
