/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Who should be told about an incident by now, by the default escalation policy, and a button that records each tier on the incident's timeline. Nothing is sent: Studio has
// no pager (PM-SCH-02), so this says who to tell. The host decides (work_store/rotations.py).

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {workErrorMessage} from './workClient';

export default function EscalationPanel({client, incidentId, onChanged}) {
  const [state, setState] = useState({due: [], history: []});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    setProblem('');
    try { setState(await client.incidentEscalation(incidentId)); } catch (e) { setState({due: [], history: []}); setProblem(workErrorMessage(e)); }
  }, [client, incidentId]);
  useEffect(() => { load(); }, [load]);
  const escalate = async () => {
    setBusy(true); setProblem('');
    try { await client.escalateIncident(incidentId); onChanged?.(); await load(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const told = new Set(state.history.map((h) => h.tier));
  const pending = state.due.filter((d) => !told.has(d.tier));
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 0.5}} data-testid="escalation-panel" role="group" aria-label={gettext('Escalation')}>
      <h4 style={{margin: 0}}>{gettext('Escalation')}</h4>
      {problem ? <div role="alert">{problem}</div> : null}
      <ul aria-label={gettext('Tiers reached')} style={{margin: 0}}>
        {state.due.map((d) => <li key={d.tier}>{gettext('Tier')} {d.tier}: {d.person || gettext('nobody is on at this tier')} · {gettext('reached')} {d.reached_at}{told.has(d.tier) ? ` · ${gettext('recorded')}` : ''}</li>)}
        {state.due.length ? null : <li>{gettext('No tier is due yet, or there is no escalation policy.')}</li>}
      </ul>
      <Button disabled={busy || !pending.length} onClick={escalate}>{gettext('Record escalation')}</Button>
    </Box>
  );
}
EscalationPanel.propTypes = {client: PropTypes.object.isRequired, incidentId: PropTypes.string.isRequired, onChanged: PropTypes.func};
