/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The connection an asset is tied to and where it stands (docs/PROJECT_MANAGER.md PM-AST-13): the state is the Data Manager's live state of that connection, Check is a real
// attempt to bring it up with the answer kept, and the connection can be changed or removed. Server processes are not started or stopped here.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {Select} from '../../primitives/Choice';
import {workErrorMessage} from './workClient';

const WORDS = {
  connected: gettext('Connected'), not_connected: gettext('Not connected'), dropped: gettext('Dropped'), failed: gettext('Failed'),
  needs_verification: gettext('Needs verification'), unknown: gettext('Unknown'), unlinked: gettext('Not linked'),
};

export default function AssetStatePanel({client, assetId, onChanged}) {
  const [state, setState] = useState(null);
  const [choices, setChoices] = useState([]);
  const [chosen, setChosen] = useState('');
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setProblem('');
    try {
      const [shown, all] = await Promise.all([client.assetState(assetId), client.assetConnections().catch(() => [])]);
      setState(shown); setChoices(all);
    } catch (e) { setProblem(workErrorMessage(e)); }
  }, [client, assetId]);
  useEffect(() => { load(); }, [load]);

  const act = async (work) => {
    setBusy(true); setProblem('');
    try { setState(await work()); onChanged?.(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const linked = state?.linked;
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 0.5}} data-testid="asset-state" role="group" aria-label={gettext('Connection')}>
      <h4 style={{margin: 0}}>{gettext('Connection')}</h4>
      {problem ? <div role="alert">{problem}</div> : null}
      {state ? (
        <p style={{margin: 0}} role="status">
          {linked ? `${state.connection_name || state.connection_id} · ${state.engine || ''}${state.environment ? ` · ${state.environment}` : ''} · ` : ''}
          <strong>{WORDS[state.state] || state.state}</strong>
          {state.last_check ? ` · ${gettext('checked')} ${state.last_check.at}: ${state.last_check.up ? gettext('up') : `${gettext('not up')}${state.last_check.message ? ` (${state.last_check.message})` : ''}`}` : ''}
        </p>) : null}
      {linked ? (
        <Box sx={{display: 'flex', gap: 0.5}}>
          <Button disabled={busy} onClick={() => act(() => client.checkAsset(assetId))}>{gettext('Check now')}</Button>
          <Button disabled={busy} onClick={() => act(async () => { await client.unlinkConnection(assetId); return client.assetState(assetId); })}>{gettext('Unlink')}</Button>
        </Box>) : null}
      <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end'}}>
        <Select label={linked ? gettext('Use another connection') : gettext('Link to a connection')} value={chosen} onChange={setChosen}
          options={[{value: '', label: ''}, ...choices.map((c) => ({value: c.connectionId, label: `${c.name} (${c.engine})`}))]} />
        <Button disabled={busy || !chosen} onClick={() => act(async () => { const made = await client.linkConnection(assetId, chosen); setChosen(''); return made; })}>{gettext('Link')}</Button>
      </Box>
    </Box>
  );
}
AssetStatePanel.propTypes = {client: PropTypes.object.isRequired, assetId: PropTypes.string.isRequired, onChanged: PropTypes.func};
