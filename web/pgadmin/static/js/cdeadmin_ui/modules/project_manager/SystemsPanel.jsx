/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Version currency (docs/PROJECT_MANAGER.md PM-SYS-01): each database asset's engine version against the date it stops being supported. The host decides (work_store/system_checks.py);
// a database with no known date reads "not tracked", never fine.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {workErrorMessage} from './workClient';
import {CommandBinder} from './pmCommands';

const LABEL = {unsupported: gettext('Unsupported'), ending_soon: gettext('Ending soon'), supported: gettext('Supported'), unknown: gettext('Unknown'), not_tracked: gettext('Not tracked')};
const SOURCE = {policy: gettext('project policy'), entered: gettext('entered on the asset'), none: ''};

export default function SystemsPanel({client}) {
  const [report, setReport] = useState({items: [], counts: {}});
  const [problem, setProblem] = useState('');
  const load = useCallback(async () => {
    try { setReport(await client.versionCurrency()); setProblem(''); } catch (e) { setProblem(workErrorMessage(e)); }
  }, [client]);
  useEffect(() => { load(); }, [load]);
  const c = report.counts || {};
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}} data-testid="systems-panel">
      <CommandBinder commands={{'systems.refresh': () => load()}} />
      <h3 style={{margin: 0}}>{gettext('Version currency')}</h3>
      {problem ? <div role="alert">{problem}</div> : null}
      <p style={{margin: 0}}>
        {gettext('%s unsupported, %s ending soon, %s supported, %s unknown, %s not tracked.', c.unsupported || 0, c.ending_soon || 0, c.supported || 0, c.unknown || 0, c.not_tracked || 0)}
      </p>
      <table style={{borderCollapse: 'collapse', width: '100%'}} aria-label={gettext('Database versions')}>
        <thead><tr><th>{gettext('Database')}</th><th>{gettext('Engine')}</th><th>{gettext('Version')}</th><th>{gettext('State')}</th><th>{gettext('Support ends')}</th><th>{gettext('Days')}</th><th>{gettext('From')}</th></tr></thead>
        <tbody>
          {report.items.map((r) => (
            <tr key={r.id} title={r.note || ''}>
              <td>{r.name}</td><td>{r.engine}</td><td>{r.version}</td><td>{LABEL[r.state] || r.state}</td><td>{r.support_ends || ''}</td>
              <td>{r.days === null || r.days === undefined ? '' : r.days}</td><td>{SOURCE[r.source] || ''}</td>
            </tr>))}
          {report.items.length ? null : <tr><td colSpan={7}>{gettext('No database assets yet.')}</td></tr>}
        </tbody>
      </table>
      <p style={{margin: 0}}>{gettext('Version and dates are what each asset holds, as of its last update. Studio knows PostgreSQL\'s policy; for other engines enter "Support ends" on the asset.')}</p>
    </Box>
  );
}
SystemsPanel.propTypes = {client: PropTypes.object.isRequired};
