/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Analytics Home (docs/UI_HOME_DESIGNS.md, mockup analytics/00-home.html): jobs at a glance by status, the jobs awaiting approval, where you left off, how to start, and what is
// switched off. It shows what the job list already holds; a figure the page cannot know (a refresh that failed) is not invented.

import {useCallback} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import HomePage from '../../shell/home/HomePage';

const day = (stamp) => stamp || '';

export function analyticsHomeData(jobs, library, open) {
  const live = jobs.filter((j) => !j.deprecated && j.status !== 'DEPRECATED');
  const count = (status) => live.filter((j) => j.status === status).length;
  const byId = new Map(jobs.map((j) => [j.job_id, j]));
  const recent = (library?.recents || []).map((id) => byId.get(id)).filter(Boolean).slice(0, 5)
    .map((j) => ({id: j.job_id, label: j.name, detail: `${gettext('job')} · ${j.status}`, when: day(j.updated_at), onOpen: () => open(j.job_id)}));
  const attention = live.filter((j) => j.status === 'PENDING').map((j) => ({id: j.job_id, label: `${j.name} ${gettext('awaits approval')}`, detail: 'PENDING', severity: 'warning',
    when: day(j.updated_at), onOpen: () => open(j.job_id)}));
  return {
    glance: [
      {id: 'jobs', value: live.length, label: gettext('Jobs')}, {id: 'wip', value: count('WIP'), label: 'WIP'}, {id: 'draft', value: count('DRAFT'), label: 'DRAFT'},
      {id: 'pending', value: count('PENDING'), label: 'PENDING', tone: count('PENDING') ? 'warn' : 'neutral'}, {id: 'approved', value: count('APPROVED'), label: 'APPROVED', tone: 'ok'},
      {id: 'refresh', value: 0, unknown: true, label: gettext('Refresh failures')},
    ],
    recent, attention,
    panels: [
      {id: 'status', title: gettext('Jobs by status'), bar: [
        {label: 'APPROVED', value: count('APPROVED'), color: '#2e7d32'}, {label: 'PENDING', value: count('PENDING'), color: '#b45309'},
        {label: 'DRAFT', value: count('DRAFT'), color: '#6b7280'}, {label: 'WIP', value: count('WIP'), color: '#9ca3af'}],
        empty: gettext('No jobs yet.')},
      {id: 'delivery', title: gettext('Refresh and delivery'), note: gettext('Alerts, subscriptions, embeds and the dashboard server are off until an administrator enables each one in Settings. Refresh results are in the Monitor.')},
    ],
  };
}

export default function AnalyticsHome({jobs, library, handlers, open}) {
  const load = useCallback(() => analyticsHomeData(jobs, library, open), [jobs, library, open]);
  const start = [
    {id: 'new-job', label: gettext('New job'), hint: gettext('connections, datasources, displays'), onClick: handlers.newJob},
    {id: 'import', label: gettext('Import a dashboard'), hint: gettext('from Metabase or Superset'), onClick: handlers.importBundle},
    {id: 'monitor', label: gettext('Open the Monitor'), hint: gettext('refreshes, deliveries and the result allowance'), onClick: handlers.showMonitor},
    {id: 'template', label: gettext('Use a template'), hint: gettext('sales, finance, operations'), disabled: true, reason: gettext('Templates are planned, not available yet.')},
    {id: 'cube', label: gettext('Use a cube'), hint: gettext('pivot and drill an accepted cube'), disabled: true, reason: gettext('The cube explorer is planned, not available yet.')},
  ];
  const learn = [
    {id: 'jobs', label: gettext('What is a job?'), hint: gettext('A job holds its connections, datasources and displays, and moves WIP, DRAFT, PENDING, APPROVED.')},
    {id: 'cache', label: gettext('Live, cached or local'), hint: gettext('A cached datasource is pulled into the local database; writes go to that copy only.')},
  ];
  return <HomePage moduleId="analytics" title={gettext('Analytics')} load={load} start={start} learn={learn}
    empty={{recent: gettext('No recent jobs. Open a job in the navigator and it will appear here.'), attention: gettext('No job awaits your approval.')}} />;
}

AnalyticsHome.propTypes = {jobs: PropTypes.array.isRequired, library: PropTypes.object, handlers: PropTypes.object.isRequired, open: PropTypes.func.isRequired};
