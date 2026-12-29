/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Project Manager's schedules (docs/PROJECT_MANAGER.md PM-SCH-03): chores that ran only on a click now run every so often, as the person who set them up. A missed one
// runs once and is marked late; a failed one says why and tries again. The host decides every rule (work_store/scheduler.py).

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {workErrorMessage} from './workClient';
import {CommandBinder} from './pmCommands';

const JOB_LABELS = {
  asset_reminders: gettext('Remind of expiring assets'), asset_checks: gettext('Check database assets\' connections'), people_sync: gettext('Read a people source'), version_reminders: gettext('Remind of unsupported database versions'), tracker_refresh: gettext('Read linked issues again'),
};

export default function SchedulePanel({client}) {
  const [data, setData] = useState({items: [], jobs: []});
  const [form, setForm] = useState({job: 'asset_reminders', every_minutes: '60', target: ''});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const [ranNote, setRanNote] = useState('');

  const load = useCallback(async () => {
    try { setData(await client.schedules()); } catch (e) { setProblem(workErrorMessage(e)); }
  }, [client]);
  useEffect(() => { load(); }, [load]);
  const act = async (work, note = '') => {
    setBusy(true); setProblem(''); setRanNote('');
    try { await work(); await load(); if (note) setRanNote(note); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const add = () => act(async () => { await client.addSchedule({...form, every_minutes: Number(form.every_minutes)}); });
  const needsTarget = form.job === 'people_sync';

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}} data-testid="schedule-panel">
      <CommandBinder commands={{'schedule.add': !busy && form.every_minutes ? add : null, 'schedule.refresh': () => load()}} />
      <h3 style={{margin: 0}}>{gettext('Schedules')}</h3>
      {problem ? <div role="alert">{problem}</div> : null}
      {ranNote ? <div role="status">{ranNote}</div> : null}
      {data.running === false ? <div role="status" data-testid="scheduler-off">{gettext('The scheduler is not running on this server, so these schedules do not run by themselves. Use Run now, or ask the administrator to switch the scheduler on (CDEADMIN_WORK_SCHEDULER).')}</div> : null}
      <table style={{borderCollapse: 'collapse', width: '100%'}} aria-label={gettext('Schedules')}>
        <thead><tr><th>{gettext('Chore')}</th><th>{gettext('Every')}</th><th>{gettext('Next')}</th><th>{gettext('Last run')}</th><th /></tr></thead>
        <tbody>
          {data.items.map((s) => (
            <tr key={s.id}>
              <td>{JOB_LABELS[s.job] || s.job}{s.target ? ` · ${s.target}` : ''}</td>
              <td>{s.every_minutes} {gettext('min')}</td>
              <td>{s.enabled ? s.next_run_at : gettext('off')}</td>
              <td>{s.last_run_at ? `${s.last_run_at} · ${s.last_ok ? s.last_result || gettext('done') : `${gettext('failed')}: ${s.last_result}`}${s.late ? ` · ${gettext('late')}` : ''}` : gettext('not yet')}</td>
              <td>
                <button type="button" disabled={busy} onClick={() => act(() => client.runSchedule(s.id), gettext('Ran.'))} aria-label={`${gettext('Run now')} ${JOB_LABELS[s.job] || s.job}`}>{gettext('Run now')}</button>{' '}
                <button type="button" disabled={busy} onClick={() => act(() => client.updateSchedule(s.id, {enabled: !s.enabled}))} aria-label={`${s.enabled ? gettext('Switch off') : gettext('Switch on')} ${JOB_LABELS[s.job] || s.job}`}>{s.enabled ? gettext('Switch off') : gettext('Switch on')}</button>{' '}
                <button type="button" disabled={busy} onClick={() => act(() => client.removeSchedule(s.id))} aria-label={`${gettext('Remove')} ${JOB_LABELS[s.job] || s.job}`}>{gettext('Remove')}</button>
              </td>
            </tr>))}
          {data.items.length ? null : <tr><td colSpan={5}>{gettext('Nothing is scheduled. Reminders of expiring assets only arrive when you ask for them until you add one.')}</td></tr>}
        </tbody>
      </table>
      <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add a schedule')}>
        <Select label={gettext('Chore')} value={form.job} onChange={(v) => setForm({...form, job: v})} options={data.jobs.map((j) => ({value: j, label: JOB_LABELS[j] || j}))} />
        <TextField label={gettext('Every (minutes)')} value={form.every_minutes} onChange={(e) => setForm({...form, every_minutes: e.target.value})} />
        {needsTarget || form.job === 'asset_checks' ? <TextField label={needsTarget ? gettext('Source id') : gettext('Asset id (empty: all linked)')} value={form.target} onChange={(e) => setForm({...form, target: e.target.value})} /> : null}
        <Button disabled={busy || !form.every_minutes || (needsTarget && !form.target)} onClick={add}>{gettext('Add schedule')}</Button>
      </Box>
    </Box>
  );
}
SchedulePanel.propTypes = {client: PropTypes.object.isRequired};
