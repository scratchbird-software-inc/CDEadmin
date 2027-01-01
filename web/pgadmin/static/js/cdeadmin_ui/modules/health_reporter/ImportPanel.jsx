/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Import and export of a Nagios configuration (docs/HEALTH_REPORTER.md 5.8, HR-NAG-IMP-01 and IMP-03). Choose the main configuration file on this machine, read it as a
// preview (nothing is kept), see what was not taken, then import. Importing replaces the configuration kept and never switches command execution on (HR-D9). Export
// downloads the configuration kept as Nagios files. Resource macro values are not held (IMP-02 is not built), so they are never written.

import {useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {CommandBinder} from './healthCommands';
import {healthError} from './healthClient';
import {healthSelection} from './healthSelection';

export default function ImportPanel({client}) {
  const [path, setPath] = useState('');
  const [report, setReport] = useState(null);
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const field = useRef(null);
  const last = useRef('');
  const run = async (apply) => {
    const chosen = path.trim() || last.current;
    if (!chosen) { setMessage(gettext('Type the path of the main configuration file (nagios.cfg) first.')); return; }
    setBusy(true); setMessage(null);
    try {
      const answer = await client.importConfiguration(chosen, apply);
      last.current = chosen;
      setReport(answer);
      if (apply) healthSelection.changed();
    } catch (error) { setMessage(healthError(error).message); } finally { setBusy(false); }
  };
  useEffect(() => { field.current?.querySelector?.('input')?.focus?.(); }, []);
  const commands = {
    'health.import.choose': () => field.current?.querySelector?.('input')?.focus?.(),
    'health.import.preview': () => run(false), 'health.import.apply': () => run(true),
    'health.export': () => { window.location.assign(client.exportUrl()); },
  };
  return (
    <Box data-testid="health-import" sx={{padding: 2}}>
      <CommandBinder commands={commands} />
      <Stack sx={{gap: 1.5}}>
        <p style={{margin: 0}}>{gettext('Read a Nagios configuration from this machine, see what Studio could not take, then import it. A preview keeps nothing. An import replaces the configuration Studio holds. It never turns on running commands; that stays off until an administrator enables it.')}</p>
        <Box ref={field} sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Main configuration file (nagios.cfg)')} value={path} onChange={(event) => setPath(event.target.value)}
            onKeyDown={(event) => { if (event.key === 'Enter') run(false); }} />
          <Button onClick={() => run(false)} disabled={busy}>{gettext('Preview')}</Button>
          <Button intent="primary" onClick={() => run(true)} disabled={busy || !report || report.applied}>{gettext('Import')}</Button>
          <Button onClick={() => { window.location.assign(client.exportUrl()); }}>{gettext('Export as Nagios files')}</Button>
        </Box>
        {message ? <div role="alert">{message}</div> : null}
        {report ? (
          <Box component="section" aria-label={gettext('Report')}>
            <p role="status" style={{margin: '0 0 8px'}}>
              {report.applied ? gettext('Imported') : gettext('Preview only, nothing kept')}: {report.counts.definitions} {gettext('definitions from')} {report.counts.files} {gettext('files')}, {report.counts.checks} {gettext('checks')}.
              {' '}{report.errors} {gettext('errors')}, {report.warnings} {gettext('warnings')}.
            </p>
            {report.findings.length ? (
              <table aria-label={gettext('What was not taken or needs a look')} style={{borderCollapse: 'collapse', width: '100%'}}>
                <thead><tr><th scope="col" style={{textAlign: 'left'}}>{gettext('Kind')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('What')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Where')}</th></tr></thead>
                <tbody>{report.findings.map((f, i) => (
                  <tr key={i}><td>{f.severity === 'error' ? gettext('Error') : gettext('Warning')}</td><td>{f.message}</td><td>{f.file ? `${f.file}${f.line ? `:${f.line}` : ''}` : ''}</td></tr>))}</tbody>
              </table>) : <div>{gettext('Nothing was left out.')}</div>}
            {report.finding_total > report.findings.length ? <div>{gettext('Only the first')} {report.findings.length} {gettext('of')} {report.finding_total} {gettext('are shown.')}</div> : null}
          </Box>) : null}
      </Stack>
    </Box>
  );
}

ImportPanel.propTypes = {client: PropTypes.object.isRequired};
