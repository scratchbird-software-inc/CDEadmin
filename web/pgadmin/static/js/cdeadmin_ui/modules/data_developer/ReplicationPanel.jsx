/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Replication history (docs/DATA_DEVELOPER.md DD-REP, DD-D20): read one connected server, keep what it reports over time, show the events that differ from the last reading, the conflicts the
// engine reports and a failover plan. Observing happens when you ask: nothing watches in the background yet. The plan is shown, never run.

import {useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import UnattendedSchedule from './UnattendedSchedule';

const why = (error) => error?.response?.data?.errormsg || error?.message || gettext('The request failed.');
const when = (t) => new Date(t * 1000).toISOString().replace('T', ' ').slice(0, 19);
const LEVEL = {critical: gettext('Needs attention'), warning: gettext('Warning'), info: gettext('Information')};

export default function ReplicationPanel({client, connections = []}) {
  const [connection, setConnection] = useState('');
  const chosen = useMemo(() => connections.find((c) => String(c.id) === connection) || null, [connections, connection]);
  const side = chosen ? {sid: chosen.serverId, database_target_id: chosen.databaseTargetId || null, label: chosen.label || chosen.name || ''} : null;
  const [seen, setSeen] = useState(null);
  const [history, setHistory] = useState(null);
  const [plan, setPlan] = useState(null);
  const [limit, setLimit] = useState('60');
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const act = async (work) => { setBusy(true); setProblem(''); try { await work(); } catch (e) { setProblem(why(e)); } finally { setBusy(false); } };
  const d = seen?.discovery;
  return (
    <Box data-testid="replication-panel" role="group" aria-label={gettext('Replication history')} sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}}>
      <p style={{margin: 0}}>{gettext('Read what a connected server says about its replication, keep it, and see what changed since the last reading. Studio reads when you ask; nothing watches in the background yet, so a gap in the history is a gap in reading, not proof that nothing happened. A failover plan lists checks and steps and is never run by Studio.')}</p>
      {problem ? <div role="alert">{problem}</div> : null}
      <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
        <Select label={gettext('Server')} value={connection} options={[{value: '', label: connections.length ? gettext('Choose a connected server') : gettext('No database is connected')}, ...connections.map((c) => ({value: String(c.id), label: c.label || c.name || String(c.id)}))]}
          onChange={(v) => { setConnection(v); setSeen(null); setHistory(null); setPlan(null); }} />
        <TextField label={gettext('Lag limit in seconds')} value={limit} onChange={(e) => setLimit(e.target.value)} />
        <Button intent="primary" disabled={!side || busy} onClick={() => act(async () => { setSeen(await client.observe(side, Number(limit))); setHistory(await client.history(side)); setPlan(null); })}>{gettext('Read it now')}</Button>
        <Button disabled={!side || busy} onClick={() => act(async () => setHistory(await client.history(side)))}>{gettext('Show the history')}</Button>
        <Button disabled={!side || busy} onClick={() => act(async () => setPlan(await client.plan(side)))}>{gettext('Plan promoting this server')}</Button>
      </Box>
      {d ? (
        <section aria-label={gettext('Now')}>
          <h4 style={{margin: '4px 0'}}>{gettext('Now')}</h4>
          {d.supportState === 'unsupported' ? <div>{d.limitations.join(' ')}</div> : (
            <>
              <div>{`${d.participants.length ? `${gettext('Role')}: ${seen.summary.role}. ` : ''}${gettext('Position')}: ${seen.summary.position || gettext('not reported')}.`}</div>
              <ul aria-label={gettext('Links')}>{d.links.map((l) => <li key={l.id}>{`${l.name}: ${l.nativeState} (${l.health.overall})${l.errors.length ? ` · ${l.errors.join('; ')}` : ''}`}</li>)}</ul>
              <ul aria-label={gettext('Lag')}>{d.lagSamples.map((s) => <li key={s.id}>{`${s.linkId}: ${s.value} ${s.unit}`}</li>)}</ul>
              {d.conflicts?.length ? <ul aria-label={gettext('Conflicts the engine reports')}>{d.conflicts.map((c, i) => <li key={i}>{`${c.source}: ${c.kind} × ${c.count}. ${c.detail}`}</li>)}</ul> : <div>{gettext('The engine reports no conflicts.')}</div>}
              {d.warnings.map((w, i) => <div key={i}>{w}</div>)}
            </>)}
        </section>) : null}
      {seen?.events?.length ? <ul aria-label={gettext('New events')}>{seen.events.map((e, i) => <li key={i}>{`${LEVEL[e.level]}: ${e.detail}`}</li>)}</ul> : null}
      {history ? (
        <section aria-label={gettext('History')}>
          <h4 style={{margin: '4px 0'}}>{gettext('History')}</h4>
          {history.observations.length === 0 ? <div>{gettext('Nothing has been read yet.')}</div> : (
            <table><thead><tr><th>{gettext('Read at')}</th><th>{gettext('Role')}</th><th>{gettext('Links')}</th><th>{gettext('Lag')}</th><th>{gettext('Conflicts')}</th></tr></thead>
              <tbody>{history.observations.slice(0, 20).map((o, i) => <tr key={i}><td>{when(o.observed_at)}</td><td>{o.role}</td><td>{o.links.map((l) => l.health).join(', ')}</td><td>{o.lag.map((l) => `${l.value} ${l.unit}`).join(', ')}</td><td>{o.conflicts}</td></tr>)}</tbody></table>)}
          {history.events.length ? <ul aria-label={gettext('Events')}>{history.events.map((e, i) => <li key={i}>{`${when(e.observed_at)} · ${LEVEL[e.level]}: ${e.detail}`}</li>)}</ul> : null}
        </section>) : null}
      {plan ? (
        <section aria-label={gettext('Failover plan')}>
          <h4 style={{margin: '4px 0'}}>{gettext('Failover plan (not run)')}</h4>
          <p style={{margin: 0}}>{plan.note}</p>
          <ul aria-label={gettext('Checks')}>{plan.checks.map((c, i) => <li key={i}>{`${c.check}: ${c.state} (${c.detail})`}</li>)}</ul>
          <ul aria-label={gettext('Risks')}>{plan.risks.map((r, i) => <li key={i}>{r}</li>)}</ul>
          <ol aria-label={gettext('Steps')}>{plan.steps.map((s) => <li key={s.n}>{`${s.where}: ${s.what}`}{s.sql ? <pre>{s.sql}</pre> : null}</li>)}</ol>
        </section>) : null}
      {side && client.scheduleGet ? (side.database_target_id
        ? <div>{gettext('A scheduled observation is of a server: choose the server connection, not a database inside it, to schedule it.')}</div>
        : <UnattendedSchedule client={client} id={String(side.sid)} name={side.label} noun="server observation" />) : null}
    </Box>
  );
}

ReplicationPanel.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array};
