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
import gettext from 'sources/gettext';
import HomePage from './HomePage';
import {useMemberTiles} from './useMemberTiles';
import {HealthClient} from '../../modules/health_reporter/healthClient';

const day = (stamp) => stamp || '';

export function HealthReporterHome() {
  const members = useMemberTiles('health-reporter');
  const load = useCallback(async () => {
    let status = null;
    try { status = await new HealthClient().status(); } catch (e) { status = null; }
    const monitored = status ? status.hosts.length + status.services.length : 0;
    const t = status?.tactical;
    return {
      glance: [{id: 'monitored', value: monitored, unknown: !status, label: gettext('Hosts and services monitored')},
        ...(t ? [{id: 'unhandled', value: t.unhandled_hosts + t.unhandled_services, label: gettext('Unhandled problems')}] : [])],
      panels: [{id: 'built', title: gettext('Monitoring'), note: gettext('The check engine runs from the command line and the Status views read what it keeps. Acknowledgements, downtime, notifications and the status map are not built yet, so no problem counts as handled. Anything not yet checked is shown as not checked, never as good.'),
        lines: [{id: 'engine', label: gettext('Check engine (command line)'), state: 'built'}, {id: 'status', label: gettext('Status views'), state: 'built'}, {id: 'import', label: gettext('Nagios configuration import and export'), state: 'built'},
          {id: 'control', label: gettext('Acknowledge, downtime, comments'), state: 'planned'}, {id: 'map', label: gettext('Status map'), state: 'planned'}]}],
    };
  }, []);
  return <HomePage attentionFirst moduleId="health-reporter" title={gettext('Health Reporter')} load={load} start={members}
    empty={{start: gettext('Choose Problems, Hosts or Services in the Monitor Navigator. Tracing is available from Applications when enabled.'), attention: gettext('Nothing is monitored, so nothing is failing. Problems will appear here, worst first.'),
      recent: gettext('No recent monitoring work.'), panelsTitle: gettext('What is available')}}
    learn={[{id: 'unknown', label: gettext('Unknown is never green'), hint: gettext('Anything Robin cannot confirm is shown as unknown or not checked, never as good.')}]} />;
}
