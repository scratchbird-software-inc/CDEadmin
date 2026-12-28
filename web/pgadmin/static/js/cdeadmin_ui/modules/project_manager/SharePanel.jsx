/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Who a record is shared with, and a form to share it with a person, a team or everyone at a level (view, edit, manage). The host decides who may share and says why when
// someone may not (work_store/access.py); this only asks and shows. Used under an incident, and wherever a record of the Project Manager can be shared.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {workErrorMessage} from './workClient';

const LEVELS = ['view', 'edit', 'manage'];

export default function SharePanel({client, kind, id = '*', label}) {
  const [grants, setGrants] = useState(null);
  const [teams, setTeams] = useState([]);
  const [who, setWho] = useState({principal_kind: 'team', principal_id: '', level: 'view'});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setProblem('');
    try {
      const [items, all] = await Promise.all([client.grants(kind, id), client.teams()]);
      setGrants(items); setTeams(all.items || []);
    } catch (e) { setGrants([]); setProblem(workErrorMessage(e)); }
  }, [client, kind, id]);
  useEffect(() => { load(); }, [load]);

  const act = async (work) => {
    setBusy(true); setProblem('');
    try { await work(); await load(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const add = () => act(async () => { await client.share({kind, id, ...who}); setWho({...who, principal_id: ''}); });
  const needsId = who.principal_kind !== 'everyone';

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 0.5}} data-testid="share-panel" role="group" aria-label={label || gettext('Sharing')}>
      <h4 style={{margin: 0}}>{label || gettext('Shared with')}</h4>
      {problem ? <div role="alert">{problem}</div> : null}
      <ul aria-label={gettext('Shares')} style={{margin: 0}}>
        {(grants || []).map((g) => (
          <li key={g.id}>{g.principal_kind === 'everyone' ? gettext('Everyone') : `${g.principal_kind === 'team' ? gettext('Team') : gettext('User')} ${g.principal_name}`} · {g.level}
            {g.whole_kind ? ` · ${gettext('all of the owner\'s')}` : ''}{' '}
            <button type="button" disabled={busy} onClick={() => act(() => client.revokeShare(g.id))} aria-label={`${gettext('Stop sharing with')} ${g.principal_name}`}>{gettext('Stop')}</button></li>))}
        {grants && !grants.length ? <li>{gettext('Not shared. Only its owner sees it.')}</li> : null}
      </ul>
      <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Share with')} value={who.principal_kind} onChange={(v) => setWho({...who, principal_kind: v, principal_id: ''})}
          options={[{value: 'team', label: gettext('a team')}, {value: 'user', label: gettext('a user')}, {value: 'everyone', label: gettext('everyone')}]} />
        {who.principal_kind === 'team'
          ? <Select label={gettext('Team')} value={who.principal_id} onChange={(v) => setWho({...who, principal_id: v})} options={[{value: '', label: ''}, ...teams.map((t) => ({value: t.id, label: t.name}))]} />
          : null}
        {who.principal_kind === 'user' ? <TextField label={gettext('User number')} value={who.principal_id} onChange={(e) => setWho({...who, principal_id: e.target.value})} /> : null}
        <Select label={gettext('Level')} value={who.level} onChange={(v) => setWho({...who, level: v})} options={LEVELS.map((v) => ({value: v, label: v}))} />
        <Button disabled={busy || (needsId && !who.principal_id)} onClick={add}>{gettext('Share')}</Button>
      </Box>
    </Box>
  );
}
SharePanel.propTypes = {client: PropTypes.object.isRequired, kind: PropTypes.string.isRequired, id: PropTypes.string, label: PropTypes.string};
