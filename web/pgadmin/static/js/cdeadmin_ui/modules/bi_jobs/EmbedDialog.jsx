/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Embeds of a job (docs/ANALYTICS_MODULE.md AN-DLV-08 to AN-DLV-10; mockup 29). No public links: an embed is a signed, short-lived token shown only where its allowed origins
 * say. It is created off; only a person with manage access turns it on. A signing secret is shown once, when it is made, and never again.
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
import {PARAMETER_MODES, THEMES, embedFromState, emptyEmbed, problems, stateFromEmbed, statusText} from './embedModel';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const row = {display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'};

export function EmbedDialog({open, job, client, onClose}) {
  const [items, setItems] = useState([]);
  const [catalog, setCatalog] = useState(null);
  const [selected, setSelected] = useState('');
  const [view, setView] = useState('list');                 // list | edit | secret | token
  const [form, setForm] = useState(null);
  const [shown, setShown] = useState(null);                 // a secret or a token, shown once
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const jobId = job?.job_id;
  const level = job?.level;
  const canEdit = level !== 'view';
  const canManage = level === undefined || level === 'manage';

  const load = useCallback(async () => { if (jobId) setItems((await client.embeds(jobId)).items || []); }, [client, jobId]);
  useEffect(() => {
    if (!open || !jobId) return;
    setError(''); setView('list'); setSelected(''); setShown(null);
    load().catch((e) => setError(e.message));
    client.embedCatalog().then(setCatalog).catch(() => setCatalog({available: false}));
  }, [open, jobId, client, load]);

  const act = async (fn) => {
    setBusy(true); setError('');
    try { await fn(); await load(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const current = items.find((e) => e.id === selected);
  const targets = [...(job?.displays || []).map((d) => ({kind: 'display', name: d.name})), ...(job?.dashboards || []).map((d) => ({kind: 'dashboard', name: d.name}))];
  const problemList = form ? problems(form) : [];
  const setF = (patch) => setForm({...form, ...patch});

  const save = () => act(async () => {
    const definition = embedFromState(form);
    const made = form.id ? await client.updateEmbed(form.id, form.revision, definition) : await client.createEmbed(jobId, definition);
    if (made.new_key) { setShown({title: gettext('Signing secret'), text: made.new_key.secret, note: `${gettext('Key')} ${made.new_key.kid}`}); setView('secret'); } else setView('list');
    setForm(null);
  });

  let body;
  let actions = <Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>;
  let title = `${gettext('Embeds')}: ${job?.name || ''}`;
  if (view === 'edit' && form) {
    title = form.id ? `${gettext('Edit')}: ${form.name}` : gettext('New embed');
    body = (
      <Stack gap="standard">
        <TextField label={gettext('Name')} value={form.name} onChange={(e) => setF({name: e.target.value})} />
        <Select label={gettext('Shows')} value={`${form.targetKind}:${form.targetName}`} onChange={(v) => { const [kind, ...n] = v.split(':'); setF({targetKind: kind, targetName: n.join(':')}); }}
          options={[{value: ':', label: gettext('(choose)')}, ...targets.map((t) => ({value: `${t.kind}:${t.name}`, label: `${t.kind === 'display' ? gettext('display') : gettext('dashboard')} ${t.name}`}))]} />
        <TextField label={gettext('Allowed origins (exact, one per line)')} value={form.origins} multiline onChange={(e) => setF({origins: e.target.value})} />
        <Box sx={hint}>{gettext('The page that frames the embed must be one of these. With none, the embed cannot be switched on.')}</Box>
        <Box sx={{fontWeight: 600}}>{gettext('Parameters')}</Box>
        {form.parameters.map((p, i) => (
          <Box key={i} sx={row}>
            <TextField label={gettext('Column')} value={p.id} onChange={(e) => setF({parameters: form.parameters.map((x, j) => (j === i ? {...x, id: e.target.value} : x))})} />
            <Select label={gettext('Mode')} value={p.mode} options={PARAMETER_MODES} onChange={(v) => setF({parameters: form.parameters.map((x, j) => (j === i ? {...x, mode: v} : x))})} />
            <Button onClick={() => setF({parameters: form.parameters.filter((_, j) => j !== i)})}>{gettext('Remove')}</Button>
          </Box>
        ))}
        <Box><Button onClick={() => setF({parameters: [...form.parameters, {id: '', mode: 'locked'}]})}>{gettext('Add a parameter')}</Button></Box>
        <Box sx={hint}>{gettext('A column that is not listed is not exposed. The token carries the values of locked and hidden parameters.')}</Box>
        <Box sx={row}>
          <TextField label={gettext('Token lifetime (seconds, at least 30)')} value={String(form.lifetime)} onChange={(e) => setF({lifetime: e.target.value})} />
          <Select label={gettext('Theme')} value={form.theme} options={THEMES} onChange={(v) => setF({theme: v})} />
        </Box>
        <Checkbox label={gettext('Show the title')} checked={form.title} onChange={(on) => setF({title: on})} />
        <Checkbox label={gettext('Draw a border')} checked={form.border} onChange={(on) => setF({border: on})} />
        <Checkbox label={gettext('Each token opens once (replays are refused)')} checked={form.requireJti} onChange={(on) => setF({requireJti: on})} />
        <Checkbox label={gettext('Allow downloads')} checked={form.download} disabled={!catalog?.downloads} onChange={(on) => setF({download: on})} />
        <Box sx={hint}>{catalog?.downloads ? gettext('A download also needs the display to allow that format in its result policy.') : gettext('Downloads are switched off on this server.')}</Box>
        {problemList.length > 0 && <Box sx={hint}>{problemList.join(' ')}</Box>}
      </Stack>
    );
    actions = (<><Button onClick={() => { setView('list'); setForm(null); }}>{gettext('Cancel')}</Button>
      <Button intent="primary" disabled={busy || problemList.length > 0} onClick={save}>{gettext('Save embed')}</Button></>);
  } else if ((view === 'secret' || view === 'token') && shown) {
    title = shown.title;
    body = (
      <Stack gap="standard">
        <Banner status="warning">{view === 'secret' ? gettext('This secret is shown once. Copy it now: it cannot be shown again, only replaced by rotating the key.') : gettext('Use this token as the token parameter of the frame address, or as a Bearer token. It expires.')}</Banner>
        <Box component="pre" sx={{whiteSpace: 'pre-wrap', wordBreak: 'break-all', fontSize: '0.8125rem'}}>{shown.text}</Box>
        {shown.note && <Box sx={hint}>{shown.note}</Box>}
      </Stack>
    );
    actions = <Button intent="primary" onClick={() => { setShown(null); setView('list'); }}>{gettext('Done')}</Button>;
  } else {
    body = (
      <Stack gap="standard">
        <Banner status="info">{gettext('No public links: an embed is a signed, short-lived token, shown only where its allowed origins say, on a server where the administrator has switched embeds on. Each embed is off until a manager switches it on.')}</Banner>
        {catalog && !catalog.available && <Banner status="warning">{catalog.reason || gettext('Embeds are not available on this server.')}</Banner>}
        <Box sx={row}>
          <Button intent={items.length === 0 ? 'primary' : 'default'} disabled={busy || !canEdit || !catalog?.available} onClick={() => { setForm(emptyEmbed(job)); setView('edit'); }}>{gettext('New embed')}</Button>
          <Button disabled={busy || !current || !canEdit} onClick={() => act(async () => { setForm(stateFromEmbed(await client.embed(current.id))); setView('edit'); })}>{gettext('Edit')}</Button>
          <Button disabled={busy || !current || !canManage || current.status === 'revoked'} intent={current?.status === 'enabled' ? 'default' : 'primary'}
            onClick={() => act(() => (current.status === 'enabled' ? client.embedAction(current.id, 'disable') : client.embedAction(current.id, 'enable')))}>
            {current?.status === 'enabled' ? gettext('Switch off') : gettext('Switch on')}
          </Button>
          <Button disabled={busy || !current || !canEdit || current.status === 'revoked'} onClick={() => act(async () => {
            const r = await client.embedAction(current.id, 'rotate');
            setShown({title: gettext('New signing secret'), text: r.new_key.secret, note: `${gettext('Key')} ${r.new_key.kid}. ${gettext('The previous key still verifies until you retire it.')}`}); setView('secret');
          })}>{gettext('Rotate key')}</Button>
          <Button disabled={busy || !current || !canEdit} onClick={() => act(() => client.embedAction(current.id, 'retire-key'))}>{gettext('Retire previous key')}</Button>
          <Button disabled={busy || !current || !canEdit || current.status !== 'enabled'} onClick={() => act(async () => {
            const r = await client.embedAction(current.id, 'mint', {ttl_seconds: 300});
            setShown({title: gettext('Test token'), text: `${r.frame_path}?token=${r.token}`, note: `${gettext('Expires')} ${r.expires_at}`}); setView('token');
          })}>{gettext('Test token')}</Button>
          <Button disabled={busy || !current || !canManage || current.status === 'revoked'} intent="danger" onClick={() => act(() => client.embedAction(current.id, 'revoke'))}>{gettext('Revoke')}</Button>
          <Button disabled={busy || !current || !canEdit} intent="danger" onClick={() => act(async () => { await client.removeEmbed(current.id); setSelected(''); })}>{gettext('Remove')}</Button>
        </Box>
        {items.length === 0 && <Box sx={hint}>{gettext('This job has no embeds yet.')}</Box>}
        {items.length > 0 && (
          <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('Embeds')}>
            <thead><tr>{[gettext('Name'), gettext('Shows'), gettext('State'), gettext('Keys')].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
            <tbody>{items.map((e) => (
              <tr key={e.id} aria-selected={e.id === selected} style={e.id === selected ? {background: 'var(--sr-surface-selected)'} : undefined}>
                <td style={cell}><Button aria-label={`${gettext('Select')} ${e.name}`} onClick={() => setSelected(e.id)}>{e.name}</Button></td>
                <td style={cell}>{`${e.target.kind === 'display' ? gettext('display') : gettext('dashboard')} ${e.target.name}`}</td>
                <td style={cell}>{statusText(e)}</td>
                <td style={cell}>{e.status === 'revoked' ? gettext('destroyed') : gettext('active')}</td>
              </tr>))}
            </tbody>
          </Box>
        )}
      </Stack>
    );
  }
  return <Dialog open={open} title={title} size="large" busy={busy} validationError={error} onClose={onClose} actions={actions}>{body}</Dialog>;
}

EmbedDialog.propTypes = {open: PropTypes.bool, job: PropTypes.object, client: PropTypes.object.isRequired, onClose: PropTypes.func.isRequired};
