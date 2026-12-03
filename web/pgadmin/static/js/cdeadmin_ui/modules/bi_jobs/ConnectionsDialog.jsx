/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Choose the job's connections from the connections currently open in the Data Navigator
 * (docs/ANALYTICS_JOB_MODEL.md section 4). The job keeps a reference (server and database target) and the account and database
 * names for display; passwords stay in the vault. A saved connection that is not open now is listed as not connected and
 * is kept unless the user clears it.
 */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import getApiInstance from 'sources/api_instance';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {Checkbox} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {useSQLConnections} from '../../editors/SQLConnections';
import {connectionRefFor, connectionRowFromEntry} from './jobModel';

const cell = {padding: '4px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', verticalAlign: 'middle'};

/** Server details (account and database) for display, from the navigator's server list. */
async function serverNodes(api) {
  try {
    const response = await api.get('/browser/server/nodes/1/');
    const nodes = response?.data?.result || [];
    return Object.fromEntries(nodes.map((n) => [String(n._id), n]));
  } catch (error) {
    return {};
  }
}

export function ConnectionsDialog({open, saved, onSave, onClose, busy = false}) {
  const {entries} = useSQLConnections();
  const [chosen, setChosen] = useState(new Set());
  const [nodes, setNodes] = useState({});

  useEffect(() => {
    if (!open) return;
    setChosen(new Set((saved || []).map((c) => c.connection_ref)));
    serverNodes(getApiInstance()).then(setNodes);
  }, [open, saved]);

  const openRefs = useMemo(() => new Set(entries.map(connectionRefFor)), [entries]);
  const savedOnly = (saved || []).filter((c) => !openRefs.has(c.connection_ref));

  const toggle = (ref, on) => setChosen((cur) => {
    const next = new Set(cur);
    if (on) next.add(ref); else next.delete(ref);
    return next;
  });

  const submit = () => {
    const rows = [];
    entries.forEach((entry) => {
      const ref = connectionRefFor(entry);
      if (chosen.has(ref)) rows.push(connectionRowFromEntry(entry, nodes[String(entry.serverId)]));
    });
    savedOnly.forEach((c) => { if (chosen.has(c.connection_ref)) rows.push(c); });
    onSave(rows);
  };

  return (
    <Dialog open={open} title={gettext('Connections for this job')} size="large" busy={busy} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} onClick={submit}>{gettext('Use selected')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>
          {gettext('Only connections open in a Data Navigator are listed. Choosing one saves its settings in the configuration store (the account, database and engine); passwords stay in the vault.')}
        </Box>
        {!entries.length && (
          <Banner status="info">
            {gettext('No connection is open. Open one in the Data Navigator (for example, open a SQL Editor on it), then choose it here.')}
          </Banner>
        )}
        <Box component="table" sx={{width: '100%', borderCollapse: 'collapse', fontSize: '0.8125rem'}}>
          <thead>
            <tr>
              <th style={cell} />
              <th style={cell}>{gettext('Connection')}</th>
              <th style={cell}>{gettext('Engine')}</th>
              <th style={cell}>{gettext('State')}</th>
              <th style={cell}>{gettext('Account')}</th>
              <th style={cell}>{gettext('Database')}</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => {
              const ref = connectionRefFor(entry);
              const node = nodes[String(entry.serverId)] || {};
              return (
                <tr key={entry.id}>
                  <td style={cell}>
                    <Checkbox label="" aria-label={entry.label} checked={chosen.has(ref)} onChange={(on) => toggle(ref, on)} />
                  </td>
                  <td style={cell}><b>{entry.label}</b></td>
                  <td style={cell}>{entry.engine}</td>
                  <td style={{...cell, color: 'var(--sr-success)'}}>{gettext('open')}</td>
                  <td style={cell}>{node.username || ''}</td>
                  <td style={cell}>{node.db || ''}</td>
                </tr>
              );
            })}
            {savedOnly.map((c) => (
              <tr key={c.connection_ref}>
                <td style={cell}>
                  <Checkbox label="" aria-label={c.label} checked={chosen.has(c.connection_ref)}
                    onChange={(on) => toggle(c.connection_ref, on)} />
                </td>
                <td style={cell}><b>{c.label}</b></td>
                <td style={cell}>{c.engine}</td>
                <td style={{...cell, color: 'var(--sr-warning)'}}>{gettext('not connected')}</td>
                <td style={cell}>{c.account_name}</td>
                <td style={cell}>{c.database_name}</td>
              </tr>
            ))}
          </tbody>
        </Box>
        <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>
          {gettext('A saved connection that is not open shows as not connected. The job never runs on another connection.')}
        </Box>
      </Stack>
    </Dialog>
  );
}

ConnectionsDialog.propTypes = {
  open: PropTypes.bool,
  saved: PropTypes.arrayOf(PropTypes.object),
  onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool,
};
