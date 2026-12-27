/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Schedules, event triggers and recipient groups (docs/REPORTING.md section 9, RP-D14, RP-D25, RP-D28): a schedule or an event makes a draft as the person who set it up,
// and never sends it; sending after sign-off needs the template marked for it and an administrator's switch, and is offered only when both are on. Drafts a schedule made
// and nobody reviewed for 90 days are listed here to delete; they are never removed for you.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import {CommandBinder} from './reportCommands';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {reportError} from './reportClient';
import {splitAddresses} from './reportModel';

const PERIOD_WORDS = {last_week: 'Last week', last_month: 'Last month', yesterday: 'Yesterday', last_7_days: 'Last 7 days', last_30_days: 'Last 30 days'};

export default function SchedulesTab({client, templates}) {
  const [data, setData] = useState(null);
  const [chosen, setChosen] = useState(null);
  const [delivery, setDelivery] = useState(null);
  const [message, setMessage] = useState(null);
  const [name, setName] = useState('');
  const [templateId, setTemplateId] = useState('');
  const [kind, setKind] = useState('schedule');
  const [cron, setCron] = useState('0 7 * * 1');
  const [zone, setZone] = useState('UTC');
  const [period, setPeriod] = useState('last_week');
  const [event, setEvent] = useState('incident_resolved');
  const [severity, setSeverity] = useState('');
  const [mode, setMode] = useState('draft');
  const [channel, setChannel] = useState('email');
  const [sendTo, setSendTo] = useState('');
  const [sendFolder, setSendFolder] = useState('');
  const [sendFormats, setSendFormats] = useState('pdf');
  const [approved, setApproved] = useState(null);
  const [newKind, setNewKind] = useState('domain');
  const [newValue, setNewValue] = useState('');
  const [groupName, setGroupName] = useState('');
  const [groupAddresses, setGroupAddresses] = useState('');

  const load = useCallback(async () => {
    try { const [s, d] = await Promise.all([client.schedules(), client.delivery()]); setData(s); setDelivery(d); if (typeof client.recipients === 'function') setApproved(await client.recipients()); } catch (e) { setMessage(reportError(e).message); }
  }, [client]);
  useEffect(() => { load(); }, [load]);
  const guard = async (work) => { setMessage(null); try { await work(); await load(); } catch (e) { setMessage(reportError(e).message); } };

  const create = () => guard(async () => {
    const definition = kind === 'schedule' ? {kind, cron, time_zone: zone, parameters: {}} : {kind, event, filters: severity ? {severity: splitAddresses(severity)} : {}, time_zone: zone, parameters: {}};
    const template = await client.get(templateId);
    const periodParam = template.template.parameters.find((p) => p.type === 'period');
    if (periodParam) definition.parameters[periodParam.key] = {relative: period};
    if (mode === 'send') {
      definition.mode = 'send';
      definition.delivery = channel === 'email'
        ? {channel, formats: splitAddresses(sendFormats), to: splitAddresses(sendTo)}
        : {channel, formats: splitAddresses(sendFormats), folder: sendFolder};
    }
    await client.createSchedule(name.trim(), templateId, definition);
    setName('');
  });

  if (!data) return <Box sx={{padding: 2}}>{message ? <div role="alert">{message}</div> : 'Loading…'}</Box>;
  const picked = data?.items?.find((s) => s.id === chosen && s.owner_id === data.you);
  const scheduleCommands = picked ? {
    'schedule.run': () => guard(() => client.runSchedule(picked.id)),
    'schedule.pause': () => guard(() => client.updateSchedule(picked.id, picked.revision, {enabled: !picked.enabled})),
    'schedule.delete': () => guard(async () => { await client.removeSchedule(picked.id, picked.revision); setChosen(null); }),
  } : {};
  return (
    <Box sx={{padding: 2}} data-testid="schedules-tab">
      <CommandBinder commands={{'schedule.create': name.trim() && templateId ? create : null, ...scheduleCommands}} />
      <Stack sx={{gap: 1.5}}>
        <p style={{margin: 0}}>A schedule makes a draft on a timetable, as you, with what you can read then. It never sends by itself. {data.options.send_after_signoff.available ? '' : data.options.send_after_signoff.reason}</p>
        {message ? <div role="alert">{message}</div> : null}
        <Box component="section" aria-label="New schedule" sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label="Schedule name" value={name} onChange={(event_) => setName(event_.target.value)} />
          <Select label="Template" value={templateId} options={[{value: '', label: 'Choose a template'}, ...templates.map((t) => ({value: t.id, label: t.name}))]} onChange={setTemplateId} />
          <Select label="Trigger" value={kind} options={[{value: 'schedule', label: 'On a schedule'}, {value: 'event', label: 'When an event happens'}]} onChange={setKind} />
          {kind === 'schedule'
            ? <TextField label="Cron (minute hour day month weekday)" value={cron} onChange={(event_) => setCron(event_.target.value)} />
            : <>
              <Select label="Event" value={event} options={data.options.events.map((e) => ({value: e, label: e.replace('_', ' ')}))} onChange={setEvent} />
              <TextField label="Only severities (optional)" value={severity} onChange={(event_) => setSeverity(event_.target.value)} />
            </>}
          <TextField label="Time zone" value={zone} onChange={(event_) => setZone(event_.target.value)} />
          <Select label="Period" value={period} options={data.options.relative_periods.map((p) => ({value: p, label: PERIOD_WORDS[p] || p}))} onChange={setPeriod} />
          {data.options.send_after_signoff.available ? (
            <Select label="What it makes" value={mode} options={[{value: 'draft', label: 'A draft for review'}, {value: 'send', label: 'Send after sign-off (template must allow it)'}]} onChange={setMode} />) : null}
          {mode === 'send' ? (
            <>
              <Select label="Send by" value={channel} options={[{value: 'email', label: 'E-mail'}, {value: 'folder', label: 'Folder'}]} onChange={setChannel} />
              <TextField label="Formats" value={sendFormats} onChange={(event_) => setSendFormats(event_.target.value)} helperText="pdf, docx, odt, md, html, xlsx, csv" />
              {channel === 'email' ? <TextField label="Send to" value={sendTo} onChange={(event_) => setSendTo(event_.target.value)} />
                : <TextField label="Folder" value={sendFolder} onChange={(event_) => setSendFolder(event_.target.value)} />}
            </>) : null}
          <Button intent="primary" disabled={!name.trim() || !templateId} onClick={create}>Create schedule</Button>
        </Box>
        <div role="note">Event triggers wait for the incident record: nothing raises &quot;incident resolved&quot; yet, so an event trigger saved now does not run until it exists.</div>
        {data.items.length === 0 ? <div>No schedules yet.</div> : (
          <table aria-label="Schedules" style={{borderCollapse: 'collapse', width: '100%'}}>
            <thead><tr>{['Name', 'Trigger', 'Next run', 'Last run', 'Result'].map((h) => <th key={h} scope="col" style={{textAlign: 'left'}}>{h}</th>)}<th scope="col" /></tr></thead>
            <tbody>
              {data.items.map((s) => (
                <tr key={s.id} aria-selected={chosen === s.id} onClick={() => setChosen(s.id)} style={chosen === s.id ? {outline: '2px solid #1d4ed8'} : undefined}>
                  <td>{s.name}{s.enabled ? '' : ' (off)'}</td>
                  <td>{s.kind === 'schedule' ? `Cron ${s.definition.cron} (${s.definition.time_zone})` : `Event ${s.definition.event}`}</td>
                  <td>{s.next_run_at || ''}</td><td>{s.last_run_at || ''}</td><td>{s.last_outcome || ''}</td>
                  <td>
                    {s.owner_id === data.you ? (
                      <>
                        <Button aria-label={`Run ${s.name} now`} onClick={() => guard(() => client.runSchedule(s.id))}>Run now</Button>
                        <Button aria-label={`${s.enabled ? 'Turn off' : 'Turn on'} ${s.name}`} onClick={() => guard(() => client.updateSchedule(s.id, s.revision, {enabled: !s.enabled}))}>{s.enabled ? 'Turn off' : 'Turn on'}</Button>
                        <Button aria-label={`Delete ${s.name}`} onClick={() => guard(() => client.removeSchedule(s.id, s.revision))}>Delete</Button>
                      </>) : null}
                  </td>
                </tr>))}
            </tbody>
          </table>)}
        {data.stale.length ? (
          <Box component="section" aria-label="Drafts nobody reviewed">
            <strong>Drafts older than 90 days that nobody reviewed</strong>
            <ul>{data.stale.map((d) => <li key={d.id}>{d.name}, made {d.created_at}</li>)}</ul>
            <div>They are kept until you delete them from the Reports tab.</div>
          </Box>) : null}
        {approved ? (
          <Box component="section" aria-label="Approved recipients">
            <strong>Approved recipients</strong>
            <div>A report goes only to addresses and domains the mail profile allows or an administrator approved here.</div>
            <ul>
              {approved.domains.map((d) => <li key={`d${d}`}>Domain {d} {approved.can_approve ? <Button aria-label={`Remove domain ${d}`} onClick={() => guard(() => client.unapproveRecipient('domain', d))}>Remove</Button> : null}</li>)}
              {approved.addresses.map((a) => <li key={`a${a}`}>Address {a} {approved.can_approve ? <Button aria-label={`Remove address ${a}`} onClick={() => guard(() => client.unapproveRecipient('address', a))}>Remove</Button> : null}</li>)}
              {approved.domains.length + approved.addresses.length === 0 ? <li>None approved here.</li> : null}
            </ul>
            {approved.can_approve ? (
              <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                <Select label="Approve a" value={newKind} options={[{value: 'domain', label: 'Domain'}, {value: 'address', label: 'Address'}]} onChange={setNewKind} />
                <TextField label="Domain or address" value={newValue} onChange={(event_) => setNewValue(event_.target.value)} />
                <Button disabled={!newValue.trim()} onClick={() => guard(async () => { await client.approveRecipient(newKind, newValue.trim()); setNewValue(''); })}>Approve</Button>
              </Box>) : <div>Approving a recipient needs the permission to approve report recipients.</div>}
          </Box>) : null}
        <Box component="section" aria-label="Recipient groups">
          <strong>Recipient groups</strong>
          {delivery && delivery.groups.length ? <ul>{delivery.groups.map((g) => (
            <li key={g.name}>{g.name}: {g.addresses.join(', ')} <Button aria-label={`Delete group ${g.name}`} onClick={() => guard(() => client.removeGroup(g.name))}>Delete</Button></li>))}</ul> : <div>No groups yet.</div>}
          <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label="Group name" value={groupName} onChange={(event_) => setGroupName(event_.target.value)} />
            <TextField label="Addresses" value={groupAddresses} onChange={(event_) => setGroupAddresses(event_.target.value)} />
            <Button disabled={!groupName.trim()} onClick={() => guard(async () => { await client.saveGroup(groupName.trim(), splitAddresses(groupAddresses)); setGroupName(''); setGroupAddresses(''); })}>Save group</Button>
          </Box>
          <div>Each address is still checked against the approved recipients when a report is reviewed for sending.</div>
        </Box>
      </Stack>
    </Box>
  );
}

SchedulesTab.propTypes = {client: PropTypes.object.isRequired, templates: PropTypes.array.isRequired};
