/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Health Reporter Status surface (docs/HEALTH_REPORTER.md 5.6, HR-NAG-VIEW-01 to 05): the tactical overview, the problem, host and service lists, the group view and
// the outages, with the detail of the host or service chosen. It shows what the engine has kept; acknowledging, downtime, comments, switches and configuration are in the Control and Configure views. Unknown and not-yet-checked objects are never shown as good.

import {useCallback, useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {useProjectShell} from '../../shell/ProjectShell';
import {useModuleChrome} from '../shared/useModuleChrome';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {HealthReporterHome} from '../../shell/home/ModuleHomes';
import {CommandBinder, healthCommands, useHealthCommands} from './healthCommands';
import {buildHealthMenus, buildHealthTiB} from './healthTib';
import {HealthClient, healthError} from './healthClient';
import {healthSelection, useHealthSelection} from './healthSelection';
import ImportPanel from './ImportPanel';
import HandlePanel from './HandlePanel';
import AttachmentsPanel from '../../attachments/AttachmentsPanel';
import ConfigurePanel from './ConfigurePanel';
import NotificationsPanel from './NotificationsPanel';
import SettingsPanel from './SettingsPanel';
import ControlPanel from './ControlPanel';
import EnginePanel from './EnginePanel';
import ReportsPanel from './ReportsPanel';
import HierarchyPanel from './HierarchyPanel';

const WORDS = {UP: gettext('Up'), DOWN: gettext('Down'), UNREACHABLE: gettext('Unreachable'), OK: gettext('OK'), WARNING: gettext('Warning'), CRITICAL: gettext('Critical'),
  UNKNOWN: gettext('Unknown'), PENDING: gettext('Not yet checked')};
const COLOURS = {UP: 'success.main', OK: 'success.main', DOWN: 'error.main', CRITICAL: 'error.main', UNREACHABLE: 'warning.main', WARNING: 'warning.main', UNKNOWN: 'text.secondary', PENDING: 'text.secondary'};

export function StateBadge({state, type}) {
  return (
    <Box component="span" data-state={state} sx={{color: COLOURS[state] || 'text.secondary', fontWeight: 600}}>
      {WORDS[state] || state}{type === 'SOFT' ? ` (${gettext('soft')})` : ''}
    </Box>
  );
}
StateBadge.propTypes = {state: PropTypes.string.isRequired, type: PropTypes.string};

export function since(seconds) {
  if (seconds === null || seconds === undefined) return '';
  if (seconds < 90) return `${seconds} s`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} min`;
  if (seconds < 129600) return `${Math.round(seconds / 3600)} h`;
  return `${Math.round(seconds / 86400)} d`;
}

function Tactical({data}) {
  const t = data.tactical;
  const block = (title, counts, names) => (
    <Box component="section" aria-label={title} sx={{minWidth: 220}}>
      <h3 style={{margin: '0 0 4px'}}>{title}</h3>
      <table style={{borderCollapse: 'collapse'}}><tbody>
        {names.map((name) => <tr key={name}><th scope="row" style={{textAlign: 'left', paddingRight: 16}}><StateBadge state={name} /></th><td>{counts[name] || 0}</td></tr>)}
      </tbody></table>
    </Box>);
  return (
    <Stack sx={{gap: 2, padding: 2}} data-testid="health-tactical">
      <Box sx={{display: 'flex', gap: 4, flexWrap: 'wrap'}}>
        {block(gettext('Hosts'), t.hosts, ['UP', 'DOWN', 'UNREACHABLE', 'PENDING'])}
        {block(gettext('Services'), t.services, ['OK', 'WARNING', 'CRITICAL', 'UNKNOWN', 'PENDING'])}
      </Box>
      <p style={{margin: 0}}>
        {gettext('Unhandled problems')}: {t.unhandled_hosts} {gettext('hosts')}, {t.unhandled_services} {gettext('services')}. {gettext('Flapping')}: {t.flapping}. {gettext('Waiting for a fresh result')}: {t.stale}. {gettext('Still being re-checked (soft)')}: {t.soft}.
      </p>
      <p style={{margin: 0}}>{gettext('Handled (acknowledged or in downtime)')}: {t.handled}.</p>
    </Stack>
  );
}
Tactical.propTypes = {data: PropTypes.object.isRequired};

function ObjectTable({rows, selectedKey, onPick, withHost}) {
  if (!rows.length) return <Box sx={{padding: 2}}>{gettext('Nothing matches.')}</Box>;
  return (
    <table aria-label={gettext('Hosts and services')} style={{borderCollapse: 'collapse', width: '100%'}}>
      <thead><tr>
        <th scope="col" style={{textAlign: 'left'}}>{gettext('State')}</th><th scope="col" style={{textAlign: 'left'}}>{withHost ? gettext('Host') : gettext('Name')}</th>
        <th scope="col" style={{textAlign: 'left'}}>{gettext('Service')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('For')}</th>
        <th scope="col" style={{textAlign: 'left'}}>{gettext('Attempt')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Output')}</th><th scope="col" /></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.key} aria-selected={selectedKey === row.key} style={selectedKey === row.key ? {outline: '2px solid'} : undefined}>
            <td><StateBadge state={row.state} type={row.state_type} />{row.flapping ? ` ${gettext('flapping')}` : ''}{row.stale ? ` ${gettext('stale')}` : ''}{row.acknowledged ? ` ${gettext('acknowledged')}` : ''}{row.switches && Object.keys(row.switches).length ? ` ${gettext('has own switches')}` : ''}{row.in_downtime ? ` ${gettext('in downtime')}` : ''}{row.comments ? ` (${row.comments} ${gettext('comments')})` : ''}</td>
            <td>{row.host}</td><td>{row.kind === 'service' ? row.description : ''}</td><td>{since(row.duration)}</td>
            <td>{row.attempt}/{row.max_attempts}</td><td>{row.note && !row.output ? row.note : row.output}</td>
            <td><Button aria-label={`${gettext('Show')} ${row.key}`} onClick={() => onPick(row.key)}>{gettext('Show')}</Button></td>
          </tr>))}
      </tbody>
    </table>);
}
ObjectTable.propTypes = {rows: PropTypes.array.isRequired, selectedKey: PropTypes.string, onPick: PropTypes.func.isRequired, withHost: PropTypes.bool};

function Groups({data}) {
  if (!data.groups.length) return <Box sx={{padding: 2}}>{gettext('No host group or service group is defined.')}</Box>;
  return (
    <table aria-label={gettext('Groups')} style={{borderCollapse: 'collapse', width: '100%'}}>
      <thead><tr><th scope="col" style={{textAlign: 'left'}}>{gettext('Group')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Kind')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Members')}</th>
        <th scope="col" style={{textAlign: 'left'}}>{gettext('Worst state')}</th></tr></thead>
      <tbody>{data.groups.map((g) => (
        <tr key={`${g.kind}:${g.name}`}><td>{g.name}</td><td>{g.kind === 'host' ? gettext('Host group') : gettext('Service group')}</td><td>{g.members}</td><td><StateBadge state={g.worst} /></td></tr>))}</tbody>
    </table>);
}
Groups.propTypes = {data: PropTypes.object.isRequired};

function Outages({data}) {
  if (!data.outages.length) return <Box sx={{padding: 2}}>{gettext('No host is down with hosts hidden behind it.')}</Box>;
  return (
    <table aria-label={gettext('Outages')} style={{borderCollapse: 'collapse', width: '100%'}}>
      <thead><tr><th scope="col" style={{textAlign: 'left'}}>{gettext('Host that is down')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Hosts it hides')}</th></tr></thead>
      <tbody>{data.outages.map((o) => <tr key={o.host}><td>{o.host}</td><td>{o.hidden.join(', ')}</td></tr>)}</tbody>
    </table>);
}
Outages.propTypes = {data: PropTypes.object.isRequired};

function Detail({client, objectKey, action, changes, onClose}) {
  const [answer, setAnswer] = useState(null);
  const [error, setError] = useState(null);
  const [local, setLocal] = useState(0);
  useEffect(() => {
    let live = true;
    setAnswer(null); setError(null);
    client.detail(objectKey).then((a) => { if (live) setAnswer(a); }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [client, objectKey, changes, local]);
  const refresh = () => { setLocal((n) => n + 1); healthSelection.changed(); };
  const undo = (work) => work().then(refresh).catch((e) => setError(healthError(e).message));
  if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
  if (!answer) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  const {row, check} = answer;
  const when = (stamp) => (stamp ? new Date(stamp * 1000).toLocaleString() : '');
  return (
    <Box component="section" aria-label={gettext('Detail')} data-testid="health-detail" sx={{padding: 2, borderTop: '1px solid', borderColor: 'divider'}}>
      <Stack sx={{gap: 1}}>
        <Box sx={{display: 'flex', gap: 2, alignItems: 'baseline'}}>
          <h3 style={{margin: 0}}>{row.kind === 'host' ? row.host : `${row.host} / ${row.description}`}</h3><StateBadge state={row.state} type={row.state_type} />
          <Button onClick={onClose}>{gettext('Close')}</Button>
        </Box>
        <div>{row.output || row.note || gettext('No output yet.')}</div>
        {answer.acknowledgement ? (
          <div>{gettext('Acknowledged by')} {answer.acknowledgement.author}{answer.acknowledgement.sticky ? ` (${gettext('sticky')})` : ''}: {answer.acknowledgement.comment}{' '}
            <Button onClick={() => undo(() => client.removeAcknowledgement(row.key))}>{gettext('Remove acknowledgement')}</Button></div>) : null}
        {answer.downtimes.map((d) => (
          <div key={d.id}>{gettext('Downtime')} {when(d.start)} {gettext('to')} {when(d.end)}{d.children ? ` (${gettext('with child hosts')})` : ''} {d.comment}{' '}
            <Button aria-label={`${gettext('Cancel downtime')} ${d.id}`} onClick={() => undo(() => client.cancelDowntime(d.id))}>{gettext('Cancel downtime')}</Button></div>))}
        <HandlePanel client={client} row={row} action={action} onDone={refresh} onPick={(a) => healthSelection.set({action: a})} />
        <AttachmentsPanel ownerKind={`hr.${row.kind}`} ownerId={row.key} open={action === 'photo' ? 'file' : action === 'document' ? 'file' : null} />
        {answer.comments.length ? (
          <table aria-label={gettext('Comments')} style={{borderCollapse: 'collapse'}}><tbody>
            {answer.comments.map((c) => <tr key={c.id}><td>{when(c.at)}</td><td>{c.author}</td><td>{c.text}</td>
              <td><Button aria-label={`${gettext('Delete comment')} ${c.id}`} onClick={() => undo(() => client.deleteComment(c.id))}>{gettext('Delete')}</Button></td></tr>)}
          </tbody></table>) : null}
        <div>{gettext('Checked with')} <code>{check.command}</code> {gettext('every')} {check.interval_minutes} {gettext('minutes')}; {gettext('retry every')} {check.retry_minutes}; {gettext('hard state after')} {check.max_attempts} {gettext('attempts')}. {gettext('Defined in')} {check.defined_in}.</div>
        <h4 style={{margin: '8px 0 0'}}>{gettext('Recent results')}</h4>
        {answer.results.length ? (
          <table aria-label={gettext('Recent results')} style={{borderCollapse: 'collapse'}}><tbody>
            {answer.results.map((r, i) => <tr key={i}><td>{when(r.at)}</td><td><StateBadge state={r.state || 'UNKNOWN'} type={r.state_type} /></td><td>{r.output}</td></tr>)}
          </tbody></table>) : <div>{gettext('No results kept yet.')}</div>}
        <h4 style={{margin: '8px 0 0'}}>{gettext('State changes')}</h4>
        {answer.events.length ? (
          <table aria-label={gettext('State changes')} style={{borderCollapse: 'collapse'}}><tbody>
            {answer.events.map((e, i) => <tr key={i}><td>{when(e.at)}</td><td>{e.kind}</td><td>{e.detail}</td></tr>)}
          </tbody></table>) : <div>{gettext('None kept yet.')}</div>}
      </Stack>
    </Box>
  );
}
Detail.propTypes = {client: PropTypes.object.isRequired, objectKey: PropTypes.string.isRequired, action: PropTypes.string, changes: PropTypes.number, onClose: PropTypes.func.isRequired};

export function filterRows(rows, selection) {
  const needle = (selection.search || '').trim().toLowerCase();
  return rows.filter((r) => (!selection.unhandled || r.unhandled) && (!selection.soft || (r.problem && r.state_type === 'SOFT'))
    && (!needle || `${r.host} ${r.description} ${r.output}`.toLowerCase().includes(needle)));
}

export default function HealthReporterSurface({client}) {
  const selection = useHealthSelection();
  const health = useMemo(() => client || new HealthClient(), [client]);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    let live = true;
    health.status().then((a) => { if (live) { setData(a); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [health, selection.changes]);

  const shell = useProjectShell();
  const available = useHealthCommands();
  const handlers = {
    home: () => healthSelection.set({view: 'home', key: null}), view: (id) => healthSelection.set({view: id, key: null}), refresh: () => healthSelection.changed(),
    toggleUnhandled: () => healthSelection.set({unhandled: !healthSelection.get().unhandled}), toggleSoft: () => healthSelection.set({soft: !healthSelection.get().soft}),
    toggleLeftDrawer: () => shell?.toggleLeftDrawer?.(), run: (name) => healthCommands.run(name),
  };
  useModuleChrome({
    prefix: 'health', handlers, available, stateKey: `${selection.view}|${selection.key}`, status: `${gettext('Health Reporter')} · ${selection.view}`,
    build: ({pfx, available: set, handlers: proxy}) => {
      const {actions, ribbonTabs, ids} = buildHealthTiB({pfx, state: {view: selection.view, key: selection.key}, available: set, handlers: proxy});
      return {actions, ribbonTabs, menus: buildHealthMenus(pfx, ids, set)};
    },
  });
  const pick = useCallback((key) => healthSelection.set({key}), []);
  const chosen = selection.key && data ? [...data.hosts, ...data.services].find((r) => r.key === selection.key) : null;
  const surfaceCommands = {
    'health.detail': selection.key ? () => healthSelection.set({key: selection.key}) : null,
    'health.ack': chosen && chosen.problem ? () => healthSelection.set({action: 'ack'}) : null,
    'health.comment': chosen ? () => healthSelection.set({action: 'comment'}) : null,
    'health.downtime': chosen ? () => healthSelection.set({action: 'downtime'}) : null,
    'health.photo': chosen ? () => healthSelection.set({action: 'photo'}) : null,
    'health.document': chosen ? () => healthSelection.set({action: 'document'}) : null,
    'health.check': chosen ? () => health.checkNow([chosen.key]).then(() => healthSelection.changed()).catch((e) => setError(healthError(e).message)) : null,
  };

  const view = selection.view;
  const body = () => {
    if (view === 'home') return <HealthReporterHome />;
    if (view === 'import') return <ImportPanel client={health} />;
    if (view === 'containment') return <HierarchyPanel client={health} />;
    if (view === 'reports') return <ReportsPanel client={health} />;
    if (view === 'engine') return <EnginePanel client={health} />;
    if (view === 'control') return <ControlPanel client={health} />;
    if (view === 'settings') return <SettingsPanel client={health} />;
    if (view === 'notifications') return <NotificationsPanel client={health} changes={selection.changes} />;
    if (view === 'configure') return <ConfigurePanel client={health} selection={selection} />;
    if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
    if (!data) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
    if (!data.configured) return <Box sx={{padding: 2}} role="status">{gettext('Nothing is monitored yet. Import a Nagios configuration from Import and export.')}</Box>;
    if (view === 'tactical') return <Tactical data={data} />;
    if (view === 'groups') return <Groups data={data} />;
    if (view === 'outages') return <Outages data={data} />;
    const all = [...data.hosts, ...data.services];
    const rows = view === 'hosts' ? data.hosts : view === 'services' ? data.services : all.filter((r) => r.problem);
    return <ObjectTable rows={filterRows(rows, selection)} selectedKey={selection.key} onPick={pick} withHost={view !== 'hosts'} />;
  };
  const listView = ['problems', 'hosts', 'services'].includes(view);
  return (
    <Box data-testid="health-surface">
      <CommandBinder commands={surfaceCommands} />
      {listView ? (
        <Box sx={{padding: 1, display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          <TextField label={gettext('Find')} value={selection.search} onChange={(event) => healthSelection.set({search: event.target.value})} />
          {selection.unhandled ? <span>{gettext('Showing unhandled problems only')}</span> : null}{selection.soft ? <span>{gettext('Showing soft states only')}</span> : null}
        </Box>) : null}
      {body()}
      {listView && selection.key ? <Detail client={health} objectKey={selection.key} action={selection.action} changes={selection.changes} onClose={() => healthSelection.set({key: null, action: null})} /> : null}
    </Box>
  );
}

HealthReporterSurface.propTypes = {client: PropTypes.object};
