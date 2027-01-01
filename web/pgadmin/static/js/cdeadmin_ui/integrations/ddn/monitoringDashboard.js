/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Monitoring dashboards come ready from the host: the measured data and the dashboard that shows it, in one answer.

import url_for from 'sources/url_for';

// The address of a monitoring route, under the path Studio is served from. `choices` are further words for it; those without a value are left out.
export function monitoringAddress(engine, part, {serverId, targetId, ...choices} = {}) {
  const query = new URLSearchParams();
  for(const [key, value] of Object.entries({sid: serverId, target_id: targetId || null, ...choices})) {
    if(value !== null && value !== undefined) query.set(key, value);
  }
  const known = url_for('cdeadmin_monitoring.fleet') || '/cdeadmin/api/monitoring/firebird';
  return known.replace(/firebird$/, `${engine}/${part}`) + (query.size ? `?${query}` : '');
}

// What the viewer shows: the chosen page, or the page the dashboard opens with.
export function dashboardPage(dashboard, page) {
  if(!dashboard) return null;
  const {format, entry, files, pages = []} = dashboard;
  return {format, entry, files, view: pages.includes(page) ? page : dashboard.view};
}
