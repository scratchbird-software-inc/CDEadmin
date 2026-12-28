/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The time period editor (docs/HEALTH_REPORTER.md 5.1 HR-NAG-CFG-07, HR-D32): the ranges of each weekday, dates that differ, and the periods it excludes.
// A value is kept as Nagios writes it ("09:00-17:00,18:00-20:00"). Date rules other than YYYY-MM-DD ("january 1", "monday 3 may") are not applied by the engine yet
// and stay as rows under "Other attributes", so nothing is lost. The engine reads times in the time zone of the machine it runs on.

import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';

export const DAYS = () => [['monday', gettext('Monday')], ['tuesday', gettext('Tuesday')], ['wednesday', gettext('Wednesday')], ['thursday', gettext('Thursday')],
  ['friday', gettext('Friday')], ['saturday', gettext('Saturday')], ['sunday', gettext('Sunday')]];
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const RANGE = /^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$/;

export function parseRanges(text) {
  const parts = String(text || '').split(',').map((p) => p.trim()).filter(Boolean);
  const out = [];
  for (const part of parts) {
    const m = RANGE.exec(part);
    if (!m) return null;
    out.push([`${m[1].padStart(2, '0')}:${m[2]}`, `${m[3].padStart(2, '0')}:${m[4]}`]);
  }
  return out;
}
export const joinRanges = (ranges) => ranges.map(([a, b]) => `${a}-${b}`).join(',');
const minutes = (t) => { const [h, m] = t.split(':').map(Number); return h * 60 + m; };

/** Why a list of ranges is not valid, or null. */
export function rangeProblem(ranges) {
  for (const [a, b] of ranges) {
    if (!/^\d{2}:\d{2}$/.test(a) || !/^\d{2}:\d{2}$/.test(b)) return gettext('Times are HH:MM.');
    if (minutes(a) >= minutes(b) || minutes(b) > 1440 || minutes(a) > 1439) return gettext('Each range must end after it starts, and by 24:00.');
  }
  return null;
}

/** The attribute names this editor owns in ``values``: the weekdays, and date rules that are plain dates with readable ranges. */
export function periodKeys(values) {
  const keys = DAYS().map(([id]) => id);
  Object.keys(values).forEach((k) => { if (ISO.test(k) && parseRanges(values[k]) !== null) keys.push(k); });
  return keys;
}

function Day({id, label, value, set}) {
  const ranges = parseRanges(value);
  if (ranges === null) return <div>{label}: {value} ({gettext('not readable as ranges; edit it under Other attributes')})</div>;
  const update = (next) => set(id, joinRanges(next));
  const problem = rangeProblem(ranges);
  return (
    <Box role="group" aria-label={label} sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
      <span style={{minWidth: 90}}>{label}</span>
      {ranges.map(([a, b], i) => (
        <span key={i}>
          <TextField aria-label={`${label} ${gettext('from')} ${i + 1}`} value={a} onChange={(e) => update(ranges.map((r, j) => (j === i ? [e.target.value, r[1]] : r)))} />
          {'–'}
          <TextField aria-label={`${label} ${gettext('to')} ${i + 1}`} value={b} onChange={(e) => update(ranges.map((r, j) => (j === i ? [r[0], e.target.value] : r)))} />
          <Button aria-label={`${gettext('Remove range')} ${label} ${i + 1}`} onClick={() => update(ranges.filter((_, j) => j !== i))}>{gettext('Remove')}</Button>
        </span>))}
      <Button aria-label={`${gettext('Add range')} ${label}`} onClick={() => update([...ranges, ['09:00', '17:00']])}>{gettext('Add range')}</Button>
      <Button aria-label={`${gettext('All day')} ${label}`} onClick={() => update([['00:00', '24:00']])}>{gettext('All day')}</Button>
      {problem ? <span role="alert">{problem}</span> : null}
    </Box>
  );
}
Day.propTypes = {id: PropTypes.string.isRequired, label: PropTypes.string.isRequired, value: PropTypes.string, set: PropTypes.func.isRequired};

export default function TimePeriodFields({values, set, setValues}) {
  const dates = Object.keys(values).filter((k) => ISO.test(k) && parseRanges(values[k]) !== null).sort();
  return (
    <Box data-testid="health-period-fields" sx={{display: 'flex', flexDirection: 'column', gap: 1}}>
      <h4 style={{margin: '8px 0 0'}}>{gettext('Weekly ranges')}</h4>
      {DAYS().map(([id, label]) => <Day key={id} id={id} label={label} value={values[id] || ''} set={set} />)}
      <Box sx={{display: 'flex', gap: 1}}>
        <Button onClick={() => { const next = {...values}; DAYS().forEach(([id]) => { next[id] = '00:00-24:00'; }); setValues(next); }}>{gettext('Every day, all day')}</Button>
        <Button onClick={() => { const next = {...values}; DAYS().slice(0, 5).forEach(([id]) => { next[id] = '09:00-17:00'; }); DAYS().slice(5).forEach(([id]) => { next[id] = ''; }); setValues(next); }}>{gettext('Weekdays 09:00 to 17:00')}</Button>
      </Box>
      <h4 style={{margin: '8px 0 0'}}>{gettext('Dates that differ')}</h4>
      {dates.length === 0 ? <div>{gettext('None. A date written as YYYY-MM-DD replaces the weekly ranges on that day.')}</div> : dates.map((d) => (
        <Box key={d} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
          <Day id={d} label={d} value={values[d]} set={set} />
          <Button aria-label={`${gettext('Remove date')} ${d}`} onClick={() => { const next = {...values}; delete next[d]; setValues(next); }}>{gettext('Remove date')}</Button>
        </Box>))}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
        <TextField label={gettext('Add a date (YYYY-MM-DD)')} value={values.__newDate || ''} onChange={(e) => set('__newDate', e.target.value)} />
        <Button disabled={!ISO.test(values.__newDate || '')} onClick={() => { const next = {...values, [values.__newDate]: '00:00-24:00'}; delete next.__newDate; setValues(next); }}>{gettext('Add date')}</Button>
      </Box>
    </Box>
  );
}
TimePeriodFields.propTypes = {values: PropTypes.object.isRequired, set: PropTypes.func.isRequired, setValues: PropTypes.func.isRequired};
