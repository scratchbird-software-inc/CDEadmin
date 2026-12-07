/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Homes of the modules whose working surfaces are not all built (docs/UI_HOME_DESIGNS.md). Each shows what is real now (counts it can read, the tools that exist as tiles that open
// them) and says plainly what is planned, so no module opens to an empty area. Figures that need an engine that does not exist yet are not shown as zero.

import {useCallback} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import HomePage from './HomePage';
import {useMemberTiles} from './useMemberTiles';

const day = (stamp) => stamp || '';

export function HealthReporterHome() {
  const members = useMemberTiles('health-reporter');
  const load = useCallback(async () => ({
    glance: [{id: 'monitored', value: 0, label: gettext('Hosts and services monitored')}],
    panels: [{id: 'planned', title: gettext('Monitoring'), note: gettext('The monitoring engine is planned, not built: hosts, services, checks, notifications, downtime and the status map arrive with it. Until then nothing is monitored, so no host or service is shown as OK, and nothing here claims good health.'),
      lines: [{id: 'engine', label: gettext('Check engine'), state: 'planned'}, {id: 'import', label: gettext('Nagios configuration import'), state: 'planned'}, {id: 'map', label: gettext('Status map'), state: 'planned'}]}],
  }), []);
  return <HomePage attentionFirst moduleId="health-reporter" title={gettext('Health Reporter')} load={load} start={members}
    empty={{start: gettext('Add a host and import a Nagios configuration are planned. Tracing is available from Applications when enabled.'), attention: gettext('Nothing is monitored, so nothing is failing. Problems will appear here, worst first.'),
      recent: gettext('No recent monitoring work.'), panelsTitle: gettext('What is available')}}
    learn={[{id: 'unknown', label: gettext('Unknown is never green'), hint: gettext('Anything Robin cannot confirm is shown as unknown or not checked, never as good.')}]} />;
}
