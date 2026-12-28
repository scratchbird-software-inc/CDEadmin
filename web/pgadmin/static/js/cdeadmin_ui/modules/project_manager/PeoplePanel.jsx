/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The people directory (docs/PROJECT_MANAGER.md PM-D17): people as project resources, teams and groups, the management tree, and the sources they come from (typed
// here, a file, or a table in a database read through a connection of yours, then an HR system the same way). A source is planned before it changes anything; a person
// no longer listed becomes inactive, never deleted. The host decides every rule (tools/tests/test_work_people.py).

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {workErrorMessage} from './workClient';
import {CommandBinder} from './pmCommands';

const KINDS = ['person', 'contractor', 'service'];
const TEAM_KINDS = ['team', 'group', 'department'];
const ROLES = ['member', 'deputy', 'lead'];
const MAP_FIELDS = [['external_id', 'Identifier'], ['display_name', 'Name'], ['email', 'Email'], ['title', 'Title'], ['manager', 'Manager (identifier)'], ['teams', 'Teams (; separated)'],
  ['status', 'Active flag'], ['capacity_hours', 'Hours a week']];
const BLANK_PERSON = {display_name: '', email: '', title: '', kind: 'person', capacity_hours: '40', manager_id: ''};
const BLANK_SOURCE = {name: '', kind: 'database', connection_ref: '', object_name: '', mapping: {}, full_sync: true};

function Tree({nodes, onPick}) {
  return (
    <ul style={{margin: 0, paddingLeft: 16}}>
      {nodes.map((n) => (
        <li key={n.id}>
          <button type="button" onClick={() => onPick?.(n)} aria-label={`${gettext('Open')} ${n.display_name || n.name}`}>{n.display_name || n.name}</button>
          {n.title ? ` · ${n.title}` : ''}{n.span ? ` · ${n.span} ${gettext('report(s)')}` : ''}{n.member_count != null ? ` · ${n.member_count} ${gettext('member(s)')}` : ''}
          {(n.reports || n.teams || []).length ? <Tree nodes={n.reports || n.teams} onPick={onPick} /> : null}
        </li>))}
    </ul>
  );
}
Tree.propTypes = {nodes: PropTypes.array.isRequired, onPick: PropTypes.func};

export default function PeoplePanel({client, onChanged}) {
  const [people, setPeople] = useState([]);
  const [tree, setTree] = useState([]);
  const [teams, setTeams] = useState({items: [], tree: []});
  const [sources, setSources] = useState([]);
  const [resources, setResources] = useState([]);
  const [chosen, setChosen] = useState(null);
  const [team, setTeam] = useState(null);
  const [form, setForm] = useState(BLANK_PERSON);
  const [teamForm, setTeamForm] = useState({name: '', kind: 'team'});
  const [member, setMember] = useState({person_id: '', role: 'member'});
  const [source, setSource] = useState(BLANK_SOURCE);
  const [plan, setPlan] = useState(null);
  const [query, setQuery] = useState('');
  const [problem, setProblem] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [p, t, ts, s, r] = await Promise.all([client.people({query}), client.managementTree({include_inactive: false}), client.teams(), client.peopleSources(), client.resources()]);
    setPeople(p); setTree(t); setTeams(ts); setSources(s); setResources(r);
  }, [client, query]);
  useEffect(() => { load().catch((e) => setProblem(workErrorMessage(e))); }, [load]);
  const perform = async (work, message = '') => {
    setBusy(true); setProblem(''); setNotice('');
    try { await work(); await load(); onChanged?.(); if (message) setNotice(message); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const openPerson = (id) => perform(async () => setChosen(await client.person(id)));
  const openTeam = (id) => perform(async () => setTeam(await client.team(id)));
  const addPerson = () => perform(async () => { const made = await client.addPerson(form); setForm(BLANK_PERSON); setChosen(await client.person(made.id)); }, gettext('Person added.'));
  const savePerson = (patch) => perform(async () => { await client.updatePerson(chosen.id, {version: chosen.version, ...patch}); setChosen(await client.person(chosen.id)); });
  const manager = (id) => perform(async () => { await client.setManager(chosen.id, id, chosen.version); setChosen(await client.person(chosen.id)); });
  const addTeam = () => perform(async () => { const made = await client.addTeam(teamForm); setTeamForm({name: '', kind: 'team'}); setTeam(await client.team(made.id)); }, gettext('Team added.'));
  const addMember = () => perform(async () => { await client.addMember(team.id, member.person_id, member.role); setMember({person_id: '', role: 'member'}); setTeam(await client.team(team.id)); });
  const dropMember = (personId) => perform(async () => { await client.removeMember(team.id, personId); setTeam(await client.team(team.id)); });
  const addSource = () => perform(async () => { await client.addPeopleSource(source); setSource(BLANK_SOURCE); }, gettext('Source added.'));
  const sync = (s, apply) => perform(async () => {
    const got = await client.syncPeopleSource(s.id, {apply});
    setPlan({source: s, ...got.plan, applied: got.applied});
  }, apply ? gettext('Applied.') : gettext('This is a plan: nothing has changed yet.'));
  const people_ = people.filter((p) => p.status === 'active');

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1.5, padding: 1}} data-testid="people-panel">
      <CommandBinder commands={{
        'people.add': !busy && form.display_name.trim() ? addPerson : null,
        'people.team': !busy && teamForm.name.trim() ? addTeam : null,
        'people.source': !busy && source.name.trim() ? addSource : null,
        'people.refresh': () => load().catch((e) => setProblem(workErrorMessage(e))),
      }} />
      {problem ? <div role="alert">{problem}</div> : null}
      {notice ? <div role="status">{notice}</div> : null}

      <section aria-label={gettext('People')}>
        <h3 style={{margin: 0}}>{gettext('People')}</h3>
        <TextField label={gettext('Find a person')} value={query} onChange={(e) => setQuery(e.target.value)} />
        <table style={{borderCollapse: 'collapse', width: '100%'}} aria-label={gettext('People')}>
          <thead><tr><th>{gettext('Name')}</th><th>{gettext('Title')}</th><th>{gettext('Kind')}</th><th>{gettext('Hours a week')}</th><th>{gettext('Open work')}</th><th>{gettext('Status')}</th></tr></thead>
          <tbody>
            {people.map((p) => {
              const load_ = resources.find((r) => r.id === p.id);
              return (
                <tr key={p.id}>
                  <td><button type="button" onClick={() => openPerson(p.id)} aria-label={`${gettext('Open')} ${p.display_name}`}>{p.display_name}</button></td>
                  <td>{p.title}</td><td>{p.kind}</td><td>{p.capacity_hours}</td>
                  <td>{load_ ? `${load_.open_items}${load_.overdue_items ? ` (${load_.overdue_items} ${gettext('overdue')})` : ''}` : ''}</td><td>{p.status}</td>
                </tr>);
            })}
            {people.length ? null : <tr><td colSpan={6}>{gettext('Nobody is in the directory yet. Add people here, or read them from a file or a database below.')}</td></tr>}
          </tbody>
        </table>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add a person')}>
          <TextField label={gettext('Name')} value={form.display_name} onChange={(e) => setForm({...form, display_name: e.target.value})} />
          <TextField label={gettext('Email')} value={form.email} onChange={(e) => setForm({...form, email: e.target.value})} />
          <TextField label={gettext('Title')} value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} />
          <Select label={gettext('Kind')} value={form.kind} options={KINDS.map((v) => ({value: v, label: v}))} onChange={(v) => setForm({...form, kind: v})} />
          <TextField label={gettext('Hours a week')} value={form.capacity_hours} onChange={(e) => setForm({...form, capacity_hours: e.target.value})} />
          <Button disabled={busy || !form.display_name.trim()} onClick={addPerson}>{gettext('Add person')}</Button>
        </Box>
        {chosen ? (
          <div data-testid="person-detail">
            <h4 style={{margin: '8px 0 2px'}}>{chosen.display_name}</h4>
            <p style={{margin: '2px 0'}}>{chosen.title || gettext('no title')} · {chosen.kind} · {chosen.status} · {chosen.email || gettext('no email')}</p>
            <p style={{margin: '2px 0'}}>{gettext('Chain of command')}: {chosen.chain.length ? chosen.chain.map((c) => c.display_name).join(' → ') : gettext('none')} · {chosen.reports} {gettext('direct report(s)')}</p>
            <p style={{margin: '2px 0'}}>{gettext('Teams')}: {chosen.teams.length ? chosen.teams.map((t) => `${t.name} (${t.role})`).join(', ') : gettext('none')}</p>
            <Select label={gettext('Manager')} value={chosen.manager_id || ''} onChange={manager} disabled={busy}
              options={[{value: '', label: gettext('no manager')}, ...people_.filter((p) => p.id !== chosen.id).map((p) => ({value: p.id, label: p.display_name}))]} />
            <Button disabled={busy} onClick={() => savePerson({status: chosen.status === 'active' ? 'inactive' : 'active'})}>{chosen.status === 'active' ? gettext('Make inactive') : gettext('Make active')}</Button>
          </div>) : null}
      </section>

      <section aria-label={gettext('Management tree')}>
        <h3 style={{margin: 0}}>{gettext('Management tree')}</h3>
        {tree.length ? <Tree nodes={tree} onPick={(n) => openPerson(n.id)} /> : <p>{gettext('No one is in the tree yet.')}</p>}
      </section>

      <section aria-label={gettext('Teams')}>
        <h3 style={{margin: 0}}>{gettext('Teams and groups')}</h3>
        {teams.tree.length ? <Tree nodes={teams.tree} onPick={(n) => openTeam(n.id)} /> : <p>{gettext('No team yet.')}</p>}
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add a team')}>
          <TextField label={gettext('Team name')} value={teamForm.name} onChange={(e) => setTeamForm({...teamForm, name: e.target.value})} />
          <Select label={gettext('Team kind')} value={teamForm.kind} options={TEAM_KINDS.map((v) => ({value: v, label: v}))} onChange={(v) => setTeamForm({...teamForm, kind: v})} />
          <Button disabled={busy || !teamForm.name.trim()} onClick={addTeam}>{gettext('Add team')}</Button>
        </Box>
        {team ? (
          <div data-testid="team-detail">
            <h4 style={{margin: '8px 0 2px'}}>{team.name} ({team.kind})</h4>
            <ul aria-label={gettext('Members')} style={{margin: 0}}>
              {team.members.map((m) => <li key={m.id}>{m.display_name} · {m.role} <button type="button" disabled={busy} onClick={() => dropMember(m.id)} aria-label={`${gettext('Remove')} ${m.display_name}`}>{gettext('Remove')}</button></li>)}
              {team.members.length ? null : <li>{gettext('No members yet.')}</li>}
            </ul>
            <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end'}}>
              <Select label={gettext('Person')} value={member.person_id} options={[{value: '', label: ''}, ...people_.map((p) => ({value: p.id, label: p.display_name}))]} onChange={(v) => setMember({...member, person_id: v})} />
              <Select label={gettext('Role')} value={member.role} options={ROLES.map((v) => ({value: v, label: v}))} onChange={(v) => setMember({...member, role: v})} />
              <Button disabled={busy || !member.person_id} onClick={addMember}>{gettext('Add member')}</Button>
            </Box>
          </div>) : null}
      </section>

      <section aria-label={gettext('Sources')}>
        <h3 style={{margin: 0}}>{gettext('Where the people come from')}</h3>
        <ul aria-label={gettext('Sources')} style={{margin: 0}}>
          {sources.map((s) => (
            <li key={s.id}>{s.name} · {s.kind}{s.object_name ? ` · ${s.object_name}` : ''}{s.last_sync_at ? ` · ${gettext('last read')} ${s.last_sync_at}: ${s.last_result}` : ''}
              {s.kind === 'database' ? <> <button type="button" disabled={busy} onClick={() => sync(s, false)} aria-label={`${gettext('Plan')} ${s.name}`}>{gettext('Plan')}</button>
                <button type="button" disabled={busy} onClick={() => sync(s, true)} aria-label={`${gettext('Apply')} ${s.name}`}>{gettext('Apply')}</button></> : null}
              {' '}<button type="button" disabled={busy} onClick={() => perform(() => client.removePeopleSource(s.id))} aria-label={`${gettext('Remove source')} ${s.name}`}>{gettext('Remove')}</button></li>))}
          {sources.length ? null : <li>{gettext('Only people typed here. Add a source to read them from a database.')}</li>}
        </ul>
        {plan ? (
          <p role="status" data-testid="people-plan">{plan.source.name}: {plan.counts.add} {gettext('to add')}, {plan.counts.update} {gettext('to update')}, {plan.counts.unchanged} {gettext('unchanged')}, {plan.counts.error} {gettext('with errors')}, {plan.counts.deactivate} {gettext('to make inactive')}{plan.applied ? ` · ${gettext('applied')}` : ''}</p>) : null}
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add a source')}>
          <TextField label={gettext('Source name')} value={source.name} onChange={(e) => setSource({...source, name: e.target.value})} />
          <Select label={gettext('Source kind')} value={source.kind} options={[{value: 'database', label: gettext('database')}, {value: 'file', label: gettext('file')}]} onChange={(v) => setSource({...source, kind: v})} />
          <TextField label={gettext('Connection id')} value={source.connection_ref} onChange={(e) => setSource({...source, connection_ref: e.target.value})} />
          <TextField label={gettext('Table or view')} value={source.object_name} onChange={(e) => setSource({...source, object_name: e.target.value})} />
          {MAP_FIELDS.map(([key, label]) => <TextField key={key} label={`${gettext('Column')}: ${label}`} value={source.mapping[key] || ''} onChange={(e) => setSource({...source, mapping: {...source.mapping, [key]: e.target.value}})} />)}
          <Button disabled={busy || !source.name.trim()} onClick={addSource}>{gettext('Add source')}</Button>
        </Box>
      </section>
    </Box>
  );
}
PeoplePanel.propTypes = {client: PropTypes.object.isRequired, onChanged: PropTypes.func};
