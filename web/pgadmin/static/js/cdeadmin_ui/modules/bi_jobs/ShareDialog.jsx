/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Share a job or a collection (docs/ANALYTICS_MODULE.md section 10, AD-3; AN-SHR-01 to AN-SHR-06). The levels are view, edit and manage; the owner
 * and a project role count too, and the highest applies. Only a person with manage access sees the grants, the inheritance switch, the
 * owner transfer and the audit trail. Principals are users and roles the person can see; the server never returns an email address.
 */

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';

export const LEVELS = [
  {value: 'view', label: gettext('View: open and run; SQL stays hidden')},
  {value: 'edit', label: gettext('Edit: change, move, duplicate; request approval')},
  {value: 'manage', label: gettext('Manage: delete, share, approve, transfer')},
];
const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const levelText = (level) => (LEVELS.find((l) => l.value === level)?.label || level || '').split(':')[0];

export function ShareDialog({open, kind, resource, client, onClose, onChanged}) {
  const [access, setAccess] = useState(null);
  const [grants, setGrants] = useState(null);
  const [audit, setAudit] = useState([]);
  const [text, setText] = useState('');
  const [found, setFound] = useState([]);
  const [picked, setPicked] = useState('');
  const [level, setLevel] = useState('view');
  const [ownerPick, setOwnerPick] = useState('');
  const [ownerConfirm, setOwnerConfirm] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const id = resource?.job_id || resource?.collection_id;

  const load = useCallback(async () => {
    if (!id) return;
    setError('');
    try {
      const mine = await client.access(kind, id);
      setAccess(mine);
      if (mine.level === 'manage') {
        setGrants(await client.grants(kind, id));
        setAudit((await client.audit(kind, id)).items || []);
      } else {
        setGrants(null);
        setAudit([]);
      }
    } catch (e) {
      setError(e.message);
    }
  }, [client, kind, id]);

  useEffect(() => {
    if (!open) return;
    setText(''); setFound([]); setPicked(''); setLevel('view'); setOwnerPick(''); setOwnerConfirm(''); setAccess(null); setGrants(null);
    load();
  }, [open, load]);

  useEffect(() => {
    if (!open || grants === null) return undefined;
    let live = true;
    const timer = setTimeout(() => {
      client.principals(text).then((r) => { if (live) setFound(r.items || []); }).catch(() => { if (live) setFound([]); });
    }, 200);
    return () => { live = false; clearTimeout(timer); };
  }, [client, open, text, grants]);

  const act = async (fn) => {
    setBusy(true);
    setError('');
    try {
      await fn();
      await load();
      if (onChanged) onChanged();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const principal = found.find((p) => `${p.type}:${p.id}` === picked);
  const owners = found.filter((p) => p.type === 'user');
  const options = found.map((p) => ({value: `${p.type}:${p.id}`, label: `${p.name} (${p.type === 'role' ? gettext('role') : gettext('user')})`}));

  return (
    <Dialog open={open} title={`${gettext('Share')}: ${resource?.name || ''}`} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={<Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>}>
      <Stack gap="standard">
        {access && (
          <Banner status="info">
            {`${gettext('Your access')}: ${levelText(access.level)}${access.is_owner ? ` (${gettext('you own it')})` : ''}. `}
            {access.sources?.inherited ? `${gettext('Inherited')}: ${levelText(access.sources.inherited)}. ` : ''}
            {access.sources?.direct ? `${gettext('Granted to you')}: ${levelText(access.sources.direct)}.` : ''}
          </Banner>
        )}
        {access && access.level !== 'manage' && <Box sx={hint}>{gettext('Only a person with manage access can see who else has access and change it.')}</Box>}
        {grants && (
          <>
            <Box sx={{fontWeight: 600}}>{gettext('Who has access')}</Box>
            <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('Grants')}>
              <thead><tr>{[gettext('Name'), gettext('Kind'), gettext('Level'), ''].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
              <tbody>
                <tr><td style={cell}>{grants.owner.name}{grants.owner.is_you ? ` (${gettext('you')})` : ''}</td><td style={cell}>{gettext('Owner')}</td>
                  <td style={cell}>{gettext('Manage')}</td><td style={cell} /></tr>
                {grants.direct.map((g) => (
                  <tr key={g.grant_id}>
                    <td style={cell}>{g.principal_name || `#${g.principal_id}`}</td>
                    <td style={cell}>{g.principal_type === 'role' ? gettext('Role') : gettext('User')}</td>
                    <td style={cell}>
                      <Select label="" aria-label={`${gettext('Level of')} ${g.principal_name}`} value={g.level} options={LEVELS} disabled={busy}
                        onChange={(v) => act(() => client.updateGrant(kind, id, g.grant_id, v))} />
                    </td>
                    <td style={cell}><Button disabled={busy} onClick={() => act(() => client.removeGrant(kind, id, g.grant_id))}>{gettext('Remove')}</Button></td>
                  </tr>
                ))}
                {grants.inherited.map((g) => (
                  <tr key={`i${g.grant_id}`}>
                    <td style={cell}>{g.principal_name || `#${g.principal_id}`}</td>
                    <td style={cell}>{g.principal_type === 'role' ? gettext('Role') : gettext('User')}</td>
                    <td style={cell}>{levelText(g.level)}</td>
                    <td style={cell}>{`${gettext('from collection')} ${g.collection_name || gettext('(hidden)')}`}</td>
                  </tr>
                ))}
              </tbody>
            </Box>
            <Checkbox label={gettext('Inherit access from the collection it is in')} checked={grants.inherit} disabled={busy}
              onChange={(on) => act(() => client.setInherit(kind, id, on))} />

            <Box sx={{fontWeight: 600, mt: 1}}>{gettext('Add a person or a role')}</Box>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <TextField label={gettext('Search')} value={text} onChange={(e) => setText(e.target.value)} />
              <Select label={gettext('Choose')} value={picked} onChange={setPicked} options={[{value: '', label: gettext('(choose)')}, ...options]} />
              <Select label={gettext('Level')} value={level} onChange={setLevel} options={LEVELS} />
              <Button intent="primary" disabled={busy || !principal} onClick={() => act(async () => {
                await client.addGrant(kind, id, principal.type, principal.id, level);
                setPicked('');
              })}>{gettext('Add')}</Button>
            </Box>
            <Box sx={hint}>{gettext('You see the roles you belong to and the people who share one of them; an administrator sees everyone.')}</Box>

            <Box sx={{fontWeight: 600, mt: 1}}>{gettext('Transfer ownership')}</Box>
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
              <Select label={gettext('New owner')} value={ownerPick} onChange={setOwnerPick}
                options={[{value: '', label: gettext('(choose)')}, ...owners.map((p) => ({value: String(p.id), label: p.name}))]} />
              <TextField label={`${gettext('Type the name')}: ${resource?.name || ''}`} value={ownerConfirm} onChange={(e) => setOwnerConfirm(e.target.value)} />
              <Button intent="danger" disabled={busy || !ownerPick || ownerConfirm !== resource?.name}
                onClick={() => act(async () => { await client.transferOwner(kind, id, Number(ownerPick), ownerConfirm); setOwnerPick(''); setOwnerConfirm(''); })}>
                {gettext('Transfer')}
              </Button>
            </Box>
            <Box sx={hint}>{gettext('The previous owner keeps edit access.')}</Box>

            <Box sx={{fontWeight: 600, mt: 1}}>{gettext('History of changes')}</Box>
            {audit.length === 0 && <Box sx={hint}>{gettext('Nothing has been changed yet.')}</Box>}
            {audit.length > 0 && (
              <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('Audit')}>
                <tbody>{audit.map((e, i) => (
                  <tr key={i}><td style={cell}>{e.created_at.slice(0, 19).replace('T', ' ')}</td><td style={cell}>{e.action}</td>
                    <td style={cell}>{e.detail && Object.keys(e.detail).length ? JSON.stringify(e.detail) : ''}</td></tr>
                ))}</tbody>
              </Box>
            )}
          </>
        )}
      </Stack>
    </Dialog>
  );
}

ShareDialog.propTypes = {
  open: PropTypes.bool, kind: PropTypes.oneOf(['job', 'collection']).isRequired, resource: PropTypes.object, client: PropTypes.object.isRequired,
  onClose: PropTypes.func.isRequired, onChanged: PropTypes.func,
};
