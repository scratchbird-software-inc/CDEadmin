/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Monitor Navigator (docs/visual-specification/health-reporter.md): Health Reporter's left drawer. The views of the Status surface with their counts, then the host
// groups. Choosing one shows it in the work area.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {TreeRow} from '../../navigation/AdvancedNavigation';
import {HealthClient} from './healthClient';
import {healthSelection, useHealthSelection} from './healthSelection';

export default function HealthNavigator({client}) {
  const health = useMemo(() => client || new HealthClient(), [client]);
  const selection = useHealthSelection();
  const [data, setData] = useState(null);
  useEffect(() => {
    let live = true;
    health.status().then((answer) => { if (live) setData(answer); }).catch(() => { if (live) setData(null); });
    return () => { live = false; };
  }, [health, selection.changes]);
  const t = data?.tactical;
  const problems = t ? t.unhandled_hosts + t.unhandled_services : null;
  const rows = [
    ['tactical', gettext('Tactical overview'), null], ['problems', gettext('Problems'), problems], ['hosts', gettext('Hosts'), data ? data.hosts.length : null],
    ['services', gettext('Services'), data ? data.services.length : null], ['groups', gettext('Groups'), data ? data.groups.length : null], ['outages', gettext('Outages'), data ? data.outages.length : null], ['notifications', gettext('Notifications'), null], ['configure', gettext('Configure'), null], ['containment', gettext('Containment'), null], ['reports', gettext('Reports'), null], ['engine', gettext('Engine'), null], ['control', gettext('Control panel'), null], ['settings', gettext('Engine settings'), null], ['import', gettext('Import and export'), null],
  ];
  // The rest of the module's views (Home's Start group reaches the same ones): the navigator is the module's whole tree.
  const manage = [
    ['configure', gettext('Configure')], ['notifications', gettext('Notifications')], ['settings', gettext('Settings')], ['control', gettext('Control')],
    ['engine', gettext('Engine')], ['reports', gettext('Reports')], ['containment', gettext('Containment')], ['import', gettext('Import and export')],
  ];
  return (
    <Box role="tree" aria-label={gettext('Monitor Navigator')} data-testid="health-navigator" sx={{width: '100%', minWidth: 0, overflowX: 'hidden', contain: 'inline-size'}}>
      {rows.map(([id, label, count]) => (
        <TreeRow key={id} level={1} label={label} trailing={count === null ? '' : String(count)} selected={selection.view === id} onSelect={() => healthSelection.set({view: id, key: null})} />))}
      <Box role="presentation" sx={{padding: '8px 12px 2px', fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', opacity: 0.7}}>{gettext('Manage')}</Box>
      {manage.map(([id, label]) => (
        <TreeRow key={id} level={1} label={label} trailing="" selected={selection.view === id} onSelect={() => healthSelection.set({view: id, key: null})} />
      ))}
      {data && !data.configured ? <Box sx={{padding: '8px 12px', opacity: 0.8}}>{gettext('Nothing is monitored yet. Choose Import and export to bring in a Nagios configuration.')}</Box> : null}
    </Box>
  );
}

HealthNavigator.propTypes = {client: PropTypes.object};
