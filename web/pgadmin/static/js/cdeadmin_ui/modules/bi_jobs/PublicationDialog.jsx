/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Publish a dashboard to the dashboard server and manage its devices (docs/ANALYTICS_MODULE.md AN-DASH-10, AN-DLV-12, AN-DLV-13; mockup 29). A publication is display-only,
 * runs as the person who publishes it, and is off until a manager switches it on. A device token is shown once; a device can only narrow what the publication shows.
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
import {THEMES, deviceAddress, deviceFilters, emptyPublication, problems, publicationFromState, statePublication, statusText} from './publicationModel';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const row = {display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'};

export function PublicationDialog({open, job, client, onClose}) {
  const [items, setItems] = useState([]);
  const [catalog, setCatalog] = useState(null);
  const [selected, setSelected] = useState('');
  const [detail, setDetail] = useState(null);                 // the selected publication with its fleet
  const [view, setView] = useState('list');                   // list | edit | device | token
  const [form, setForm] = useState(null);
  const [dev, setDev] = useState({label: '', days: 30, filters: ''});
  const [shown, setShown] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const jobId = job?.job_id;
  const canEdit = job?.level !== 'view';
  const canManage = job?.level === undefined || job?.level === 'manage';

  const load = useCallback(async () => { if (jobId) setItems((await client.publications(jobId)).items || []); }, [client, jobId]);
  const loadDetail = useCallback(async (id) => { setDetail(id ? await client.publication(id) : null); }, [client]);
  useEffect(() => {
    if (!open || !jobId) return;
    setError(''); setView('list'); setSelected(''); setDetail(null); setShown(null);
    load().catch((e) => setError(e.message));
    client.publicationCatalog().then(setCatalog).catch(() => setCatalog({available: false}));
  }, [open, jobId, client, load]);

  const act = async (fn) => {
    setBusy(true); setError('');
    try { await fn(); await load(); if (selected) await loadDetail(selected); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const pick = (id) => { setSelected(id); setError(''); loadDetail(id).catch((e) => setError(e.message)); };
  const current = items.find((p) => p.id === selected);
  const problemList = form ? problems(form) : [];
  const setF = (patch) => setForm({...form, ...patch});

  let body;
  let actions = <Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>;
  let title = `${gettext('Dashboard server')}: ${job?.name || ''}`;
  if (view === 'edit' && form) {
    title = form.id ? `${gettext('Edit')}: ${form.name}` : gettext('Publish a dashboard');
    body = (
      <Stack gap="standard">
        <Banner status="info">{gettext('It runs as you, through your open connections, and shows a picture only. Row, column and domain security are not applied here.')}</Banner>
        <TextField label={gettext('Name')} value={form.name} onChange={(e) => setF({name: e.target.value})} />
        <Select label={gettext('Dashboard')} value={form.dashboard} onChange={(v) => setF({dashboard: v})}
          options={[{value: '', label: gettext('(choose)')}, ...(job?.dashboards || []).map((d) => ({value: d.name, label: d.name}))]} />
        <Box sx={row}>
          <TextField label={gettext('Refresh every (seconds)')} value={String(form.refresh)} onChange={(e) => setF({refresh: e.target.value})} />
          <Select label={gettext('Theme')} value={form.theme} options={THEMES} onChange={(v) => setF({theme: v})} />
        </Box>
        <Checkbox label={gettext('Show the title')} checked={form.title} onChange={(on) => setF({title: on})} />
        <Checkbox label={gettext('Draw a border')} checked={form.border} onChange={(on) => setF({border: on})} />
        <TextField label={gettext('Fixed filters (one per line: column = value)')} value={form.filters} multiline onChange={(e) => setF({filters: e.target.value})} />
        <Box sx={hint}>{gettext('Every device sees only rows that match these. A device may add filters on other columns, never change these.')}</Box>
        {problemList.length > 0 && <Box sx={hint}>{problemList.join(' ')}</Box>}
      </Stack>
    );
    actions = (<><Button onClick={() => { setView('list'); setForm(null); }}>{gettext('Cancel')}</Button>
      <Button intent="primary" disabled={busy || problemList.length > 0} onClick={() => act(async () => {
        const def = publicationFromState(form);
        if (form.id) await client.updatePublication(form.id, form.revision, def); else await client.createPublication(jobId, def);
        setView('list'); setForm(null);
      })}>{gettext('Save publication')}</Button></>);
  } else if (view === 'device' && detail) {
    title = `${gettext('New device')}: ${detail.name}`;
    body = (
      <Stack gap="standard">
        <TextField label={gettext('Label (where it hangs)')} value={dev.label} onChange={(e) => setDev({...dev, label: e.target.value})} />
        <TextField label={gettext('Valid for (days)')} value={String(dev.days)} onChange={(e) => setDev({...dev, days: e.target.value})} />
        <TextField label={gettext('Extra filters for this device (one per line: column = value)')} value={dev.filters} multiline onChange={(e) => setDev({...dev, filters: e.target.value})} />
        <Box sx={hint}>{gettext('A device can only narrow: it cannot change a filter the publication fixes.')}</Box>
      </Stack>
    );
    actions = (<><Button onClick={() => setView('list')}>{gettext('Cancel')}</Button>
      <Button intent="primary" disabled={busy || !dev.label.trim() || !(Number(dev.days) >= 1)} onClick={() => act(async () => {
        const made = await client.mintDevice(detail.id, dev.label.trim(), Number(dev.days), deviceFilters(dev.filters));
        setShown({address: deviceAddress(window.location.origin, detail.page, made.token), expires: made.expires_at}); setView('token');
      })}>{gettext('Make the device token')}</Button></>);
  } else if (view === 'token' && shown) {
    title = gettext('Device address');
    body = (
      <Stack gap="standard">
        <Banner status="warning">{gettext('This address contains the device token. It is shown once: copy it now and open it on the device. The part after # is never sent to the server or written to a log.')}</Banner>
        <Box component="pre" sx={{whiteSpace: 'pre-wrap', wordBreak: 'break-all', fontSize: '0.8125rem'}}>{shown.address}</Box>
        <Box sx={hint}>{`${gettext('Expires')} ${shown.expires}`}</Box>
      </Stack>
    );
    actions = <Button intent="primary" onClick={() => { setShown(null); setView('list'); }}>{gettext('Done')}</Button>;
  } else {
    body = (
      <Stack gap="standard">
        <Banner status="info">{gettext('The dashboard server shows a dashboard on remote devices, display only. A publication runs as the person who publishes it and is off until a manager switches it on. A device holds a token that only narrows the view, and can be revoked at once.')}</Banner>
        {catalog && !catalog.available && <Banner status="warning">{catalog.reason || gettext('The dashboard server is not available.')}</Banner>}
        <Box sx={row}>
          <Button intent={items.length === 0 ? 'primary' : 'default'} disabled={busy || !canEdit || !catalog?.available || !(job?.dashboards || []).length} onClick={() => { setForm(emptyPublication(job)); setView('edit'); }}>{gettext('Publish a dashboard')}</Button>
          <Button disabled={busy || !current || !canEdit} onClick={() => { setForm(statePublication(detail || current)); setView('edit'); }}>{gettext('Edit')}</Button>
          <Button disabled={busy || !current || !canManage} intent={current?.status === 'enabled' ? 'default' : 'primary'}
            onClick={() => act(() => (current.status === 'enabled' ? client.publicationAction(current.id, 'disable') : client.publicationAction(current.id, 'enable')))}>
            {current?.status === 'enabled' ? gettext('Switch off') : gettext('Switch on')}
          </Button>
          <Button disabled={busy || !current || !canManage} onClick={() => { setDev({label: '', days: 30, filters: ''}); setView('device'); }}>{gettext('Add a device')}</Button>
          <Button disabled={busy || !current || !canManage} intent="danger" onClick={() => act(async () => { await client.removePublication(current.id); setSelected(''); setDetail(null); })}>{gettext('Remove')}</Button>
        </Box>
        {items.length === 0 && <Box sx={hint}>{gettext('Nothing is published from this job.')}</Box>}
        {items.length > 0 && (
          <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('Publications')}>
            <thead><tr>{[gettext('Name'), gettext('Dashboard'), gettext('State'), gettext('Devices')].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
            <tbody>{items.map((p) => (
              <tr key={p.id} aria-selected={p.id === selected} style={p.id === selected ? {background: 'var(--sr-surface-selected)'} : undefined}>
                <td style={cell}><Button aria-label={`${gettext('Select')} ${p.name}`} onClick={() => pick(p.id)}>{p.name}</Button></td>
                <td style={cell}>{p.dashboard}</td><td style={cell}>{statusText(p)}</td><td style={cell}>{p.devices}</td>
              </tr>))}
            </tbody>
          </Box>
        )}
        {detail && (detail.fleet || []).length > 0 && (
          <>
            <Box sx={{fontWeight: 600}}>{`${gettext('Devices of')} ${detail.name}`}</Box>
            <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('Devices')}>
              <thead><tr>{[gettext('Label'), gettext('Token'), gettext('State'), gettext('Expires'), gettext('Last seen'), ''].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
              <tbody>{detail.fleet.map((d) => (
                <tr key={d.id}>
                  <td style={cell}>{d.label}</td><td style={cell}>{`${d.token_prefix}…`}</td><td style={cell}>{d.state}</td>
                  <td style={cell}>{(d.expires_at || '').slice(0, 10)}</td><td style={cell}>{d.last_seen_at ? d.last_seen_at.slice(0, 16).replace('T', ' ') : gettext('never')}</td>
                  <td style={cell}><Button disabled={busy || !canManage || d.state === 'revoked'} aria-label={`${gettext('Revoke')} ${d.label}`} onClick={() => act(() => client.revokeDevice(detail.id, d.id))}>{gettext('Revoke')}</Button></td>
                </tr>))}
              </tbody>
            </Box>
          </>
        )}
      </Stack>
    );
  }
  return <Dialog open={open} title={title} size="large" busy={busy} validationError={error} onClose={onClose} actions={actions}>{body}</Dialog>;
}

PublicationDialog.propTypes = {open: PropTypes.bool, job: PropTypes.object, client: PropTypes.object.isRequired, onClose: PropTypes.func.isRequired};
