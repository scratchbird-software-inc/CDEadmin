/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The Engine surface (docs/HEALTH_REPORTER.md 5.6, HR-NAG-VIEW-06): process and performance information, the scheduling queue, every comment and every downtime.
// "Running" means the engine took in a check result in the last two minutes; the queue is the expected next check worked out from each last check and its interval.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {healthError} from './healthClient';
import {healthSelection} from './healthSelection';

const when = (t) => (t ? new Date(t * 1000).toLocaleString() : gettext('never'));
const SECTIONS = () => [['process', gettext('Process')], ['queue', gettext('Scheduling queue')], ['comments', gettext('Comments')], ['downtime', gettext('Downtime')]];

export default function EnginePanel({client}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [section, setSection] = useState('process');
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => {
    let live = true;
    client.engine().then((a) => { if (live) { setData(a); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [client, tick]);
  if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
  if (!data) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  const fail = (e) => setError(healthError(e).message);
  return (
    <Box data-testid="health-engine" sx={{padding: 2}}>
      <Box role="tablist" aria-label={gettext('Engine')} sx={{display: 'flex', gap: 1, paddingBottom: 1}}>
        {SECTIONS().map(([id, label]) => <Button key={id} role="tab" aria-selected={section === id} intent={section === id ? 'primary' : 'neutral'} onClick={() => setSection(id)}>{label}</Button>)}
        <Button onClick={reload}>{gettext('Refresh')}</Button>
      </Box>
      {section === 'process' ? (
        <table aria-label={gettext('Process')} style={{borderCollapse: 'collapse'}}><tbody>
          <tr><td>{gettext('Engine')}</td><td>{data.running ? gettext('Running') : gettext('Not seen running')}</td></tr>
          <tr><td>{gettext('Latest result')}</td><td>{when(data.latest_result)}</td></tr>
          <tr><td>{gettext('Results in the last')} {data.recent_seconds / 60} {gettext('minutes')}</td><td>{data.results_recent} ({data.rate_per_minute} {gettext('a minute')})</td></tr>
          <tr><td>{gettext('Hosts and services')}</td><td>{data.checks}</td></tr>
          <tr><td>{gettext('Checked at least once')}</td><td>{data.checked}</td></tr>
          <tr><td>{gettext('Never checked')}</td><td>{data.never_checked}</td></tr>
          <tr><td>{gettext('Checks switched off')}</td><td>{data.checks_off}</td></tr>
          <tr><td>{gettext('Overdue')}</td><td>{data.overdue}</td></tr>
        </tbody></table>) : null}
      {section === 'queue' ? (
        <>
          <p style={{margin: '0 0 8px'}}>{gettext('The expected next check of each object, worked out from its last check and its interval; the engine keeps its own queue in memory. Never-checked objects come first.')}
            {data.queue_total > data.queue.length ? ` ${gettext('Showing the first')} ${data.queue.length} ${gettext('of')} ${data.queue_total}.` : ''}</p>
          <table aria-label={gettext('Scheduling queue')} style={{borderCollapse: 'collapse', width: '100%'}}>
            <thead><tr>{[gettext('Object'), gettext('Command'), gettext('Last check'), gettext('Expected next'), gettext('Every (s)'), ''].map((h) => <th key={h} scope="col" style={{textAlign: 'left'}}>{h}</th>)}</tr></thead>
            <tbody>{data.queue.map((q) => (
              <tr key={q.key}><td>{q.key}</td><td>{q.command}</td><td>{when(q.last_check)}</td><td>{q.due === null ? gettext('now') : when(q.due)}</td><td>{q.interval}{q.soft ? ` (${gettext('retrying')})` : ''}</td>
                <td>{q.overdue ? gettext('Overdue') : ''}</td></tr>))}</tbody>
          </table>
        </>) : null}
      {section === 'comments' ? (data.comments.length === 0 ? <div>{gettext('No comments.')}</div> : (
        <table aria-label={gettext('Comments')} style={{borderCollapse: 'collapse', width: '100%'}}><tbody>
          {data.comments.map((c) => (
            <tr key={c.id}><td>{when(c.at)}</td><td><Button aria-label={`${gettext('Show')} ${c.key}`} onClick={() => healthSelection.set({view: 'problems', key: c.key})}>{c.key}</Button></td><td>{c.author}</td><td>{c.text}</td>
              <td>{data.can_comment ? <Button aria-label={`${gettext('Delete comment')} ${c.id}`} onClick={() => client.deleteComment(c.id).then(reload).catch(fail)}>{gettext('Delete')}</Button> : null}</td></tr>))}
        </tbody></table>)) : null}
      {section === 'downtime' ? (data.downtimes.length === 0 ? <div>{gettext('No downtime is scheduled.')}</div> : (
        <table aria-label={gettext('Downtime')} style={{borderCollapse: 'collapse', width: '100%'}}><tbody>
          {data.downtimes.map((d) => (
            <tr key={d.id}><td>{d.key}</td><td>{when(d.start)}</td><td>{when(d.end)}</td><td>{d.in_force ? gettext('In force') : gettext('Scheduled')}{d.children ? `, ${gettext('with child hosts')}` : ''}</td><td>{d.author}</td><td>{d.comment}</td>
              <td>{data.can_downtime ? <Button aria-label={`${gettext('Cancel downtime')} ${d.id}`} onClick={() => client.cancelDowntime(d.id).then(reload).catch(fail)}>{gettext('Cancel')}</Button> : null}</td></tr>))}
        </tbody></table>)) : null}
    </Box>
  );
}
EnginePanel.propTypes = {client: PropTypes.object.isRequired};
