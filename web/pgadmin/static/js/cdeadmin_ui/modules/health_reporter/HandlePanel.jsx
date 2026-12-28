/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// What a person does about a problem (docs/HEALTH_REPORTER.md 5.5): acknowledge it, comment on it, schedule downtime, or ask for a check now. Shown with the detail of the
// host or service chosen; the host refuses what the person may not do and says why. Downtime here is fixed (a start and an end); flexible downtime waits in its window; the calendar link is not built.

import {useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Checkbox, Select} from '../../primitives/Choice';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {healthError} from './healthClient';
import {SWITCHES} from './switchNames';

const local = (date) => new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);

export default function HandlePanel({client, row, action, onDone, onPick}) {
  const [comment, setComment] = useState('');
  const [sticky, setSticky] = useState(false);
  const [children, setChildren] = useState(false);
  const [start, setStart] = useState(local(new Date()));
  const [end, setEnd] = useState(local(new Date(Date.now() + 3600000)));
  const [message, setMessage] = useState(null);
  const [flexible, setFlexible] = useState(false);
  const [minutes, setMinutes] = useState('60');
  const [passive, setPassive] = useState(row.kind === 'host' ? 'DOWN' : 'CRITICAL');
  const guard = async (work) => {
    setMessage(null);
    try { await work(); onDone(); } catch (error) { setMessage(healthError(error).message); }
  };
  const common = (label, body) => (
    <Box component="form" aria-label={label} onSubmit={(event) => event.preventDefault()} sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap', paddingTop: 1}}>{body}</Box>);
  const text = (label) => <TextField label={label} value={comment} onChange={(event) => setComment(event.target.value)} />;
  let form = null;
  if (action === 'ack') {
    form = common(gettext('Acknowledge'), <>
      {text(gettext('Comment'))}
      <Checkbox label={gettext('Sticky (until it is well again)')} checked={sticky} onChange={(checked) => setSticky(Boolean(checked))} />
      <Button intent="primary" onClick={() => guard(() => client.acknowledge(row.key, comment, sticky))}>{gettext('Acknowledge')}</Button></>);
  } else if (action === 'comment') {
    form = common(gettext('Comment'), <>
      {text(gettext('Comment'))}
      <Button intent="primary" disabled={!comment.trim()} onClick={() => guard(() => client.addComment(row.key, comment))}>{gettext('Add comment')}</Button></>);
  } else if (action === 'downtime') {
    form = common(gettext('Downtime'), <>
      <TextField label={gettext('Start')} type="datetime-local" value={start} onChange={(event) => setStart(event.target.value)} />
      <TextField label={gettext('End')} type="datetime-local" value={end} onChange={(event) => setEnd(event.target.value)} />
      {text(gettext('Comment'))}
      <Checkbox label={gettext('Flexible: starts when a problem begins inside this window')} checked={flexible} onChange={(checked) => setFlexible(Boolean(checked))} />
      {flexible ? <TextField label={gettext('Lasts (minutes)')} type="number" value={minutes} onChange={(event) => setMinutes(event.target.value)} /> : null}
      {row.kind === 'host' ? <Checkbox label={gettext('Include child hosts')} checked={children} onChange={(checked) => setChildren(Boolean(checked))} /> : null}
      <Button intent="primary" onClick={() => guard(() => client.scheduleDowntime(row.key, new Date(start).getTime() / 1000, new Date(end).getTime() / 1000, comment, children, flexible, Number(minutes) * 60))}>{gettext('Schedule downtime')}</Button></>);
  } else if (action === 'passive') {
    const names = row.kind === 'host' ? ['UP', 'DOWN', 'UNREACHABLE'] : ['OK', 'WARNING', 'CRITICAL', 'UNKNOWN'];
    form = common(gettext('Passive result'), <>
      <Select label={gettext('State')} value={passive} options={names.map((n) => ({value: n, label: n}))} onChange={(v) => setPassive(v)} />
      {text(gettext('Output'))}
      <Button intent="primary" onClick={() => guard(() => client.submitPassive(row.key, passive, comment))}>{gettext('Submit result')}</Button></>);
  }
  return (
    <Box component="section" aria-label={gettext('Handle')} data-testid="health-handle" sx={{paddingTop: 1}}>
      <Stack sx={{gap: 1}}>
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
          {row.problem ? <Button onClick={() => onPick('ack')} aria-pressed={action === 'ack'}>{gettext('Acknowledge')}</Button> : null}
          <Button onClick={() => onPick('comment')} aria-pressed={action === 'comment'}>{gettext('Comment')}</Button>
          <Button onClick={() => onPick('downtime')} aria-pressed={action === 'downtime'}>{gettext('Downtime')}</Button>
          <Button onClick={() => onPick('passive')} aria-pressed={action === 'passive'}>{gettext('Passive result')}</Button>
          <Button onClick={() => guard(() => client.checkNow([row.key]))}>{gettext('Check now')}</Button>
        </Box>
        {form}
        <Box role="group" aria-label={gettext('Switches')} sx={{display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center'}}>
          {SWITCHES().map(([name, text]) => {
            const mine = (row.switches || {})[name];
            const shown = mine === undefined ? gettext('as configured') : mine ? gettext('on') : gettext('off');
            return (<span key={name}>{text}: {shown}{' '}
              <Button aria-label={`${text} ${gettext('on')}`} onClick={() => guard(() => client.setSwitch(row.key, name, true))}>{gettext('On')}</Button>
              <Button aria-label={`${text} ${gettext('off')}`} onClick={() => guard(() => client.setSwitch(row.key, name, false))}>{gettext('Off')}</Button>
              {mine !== undefined ? <Button aria-label={`${text} ${gettext('as configured')}`} onClick={() => guard(() => client.setSwitch(row.key, name, null))}>{gettext('As configured')}</Button> : null}</span>);
          })}
        </Box>
        {message ? <div role="alert">{message}</div> : null}
      </Stack></Box>
  );
}

HandlePanel.propTypes = {client: PropTypes.object.isRequired, row: PropTypes.object.isRequired, action: PropTypes.string, onDone: PropTypes.func.isRequired, onPick: PropTypes.func.isRequired};
