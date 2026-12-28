/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The selected asset's history and relationships (docs/PROJECT_MANAGER.md PM-AST-09, PM-AST-06; docs/UI_PROJECT_MANAGER_SCREENS.md, Assets).
// History is every change with who, when and what; an earlier version can be brought back, which is a new version. Relationships are the
// assets this one points to and the assets that point to it. The host decides both; this shows them.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {workErrorMessage} from './workClient';
import AttachmentsPanel from '../../attachments/AttachmentsPanel';
import AssetStatePanel from './AssetStatePanel';

const cell = (value) => (value === null || value === undefined || value === '' ? 'unknown' : String(value));

function describe(changes) {
  const entries = Object.entries(changes || {});
  if (!entries.length) return 'no field changed';
  return entries.map(([key, [from, to]]) => `${key}: ${cell(from)} → ${cell(to)}`).join('; ');
}

export default function AssetDetails({client, asset, onClose, onChanged}) {
  const [current, setCurrent] = useState(asset);
  const [history, setHistory] = useState([]);
  const [relations, setRelations] = useState({links: [], linked_from: []});
  const [message, setMessage] = useState(null);

  const load = useCallback(async () => {
    try {
      const [fresh, rows, links] = await Promise.all([client.asset(asset.id), client.history(asset.id), client.relationships(asset.id)]);
      setCurrent(fresh || asset); setHistory(rows); setRelations(links);
    } catch (error) { setMessage({kind: 'error', text: workErrorMessage(error)}); }
  }, [client, asset]);
  useEffect(() => { load(); }, [load]);

  const restore = async (entry) => {
    setMessage(null);
    try {
      await client.restoreVersion(asset.id, entry.version, current.version);
      setMessage({kind: 'info', text: `Version ${entry.version} was brought back as a new version.`});
      onChanged?.();
    } catch (error) { setMessage({kind: 'error', text: workErrorMessage(error)}); }
    load();
  };

  return (
    <Box role="region" aria-label={`Details of ${current.name}`} sx={{border: '1px solid currentColor', padding: 1.5}} data-testid="asset-details">
      <Stack sx={{gap: 1}}>
        <Box sx={{display: 'flex', gap: 2, alignItems: 'center'}}>
          <strong>{current.name}</strong>
          <span>{`version ${current.version}`}</span>
          <Button onClick={onClose}>Close</Button>
        </Box>
        {message ? <div role={message.kind === 'error' ? 'alert' : 'status'}>{message.text}</div> : null}

        <section aria-label="Relationships">
          <strong>Relationships</strong>
          {relations.links.length === 0 && relations.linked_from.length === 0 ? <div>Nothing is linked to or from this asset.</div> : null}
          {relations.links.length ? (
            <div>
              <div>Points to</div>
              <ul style={{margin: '2px 0'}}>
                {relations.links.map((item) => <li key={`${item.field}:${item.asset.id}`}>{`${item.label}: ${item.asset.name} (${item.asset.type})`}</li>)}
              </ul>
            </div>
          ) : null}
          {relations.linked_from.length ? (
            <div>
              <div>Pointed to by</div>
              <ul style={{margin: '2px 0'}}>
                {relations.linked_from.map((item) => <li key={`${item.field}:${item.asset.id}`}>{`${item.asset.name} (${item.asset.type}) through ${item.label}`}</li>)}
              </ul>
            </div>
          ) : null}
        </section>

        <section aria-label="History">
          <strong>History</strong>
          <table aria-label="Asset history" style={{borderCollapse: 'collapse', width: '100%'}}>
            <thead><tr><th scope="col">Version</th><th scope="col">When</th><th scope="col">By</th><th scope="col">What</th><th scope="col"><span style={{position: 'absolute', clip: 'rect(0 0 0 0)'}}>Restore</span></th></tr></thead>
            <tbody>
              {history.map((entry) => (
                <tr key={entry.version}>
                  <td>{entry.version}</td><td>{entry.changed_at}</td><td>{cell(entry.changed_by)}</td>
                  <td>{`${entry.action}: ${describe(entry.changes)}`}</td>
                  <td>
                    {entry.version !== current.version && !entry.snapshot?.deleted ? (
                      <Button aria-label={`Bring back version ${entry.version}`} onClick={() => restore(entry)}>Bring back</Button>) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <AssetStatePanel key={`state-${current.id}`} client={client} assetId={String(current.id)} />
        <AttachmentsPanel key={current.id} ownerKind="pm.asset" ownerId={String(current.id)} />
      </Stack>
    </Box>
  );
}

AssetDetails.propTypes = {client: PropTypes.object.isRequired, asset: PropTypes.object.isRequired, onClose: PropTypes.func.isRequired,
  onChanged: PropTypes.func};
