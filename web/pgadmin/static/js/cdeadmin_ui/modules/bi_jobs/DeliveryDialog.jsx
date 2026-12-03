/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The Deliver tab's alerts and subscriptions (docs/ANALYTICS_MODULE.md AN-DLV-01 to AN-DLV-07, AN-DLV-13; mockup 28). Every delivery is created off; only a
 * person with manage access turns it on, and only after seeing where it sends. A test evaluates and shows what would be sent; nothing is sent.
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
import {
  AGAINST, AGGREGATES, FORMATS, MUTES, OPERATORS, OUTCOME_TEXT, PRESETS, channelSummary, deliveryFromState, emptyDelivery, problems, stateFromDelivery, stateText,
} from './deliveryModel';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};
const row = {display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'};
const withBlank = (items) => [{value: '', label: gettext('(choose)')}, ...items];

function Editor({state, set, job, catalog}) {
  const s = state;
  const columns = (() => {
    const display = (job?.displays || []).find((d) => d.name === s.targetName);
    const ds = (job?.datasources || []).find((d) => d.name === display?.datasources?.[0]);
    return (ds?.columns || []).map((c) => c.name);
  })();
  const setChannel = (key, patch) => set({channels: {...s.channels, [key]: {...s.channels[key], ...patch}}});
  const targets = s.kind === 'alert' ? (job?.displays || []) : [...(job?.displays || []), ...(job?.dashboards || [])];
  const mail = (catalog?.profiles || []).filter((p) => p.kind === 'smtp').map((p) => ({value: p.profile_id, label: p.label || p.profile_id}));
  const store = (catalog?.profiles || []).filter((p) => p.kind === 's3').map((p) => ({value: p.profile_id, label: p.label || p.profile_id}));
  const preset = PRESETS.find((p) => p.value === s.cron)?.value || '';
  return (
    <Stack gap="standard">
      <TextField label={gettext('Name')} value={s.name} onChange={(e) => set({name: e.target.value})} />
      <Box sx={row}>
        <Select label={s.kind === 'alert' ? gettext('Watches the display') : gettext('Sends')}
          value={`${s.targetKind}:${s.targetName}`} options={withBlank(targets.map((t) => ({value: `${job.displays.includes(t) ? 'display' : 'dashboard'}:${t.name}`,
            label: `${job.displays.includes(t) ? gettext('display') : gettext('dashboard')} ${t.name}`})))}
          onChange={(v) => { const [kind, ...name] = v.split(':'); set({targetKind: kind || 'display', targetName: name.join(':')}); }} />
      </Box>
      {s.kind === 'alert' && (
        <>
          <Box sx={{fontWeight: 600}}>{gettext('Condition')}</Box>
          <Box sx={row}>
            <Select label={gettext('Looks at')} value={s.metric} onChange={(v) => set({metric: v})}
              options={[{value: 'column', label: gettext('a column')}, {value: 'row_count', label: gettext('the number of rows')}, {value: 'results', label: gettext('whether there are rows')}]} />
            {s.metric === 'column' && <Select label={gettext('Value')} value={s.aggregate} onChange={(v) => set({aggregate: v})} options={AGGREGATES} />}
            {s.metric === 'column' && (columns.length
              ? <Select label={gettext('of the column')} value={s.column} onChange={(v) => set({column: v})} options={withBlank(columns.map((c) => ({value: c, label: c})))} />
              : <TextField label={gettext('of the column')} value={s.column} onChange={(e) => set({column: e.target.value})} />)}
          </Box>
          {s.metric === 'results' ? (
            <Select label={gettext('Fires when the display has')} value={s.resultsState} onChange={(v) => set({resultsState: v})}
              options={[{value: 'exist', label: gettext('rows')}, {value: 'empty', label: gettext('no rows')}]} />
          ) : (
            <Box sx={row}>
              <Select label={gettext('Is')} value={s.operator} onChange={(v) => set({operator: v})} options={OPERATORS.map((o) => ({value: o, label: o}))} />
              <Select label={gettext('Compared with')} value={s.against} onChange={(v) => set({against: v})} options={AGAINST} />
              <TextField label={s.operator === 'between' ? gettext('From') : gettext('Number')} value={s.value} onChange={(e) => set({value: e.target.value})} />
              {s.operator === 'between' && <TextField label={gettext('To')} value={s.value2} onChange={(e) => set({value2: e.target.value})} />}
            </Box>
          )}
          <Select label={gettext('Fire')} value={s.fireOn} onChange={(v) => set({fireOn: v})}
            options={[{value: 'transition', label: gettext('on transition (when it starts to breach)')}, {value: 'every_evaluation', label: gettext('on every check that breaches')}]} />
        </>
      )}
      <Box sx={{fontWeight: 600}}>{gettext('Schedule')}</Box>
      <Box sx={row}>
        <Select label={gettext('Repeat')} value={preset} onChange={(v) => v && set({cron: v})} options={withBlank(PRESETS)} />
        <TextField label={gettext('Cron expression')} value={s.cron} onChange={(e) => set({cron: e.target.value})} />
        <TextField label={gettext('Time zone')} value={s.timezone} onChange={(e) => set({timezone: e.target.value})} />
      </Box>
      <Box sx={hint}>{gettext('No schedule runs more often than every 5 minutes. It runs while the application and your connection are open; a time missed while it was closed is recorded, not run late.')}</Box>
      <TextField label={gettext('Filters (one per line: column = value)')} value={s.filters} multiline onChange={(e) => set({filters: e.target.value})} />
      <Box sx={{fontWeight: 600}}>{gettext('Channels')}</Box>
      <Checkbox label={gettext('In-app notification to me')} checked={s.channels.inApp.on} onChange={(on) => setChannel('inApp', {on})} />
      <Checkbox label={gettext('Email')} checked={s.channels.email.on} onChange={(on) => setChannel('email', {on})} />
      {s.channels.email.on && (
        <Box sx={row}>
          <Select label={gettext('Mail profile')} value={s.channels.email.profileId} onChange={(v) => setChannel('email', {profileId: v})} options={withBlank(mail)} />
          <TextField label={gettext('To (me, or addresses separated by commas)')} value={s.channels.email.recipients} onChange={(e) => setChannel('email', {recipients: e.target.value})} />
        </Box>
      )}
      <Checkbox label={gettext('Object storage')} checked={s.channels.s3.on} onChange={(on) => setChannel('s3', {on})} />
      {s.channels.s3.on && (
        <Box sx={row}>
          <Select label={gettext('Storage profile')} value={s.channels.s3.profileId} onChange={(v) => setChannel('s3', {profileId: v})} options={withBlank(store)} />
          <TextField label={gettext('Object name')} value={s.channels.s3.objectName} onChange={(e) => setChannel('s3', {objectName: e.target.value})} />
        </Box>
      )}
      <Checkbox label={gettext('Signed webhook')} checked={s.channels.webhook.on} onChange={(on) => setChannel('webhook', {on})} />
      {s.channels.webhook.on && (
        <>
          <TextField label={gettext('Webhook address (https)')} value={s.channels.webhook.url} onChange={(e) => setChannel('webhook', {url: e.target.value})} />
          <Box sx={hint}>{(catalog?.webhook_hosts || []).length
            ? `${gettext('Allowed hosts')}: ${catalog.webhook_hosts.map((h) => h.host).join(', ')}`
            : gettext('No webhook host is on the allow-list: the administrator adds one in the application configuration.')}</Box>
        </>
      )}
      {(s.channels.email.on || s.channels.s3.on) && (
        <Select label={gettext('Endpoint whose delivery profiles are used')} value={s.endpointId} onChange={(v) => set({endpointId: v})}
          options={withBlank((catalog?.endpoints || []).map((e) => ({value: e.id, label: e.label})))} />
      )}
      {s.kind === 'subscription' && (
        <Select label={gettext('File format')} value={s.format} onChange={(v) => set({format: v})} options={withBlank(FORMATS.map((f) => ({value: f, label: f.toUpperCase()})))} />
      )}
      {s.kind === 'subscription' && <Box sx={hint}>{gettext('The display must allow exporting in this format in its result policy; hidden columns are never in the file.')}</Box>}
    </Stack>
  );
}

Editor.propTypes = {state: PropTypes.object.isRequired, set: PropTypes.func.isRequired, job: PropTypes.object, catalog: PropTypes.object};

export function DeliveryDialog({open, job, client, start, onClose, onChanged}) {
  const [items, setItems] = useState([]);
  const [catalog, setCatalog] = useState(null);
  const [selected, setSelected] = useState('');
  const [view, setView] = useState('list');                  // list | edit | history | test
  const [form, setForm] = useState(null);
  const [history, setHistory] = useState([]);
  const [report, setReport] = useState(null);
  const [confirm, setConfirm] = useState(null);              // the delivery about to be switched on
  const [muteFor, setMuteFor] = useState(MUTES[0].minutes);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const jobId = job?.job_id;

  const load = useCallback(async () => {
    if (!jobId) return;
    const list = await client.deliveries(jobId);
    setItems(list.items || []);
  }, [client, jobId]);

  useEffect(() => {
    if (!open || !jobId) return;
    setError(''); setView('list'); setSelected(''); setReport(null); setConfirm(null);
    load().catch((e) => setError(e.message));
    client.deliveryCatalog().then(setCatalog).catch(() => setCatalog({profiles: [], endpoints: [], webhook_hosts: []}));
    if (start === 'new_alert' || start === 'new_subscription') {
      setForm(emptyDelivery(start === 'new_alert' ? 'alert' : 'subscription', job));
      setView('edit');
    }
  }, [open, jobId, start, client, load, job]);

  const act = async (fn) => {
    setBusy(true); setError('');
    try { await fn(); await load(); if (onChanged) onChanged(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const current = items.find((d) => d.id === selected);
  const level = job?.level;
  const canEdit = level !== 'view';
  const canManage = level === undefined || level === 'manage';
  const problemList = form ? problems(form) : [];

  const edit = () => act(async () => { setForm(stateFromDelivery(await client.delivery(current.id))); setView('edit'); });
  const save = () => act(async () => {
    const definition = deliveryFromState(form);
    if (form.id) await client.updateDelivery(form.id, form.revision, definition); else await client.createDelivery(jobId, definition);
    setView('list'); setForm(null);
  });
  const openHistory = () => act(async () => { setHistory((await client.deliveryHistory(current.id)).items || []); setView('history'); });
  const runTest = () => act(async () => { setReport(await client.testDelivery(current.id)); setView('test'); });
  const mine = (d) => d.mine || canEdit;

  const list = (
    <Stack gap="standard">
      <Banner status="info">{gettext('Outward effects are off until switched on. Approving a job switches on nothing outward. Delivery is at most once; an unknown outcome is recorded, not retried.')}</Banner>
      <Box sx={row}>
        <Button intent={items.length === 0 ? 'primary' : 'default'} disabled={busy || !canEdit} onClick={() => { setForm(emptyDelivery('alert', job)); setView('edit'); }}>{gettext('New alert')}</Button>
        <Button disabled={busy || !canEdit} onClick={() => { setForm(emptyDelivery('subscription', job)); setView('edit'); }}>{gettext('New subscription')}</Button>
        <Button disabled={busy || !current || !mine(current)} onClick={edit}>{gettext('Edit')}</Button>
        <Button disabled={busy || !current || !mine(current)} onClick={runTest}>{gettext('Test')}</Button>
        <Button disabled={busy || !current || current.switch.state !== 'on'} onClick={() => act(async () => setReport(await client.runDelivery(current.id)))}>{gettext('Run now')}</Button>
        <Button disabled={busy || !current || !canManage} intent={current?.switch.state === 'on' ? 'default' : 'primary'}
          onClick={() => (current.switch.state === 'on' ? act(() => client.switchDelivery(current.id, false)) : act(async () => setConfirm(await client.delivery(current.id))))}>
          {current?.switch.state === 'on' ? gettext('Switch off') : gettext('Switch on')}
        </Button>
      </Box>
      <Box sx={row}>
        <Select label={gettext('Mute for')} value={String(muteFor)} onChange={(v) => setMuteFor(Number(v))} options={MUTES.map((m) => ({value: String(m.minutes), label: m.label}))} />
        <Button disabled={busy || !current || current.kind !== 'alert'} onClick={() => act(() => client.deliveryAction(current.id, 'mute', {minutes: muteFor}))}>{gettext('Mute')}</Button>
        <Button disabled={busy || !current || !current.muted_until} onClick={() => act(() => client.deliveryAction(current.id, 'unmute'))}>{gettext('Unmute')}</Button>
        <Button disabled={busy || !current || current.kind !== 'alert'} onClick={() => act(() => client.deliveryAction(current.id, 'rearm'))}>{gettext('Re-arm')}</Button>
        <Button disabled={busy || !current} onClick={() => act(() => client.deliveryAction(current.id, current.status === 'paused' ? 'resume' : 'pause'))}>
          {current?.status === 'paused' ? gettext('Resume') : gettext('Pause')}
        </Button>
        <Button disabled={busy || !current} onClick={openHistory}>{gettext('History')}</Button>
        <Button disabled={busy || !current || !mine(current)} intent="danger" onClick={() => act(async () => { await client.removeDelivery(current.id); setSelected(''); })}>{gettext('Remove')}</Button>
      </Box>
      {items.length === 0 && <Box sx={hint}>{gettext('This job has no alerts or subscriptions yet.')}</Box>}
      {items.length > 0 && (
        <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('Deliveries')}>
          <thead><tr>{[gettext('Name'), gettext('Kind'), gettext('Sends'), gettext('Schedule'), gettext('State'), ''].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.id} aria-selected={d.id === selected} style={d.id === selected ? {background: 'var(--sr-surface-selected)'} : undefined}>
                <td style={cell}><Button aria-label={`${gettext('Select')} ${d.name}`} onClick={() => setSelected(d.id)}>{d.name}</Button></td>
                <td style={cell}>{d.kind === 'alert' ? gettext('Alert') : gettext('Subscription')}</td>
                <td style={cell}>{d.switch.state === 'on' ? gettext('on') : gettext('off')}</td>
                <td style={cell}>{d.schedule.expression} {d.schedule.timezone}</td>
                <td style={cell}>{stateText(d)}{d.condition_text ? ` · ${d.condition_text}` : ''}</td>
                <td style={cell}>{d.next_run_at ? `${gettext('next')} ${d.next_run_at.slice(0, 16).replace('T', ' ')}` : ''}</td>
              </tr>
            ))}
          </tbody>
        </Box>
      )}
      {confirm && (
        <Banner status="warning">
          <Stack gap="standard">
            <Box>{`${gettext('Switch on')} "${confirm.name}"? ${gettext('It will send to')}: ${channelSummary(confirm.definition || {}) || gettext('the channels you chose')}.`}</Box>
            <Box sx={row}>
              <Button intent="primary" disabled={busy} onClick={() => act(async () => { await client.switchDelivery(confirm.id, true); setConfirm(null); })}>{gettext('Switch on')}</Button>
              <Button onClick={() => setConfirm(null)}>{gettext('Cancel')}</Button>
            </Box>
          </Stack>
        </Banner>
      )}
      {report && !report.outcome && report.items === undefined && <Box sx={hint}>{gettext('Run finished.')}</Box>}
    </Stack>
  );

  let body = list;
  let actions = <Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>;
  let title = `${gettext('Alerts and subscriptions')}: ${job?.name || ''}`;
  if (view === 'edit' && form) {
    title = form.id ? `${gettext('Edit')}: ${form.name}` : (form.kind === 'alert' ? gettext('New alert') : gettext('New subscription'));
    body = (
      <Stack gap="standard">
        <Editor state={form} set={(patch) => setForm({...form, ...patch})} job={job} catalog={catalog} />
        {problemList.length > 0 && <Box sx={hint}>{problemList.join(' ')}</Box>}
      </Stack>
    );
    actions = (
      <>
        <Button onClick={() => { setView('list'); setForm(null); }}>{gettext('Cancel')}</Button>
        <Button intent="primary" disabled={busy || problemList.length > 0} onClick={save}>{form.kind === 'alert' ? gettext('Save alert') : gettext('Save subscription')}</Button>
      </>
    );
  } else if (view === 'history') {
    title = `${gettext('History')}: ${current?.name || ''}`;
    body = (
      <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}} aria-label={gettext('History')}>
        <thead><tr>{[gettext('When'), gettext('Trigger'), gettext('Result'), gettext('Sent'), gettext('Channels')].map((h, i) => <th key={i} style={cell}>{h}</th>)}</tr></thead>
        <tbody>{history.map((e) => (
          <tr key={e.id}>
            <td style={cell}>{e.at.slice(0, 19).replace('T', ' ')}</td><td style={cell}>{e.trigger}</td>
            <td style={cell}>{OUTCOME_TEXT[e.outcome] || e.outcome}{e.suppressed ? ` (${e.suppressed})` : ''}</td>
            <td style={cell}>{e.fired ? gettext('yes') : ''}</td>
            <td style={cell}>{(e.deliveries || []).map((d) => `${d.channel}: ${d.state}${d.code ? ` (${d.code})` : ''}`).join('; ')}</td>
          </tr>
        ))}</tbody>
      </Box>
    );
    actions = <Button intent="primary" onClick={() => setView('list')}>{gettext('Back')}</Button>;
  } else if (view === 'test' && report) {
    title = `${gettext('Test')}: ${current?.name || ''}`;
    body = (
      <Stack gap="standard">
        <Banner status="info">{gettext('Nothing was sent.')}</Banner>
        {report.outcome && <Box>{`${gettext('Value')}: ${report.outcome.value ?? '—'} · ${gettext('would fire')}: ${report.would_fire ? gettext('yes') : gettext('no')}${report.suppressed ? ` (${report.suppressed})` : ''}`}</Box>}
        <Box component="pre" sx={{whiteSpace: 'pre-wrap', fontSize: '0.8125rem'}}>{report.message?.text}</Box>
        {(report.deliveries || []).map((d, i) => <Box key={i} sx={hint}>{`${d.channel} → ${d.target}: ${d.state}${d.code ? ` (${d.code})` : ''}`}</Box>)}
      </Stack>
    );
    actions = <Button intent="primary" onClick={() => setView('list')}>{gettext('Back')}</Button>;
  }

  return (
    <Dialog open={open} title={title} size="large" busy={busy} validationError={error} onClose={onClose} actions={actions}>
      {body}
    </Dialog>
  );
}

DeliveryDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, client: PropTypes.object.isRequired, start: PropTypes.string, onClose: PropTypes.func.isRequired, onChanged: PropTypes.func,
};

/** The in-app notifications of the signed-in user (AN-DLV-07): the list, and marking them read. */
export function NotificationsDialog({open, client, onClose, onChanged}) {
  const [data, setData] = useState({unread: 0, items: []});
  const [error, setError] = useState('');
  const load = useCallback(() => client.notifications().then(setData).catch((e) => setError(e.message)), [client]);
  useEffect(() => { if (open) { setError(''); load(); } }, [open, load]);
  const read = async (ids) => {
    try { await client.markNotificationsRead(ids); await load(); if (onChanged) onChanged(); } catch (e) { setError(e.message); }
  };
  return (
    <Dialog open={open} title={gettext('Notifications')} size="large" validationError={error} onClose={onClose}
      actions={(<><Button disabled={data.unread === 0} onClick={() => read(null)}>{gettext('Mark all as read')}</Button><Button intent="primary" onClick={onClose}>{gettext('Close')}</Button></>)}>
      <Stack gap="standard">
        {data.items.length === 0 && <Box sx={hint}>{gettext('Nothing to show.')}</Box>}
        {data.items.map((n) => (
          <Box key={n.id} sx={{borderBottom: '1px solid var(--sr-border-subtle)', pb: 1, opacity: n.read ? 0.65 : 1}}>
            <Box sx={{fontWeight: n.read ? 400 : 600}}>{n.title}</Box>
            <Box sx={hint}>{n.at.slice(0, 19).replace('T', ' ')}</Box>
            <Box component="pre" sx={{whiteSpace: 'pre-wrap', fontSize: '0.8125rem', m: 0}}>{n.body}</Box>
            {!n.read && <Button onClick={() => read([n.id])}>{gettext('Mark as read')}</Button>}
          </Box>
        ))}
      </Stack>
    </Dialog>
  );
}

NotificationsDialog.propTypes = {open: PropTypes.bool, client: PropTypes.object.isRequired, onClose: PropTypes.func.isRequired, onChanged: PropTypes.func};
