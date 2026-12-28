/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Reports (docs/HEALTH_REPORTER.md 5.7, HR-NAG-REP-01, 04, 06): availability, alert history, alert summary and the event log over a period. Availability is worked out from
// hard state changes; time before anything is known is "undetermined", never counted as up; scheduled downtime is kept apart. The charts and dashboards of these reports are
// Analytics displays (HR-D12) and are not built here.

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Select} from '../../primitives/Choice';
import {Box} from '../../primitives/Layout';
import {healthError} from './healthClient';
import {healthSelection} from './healthSelection';

const PERIODS = () => [['86400', gettext('Last 24 hours')], ['604800', gettext('Last 7 days')], ['2592000', gettext('Last 30 days')]];
const TABS = () => [['availability', gettext('Availability')], ['alerts', gettext('Alert history')], ['summary', gettext('Alert summary')], ['events', gettext('Event log')]];
const when = (t) => new Date(t * 1000).toLocaleString();
const span = (s) => { const m = Math.round(s / 60); return m >= 1440 ? `${Math.floor(m / 1440)}d ${Math.floor((m % 1440) / 60)}h` : m >= 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${m}m`; };

function Link({objectKey}) {
  return <Button aria-label={`${gettext('Show')} ${objectKey}`} onClick={() => healthSelection.set({view: 'problems', key: objectKey})}>{objectKey}</Button>;
}
Link.propTypes = {objectKey: PropTypes.string.isRequired};

export default function ReportsPanel({client}) {
  const [tab, setTab] = useState('availability');
  const [seconds, setSeconds] = useState('86400');
  const [type, setType] = useState('');
  const [place, setPlace] = useState('');
  const [places, setPlaces] = useState([]);
  useEffect(() => {
    const flat = (nodes, prefix = '') => nodes.flatMap((n) => [{value: n.id, label: prefix + n.name}, ...flat(n.children, `${prefix}${n.name} / `)]);
    Promise.resolve(client.hierarchy ? client.hierarchy() : null).then((h) => setPlaces(h ? flat(h.places) : [])).catch(() => setPlaces([]));
  }, [client]);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    let live = true;
    const end = Math.floor(Date.now() / 1000);
    const start = end - Number(seconds);
    setData(null);
    const ask = tab === 'availability' ? client.availabilityReport(start, end, type, place) : tab === 'events' ? client.eventReport(start, end, null, place) : client.alertReport(start, end, place);
    ask.then((a) => { if (live) { setData({tab, ...a}); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [client, tab, seconds, type, place]);
  const header = (cols) => <thead><tr>{cols.map((h) => <th key={h} scope="col" style={{textAlign: 'left'}}>{h}</th>)}</tr></thead>;
  const fresh = data && data.tab === tab ? data : null;
  let body = <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  if (error) body = <div role="alert" style={{padding: 8}}>{error}</div>;
  else if (fresh && tab === 'availability') {
    body = fresh.rows.length === 0 ? <div>{gettext('Nothing is configured to report on.')}</div> : (
      <table aria-label={gettext('Availability')} style={{borderCollapse: 'collapse', width: '100%'}}>
        {header([gettext('Object'), gettext('Available'), gettext('Time in each state'), gettext('Scheduled downtime'), gettext('Undetermined')])}
        <tbody>{fresh.rows.map((r) => (
          <tr key={r.key}><td><Link objectKey={r.key} /></td><td>{r.available === null ? gettext('unknown') : `${r.available}%`}</td>
            <td>{Object.entries(r.seconds).map(([s, v]) => `${s} ${span(v)}`).join(', ') || '-'}</td><td>{span(r.downtime)}</td><td>{span(r.undetermined)}</td></tr>))}</tbody>
      </table>);
  } else if (fresh && tab === 'alerts') {
    body = fresh.items.length === 0 ? <div>{gettext('No state change in this period.')}</div> : (
      <>{fresh.total > fresh.items.length ? <p>{gettext('Showing the newest')} {fresh.items.length} {gettext('of')} {fresh.total}.</p> : null}
        <table aria-label={gettext('Alert history')} style={{borderCollapse: 'collapse', width: '100%'}}>
          {header([gettext('When'), gettext('Object'), gettext('Change'), gettext('Detail')])}
          <tbody>{fresh.items.map((i, n) => <tr key={n}><td>{when(i.at)}</td><td><Link objectKey={i.key} /></td><td>{i.state || i.kind}</td><td>{i.detail}</td></tr>)}</tbody>
        </table></>);
  } else if (fresh && tab === 'summary') {
    const s = fresh.summary;
    body = s.total === 0 ? <div>{gettext('No alert in this period.')}</div> : (
      <><p>{s.total} {gettext('alerts')}: {Object.entries(s.by_state).map(([k, v]) => `${k} ${v}`).join(', ')}</p>
        <table aria-label={gettext('Alert summary')} style={{borderCollapse: 'collapse'}}>{header([gettext('Object'), gettext('Alerts')])}
          <tbody>{s.top.map((t) => <tr key={t.key}><td><Link objectKey={t.key} /></td><td>{t.alerts}</td></tr>)}</tbody></table></>);
  } else if (fresh && tab === 'events') {
    body = fresh.items.length === 0 ? <div>{gettext('Nothing was recorded in this period.')}</div> : (
      <table aria-label={gettext('Event log')} style={{borderCollapse: 'collapse', width: '100%'}}>
        {header([gettext('When'), gettext('Object'), gettext('Kind'), gettext('Detail')])}
        <tbody>{fresh.items.map((i, n) => <tr key={n}><td>{when(i.at)}</td><td>{i.key}</td><td>{i.kind}</td><td>{i.detail}</td></tr>)}</tbody>
      </table>);
  }
  return (
    <Box data-testid="health-reports" sx={{padding: 2}}>
      <Box role="tablist" aria-label={gettext('Reports')} sx={{display: 'flex', gap: 1, flexWrap: 'wrap', paddingBottom: 1}}>
        {TABS().map(([id, label]) => <Button key={id} role="tab" aria-selected={tab === id} intent={tab === id ? 'primary' : 'neutral'} onClick={() => setTab(id)}>{label}</Button>)}
      </Box>
      <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap', paddingBottom: 1}}>
        {PERIODS().map(([id, label]) => <Button key={id} aria-pressed={seconds === id} intent={seconds === id ? 'primary' : 'neutral'} onClick={() => setSeconds(id)}>{label}</Button>)}
        {tab === 'availability' ? [['', gettext('Hosts and services')], ['host', gettext('Hosts')], ['service', gettext('Services')]].map(([id, label]) => (
          <Button key={id || 'all'} aria-pressed={type === id} intent={type === id ? 'primary' : 'neutral'} onClick={() => setType(id)}>{label}</Button>)) : null}
      </Box>
      {places.length ? <Select label={gettext('Place')} value={place} options={[{value: '', label: gettext('Whole estate')}, ...places]} onChange={(v) => setPlace(v)} /> : null}
      {tab === 'availability' ? <p style={{margin: '0 0 8px'}}>{gettext('Worked out from hard state changes. Time before anything is known is undetermined, not up. Scheduled downtime is shown apart and left out of the percentage.')}</p> : null}
      {body}
    </Box>
  );
}
ReportsPanel.propTypes = {client: PropTypes.object.isRequired};
