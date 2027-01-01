/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Run a saved pipeline, a change-capture flow or a replication observation unattended (docs/DATA_DEVELOPER.md DD-ETL, DD-CDC, DD-REP): authorise it for a number of days, see when it will run and how it
// ended, pause, resume, revoke, run it now. One block serves all three: what differs (what must be acknowledged, whether a database name is typed) comes in as props.
// Every check and every refusal is the host's; this block shows the answer. A run with an unknown outcome pauses the schedule and is settled in the run list, never retried here.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Checkbox} from '../../primitives/Choice';

const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');
const PAUSED = {
  paused_by_owner: gettext('Paused by you.'), repeated_failures: gettext('Paused after three failed runs in a row.'), outcome_unknown: gettext('Paused: a run has an unknown outcome. Check the target and settle the run first.'),
  definition_changed: gettext('Paused: it was saved again. Authorise the new version.'), flow_stopped: gettext('Paused: the flow stopped on a change to the table\'s columns. Choose Add or Ignore, then resume.'), delegation_expired: gettext('Paused: the authority to run unattended expired. Authorise again.'),
  revoked: gettext('Revoked: Studio no longer holds the authority to run this unattended.'), subject_missing: gettext('Paused: what it ran no longer exists.'),
};

export default function UnattendedSchedule({client, id, name, noun = 'pipeline', ack = null, typedLabel = null}) {
  const [info, setInfo] = useState(null);
  const [expression, setExpression] = useState('0 3 * * *');
  const [timezone, setTimezone] = useState('UTC');
  const [days, setDays] = useState('30');
  const [acked, setAcked] = useState(false);
  const [typed, setTyped] = useState('');
  const [lag, setLag] = useState(null);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => client.scheduleGet(id).then(setInfo).catch((e) => setProblem(why(e))), [client, id]);
  useEffect(() => { setInfo(null); setProblem(''); load(); }, [load]);
  const act = async (work) => { setBusy(true); setProblem(''); try { await work(); await load(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); } };
  if (!info) return <div>{problem || gettext('Reading…')}</div>;
  if (!info.available) return <div role="group" aria-label={gettext('Schedule')}>{gettext('Unattended runs are not available: the worker key authority is not configured.')}</div>;
  const s = info.schedule;
  const lagText = lag === null ? (info.lag?.schedule ?? '') : lag;
  return (
    <Box data-testid="unattended-schedule" role="group" aria-label={gettext('Schedule')} sx={{display: 'flex', flexDirection: 'column', gap: 1, borderTop: '1px solid', paddingTop: 1}}>
      <h4 style={{margin: '4px 0'}}>{gettext('Run on a schedule')}</h4>
      <p style={{margin: 0}}>{`${gettext('Studio runs this unattended, even while locked, using authority you give for a number of days, one authority for each server it uses. It runs at most every five minutes. If you save the')} ${noun} ${gettext('again, or any authority expires, the schedule pauses. A run with an unknown outcome pauses it until you have settled it.')}`}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      {s ? (
        <section aria-label={gettext('Schedule state')} role="status">
          <strong>{`${s.status === 'active' ? gettext('Active') : gettext('Paused')}: ${s.schedule.expression} (${s.schedule.timezone})`}</strong>
          {s.pause_reason ? <div>{PAUSED[s.pause_reason] || s.pause_reason}</div> : null}
          {s.next.length ? <div>{`${gettext('Next runs')}: ${s.next.join(', ')}`}</div> : null}
          <div>{s.last_state ? `${gettext('Last run')}: ${s.last_state} ${s.last_run_at || ''}, ${s.consecutive_failures} ${gettext('failure(s) in a row')}` : gettext('Not run yet.')}</div>
          <ul aria-label={gettext('Authority')}>{s.servers.map((v) => <li key={v.endpoint_id}>{`${v.primary ? gettext('Target') : gettext('Source')}${v.writes ? ` (${gettext('may write')})` : ''}: ${v.unattended ? gettext('authorised until') : gettext('not authorised since')} ${v.expires_at}`}</li>)}</ul>
          {s.occurrences.length ? <ul aria-label={gettext('Scheduled runs')}>{s.occurrences.map((o) => <li key={o.scheduled_for}>{`${o.scheduled_for}: ${o.state}${o.error ? ` (${o.error})` : ''}`}</li>)}</ul> : null}
          <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
            {info.can_schedule ? (s.status === 'active'
              ? <Button disabled={busy} onClick={() => act(() => client.scheduleAct('pause', id))}>{gettext('Pause')}</Button>
              : <Button disabled={busy} onClick={() => act(() => client.scheduleAct('resume', id))}>{gettext('Resume')}</Button>) : null}
            {info.can_run && s.status === 'active' ? <Button disabled={busy} onClick={() => act(() => client.scheduleAct('run_now', id))}>{gettext('Run once now')}</Button> : null}
            {info.lag && info.can_schedule ? (
              <>
                <TextField label={gettext('Lag limit for this schedule, in seconds (empty: the server\'s limit)')} value={String(lagText)} onChange={(e) => setLag(e.target.value)} />
                <Button disabled={busy} onClick={() => act(async () => { await client.scheduleLimit(id, String(lagText).trim() === '' ? null : Number(lagText)); setLag(null); })}>{gettext('Save the lag limit')}</Button>
              </>) : null}
            {info.can_schedule ? <Button disabled={busy} onClick={() => act(() => client.scheduleAct('revoke', id))}>{gettext('Revoke the authority')}</Button> : null}
            {info.can_schedule ? <Button intent="danger" disabled={busy} onClick={() => act(() => client.scheduleAct('remove', id))}>{gettext('Remove the schedule')}</Button> : null}
          </Box>
        </section>) : null}
      {info.can_schedule ? (
        <Box role="group" aria-label={gettext('Authorise a schedule')} sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Cron expression (five fields)')} value={expression} onChange={(e) => setExpression(e.target.value)} />
          <TextField label={gettext('Time zone')} value={timezone} onChange={(e) => setTimezone(e.target.value)} />
          <TextField label={gettext('Authorise for (days)')} value={days} onChange={(e) => setDays(e.target.value)} />
          {ack ? <Checkbox label={ack.label} checked={acked} onChange={(v) => setAcked(Boolean(v))} /> : null}
          {typedLabel ? <TextField label={typedLabel} value={typed} onChange={(e) => setTyped(e.target.value)} /> : null}
          <Button intent="danger" disabled={busy || (typedLabel && !typed) || (ack && !acked)}
            onClick={() => act(() => client.scheduleAuthorize(id, {schedule: {expression: expression.trim(), timezone: timezone.trim()}, days: Number(days), acknowledged: ack ? {[ack.key]: acked} : {}, typed: typedLabel ? typed : undefined, name}))}>{s ? gettext('Authorise again') : gettext('Authorise and schedule')}</Button>
        </Box>) : <div>{gettext('Scheduling this needs a permission you do not hold.')}</div>}
    </Box>
  );
}

UnattendedSchedule.propTypes = {client: PropTypes.object.isRequired, id: PropTypes.string.isRequired, name: PropTypes.string, noun: PropTypes.string, ack: PropTypes.shape({key: PropTypes.string, label: PropTypes.string}), typedLabel: PropTypes.string};
