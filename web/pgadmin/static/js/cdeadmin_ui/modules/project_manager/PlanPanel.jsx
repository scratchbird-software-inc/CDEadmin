/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Planning (docs/PROJECT_MANAGER.md, Planning): tasks, milestones, releases and maintenance windows with their dependencies, and four views of them drawn by the shared SBN
// viewer from text the host writes (work_store/plan_ddn.py): Gantt, roadmap, calendar and workload. This screen asks and shows; the host decides every rule.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {DDNViewerSurface} from '../../integrations/ddn/DDNViewerSurface';
import {workErrorMessage} from './workClient';
import {CommandBinder} from './pmCommands';

const KINDS = ['task', 'milestone', 'release', 'window'];
const VIEWS = [['gantt', gettext('Gantt')], ['roadmap', gettext('Roadmap')], ['calendar', gettext('Calendar')], ['resources', gettext('Workload')]];
const BLANK = {kind: 'task', title: '', starts_on: '', ends_on: '', label: '', parent_id: '', assignee: '', hours: '', project: ''};
const today = () => new Date().toISOString().slice(0, 10);
const plusDays = (days) => new Date(Date.now() + days * 86400000).toISOString().slice(0, 10);

export default function PlanPanel({client, onChanged}) {
  const [data, setData] = useState({items: [], dependencies: []});
  const [form, setForm] = useState(BLANK);
  const [dep, setDep] = useState({before_id: '', after_id: ''});
  const [view, setView] = useState('gantt');
  const [range, setRange] = useState({from: today(), to: plusDays(60)});
  const [drawn, setDrawn] = useState(null);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setData(await client.plan()); } catch (e) { setProblem(workErrorMessage(e)); }
  }, [client]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    let live = true;
    client.planView(view, view === 'calendar' ? range : {}).then((r) => { if (live) setDrawn(r); }).catch((e) => { if (live) { setDrawn(null); setProblem(workErrorMessage(e)); } });
    return () => { live = false; };
  }, [client, view, data, range]);

  const act = async (work) => {
    setBusy(true); setProblem('');
    try { await work(); await load(); onChanged?.(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const add = () => act(async () => {
    const request = {...form, hours: form.hours === '' ? 0 : Number(form.hours)};
    if (!request.ends_on) delete request.ends_on;
    await client.addPlanItem(request);
    setForm({...BLANK, kind: form.kind});
  });
  const titles = new Map(data.items.map((i) => [i.id, i.title]));
  const groups = data.items.filter((i) => i.kind === 'task');
  const single = form.kind === 'milestone' || form.kind === 'release';

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1.5, padding: 1}} data-testid="plan-panel">
      <CommandBinder commands={{'plan.add': !busy && form.title.trim() && form.starts_on ? add : null, 'plan.refresh': () => load()}} />
      <h3 style={{margin: 0}}>{gettext('Plan')}</h3>
      {problem ? <div role="alert">{problem}</div> : null}
      <section aria-label={gettext('Views')}>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}}>
          {VIEWS.map(([id, label]) => <Button key={id} disabled={view === id} onClick={() => setView(id)} aria-label={`${gettext('Show')} ${label}`}>{label}</Button>)}
          {view === 'calendar' ? <>
            <TextField label={gettext('From')} value={range.from} onChange={(e) => setRange({...range, from: e.target.value})} />
            <TextField label={gettext('To')} value={range.to} onChange={(e) => setRange({...range, to: e.target.value})} />
          </> : null}
        </Box>
        {drawn && data.items.length ? (
          <Box style={{height: 420, overflow: 'auto'}} data-testid="plan-view">
            <DDNViewerSurface files={{'plan.sbnd': drawn.ddn}} entry="plan.sbnd" view={{gantt: 'plan', roadmap: 'roadmap', calendar: 'calendar', resources: 'load'}[view]} showViewSelector={false} />
          </Box>) : <p>{gettext('Add items below to see them drawn.')}</p>}
      </section>
      <section aria-label={gettext('Items')}>
        <h4 style={{margin: 0}}>{gettext('Items')}</h4>
        <table style={{borderCollapse: 'collapse', width: '100%'}} aria-label={gettext('Plan items')}>
          <thead><tr><th>{gettext('Kind')}</th><th>{gettext('Title')}</th><th>{gettext('Starts')}</th><th>{gettext('Ends')}</th><th>{gettext('Status')}</th><th>{gettext('Progress')}</th><th /></tr></thead>
          <tbody>
            {data.items.map((i) => (
              <tr key={i.id}>
                <td>{i.kind}</td><td>{i.parent_id ? '↳ ' : ''}{i.title}{i.label ? ` (${i.label})` : ''}{i.assignee ? ` · ${i.assignee}` : ''}</td>
                <td>{i.starts_on}</td><td>{i.ends_on}</td><td>{i.status}</td><td>{i.kind === 'task' ? `${i.progress}%` : ''}</td>
                <td><button type="button" disabled={busy} onClick={() => act(() => client.deletePlanItem(i.id, i.version))} aria-label={`${gettext('Delete')} ${i.title}`}>{gettext('Delete')}</button></td>
              </tr>))}
            {data.items.length ? null : <tr><td colSpan={7}>{gettext('Nothing is planned yet.')}</td></tr>}
          </tbody>
        </table>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add an item')}>
          <Select label={gettext('Item kind')} value={form.kind} options={KINDS.map((k) => ({value: k, label: k}))} onChange={(v) => setForm({...form, kind: v})} />
          <TextField label={gettext('Plan title')} value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} />
          <TextField label={single ? gettext('Day') : gettext('First day')} value={form.starts_on} onChange={(e) => setForm({...form, starts_on: e.target.value})} />
          {single ? null : <TextField label={gettext('Last day')} value={form.ends_on} onChange={(e) => setForm({...form, ends_on: e.target.value})} />}
          {form.kind === 'release' ? <TextField label={gettext('Version label')} value={form.label} onChange={(e) => setForm({...form, label: e.target.value})} /> : null}
          {form.kind === 'task' ? <>
            <Select label={gettext('Inside')} value={form.parent_id} options={[{value: '', label: ''}, ...groups.map((g) => ({value: g.id, label: g.title}))]} onChange={(v) => setForm({...form, parent_id: v})} />
            <TextField label={gettext('Assignee')} value={form.assignee} onChange={(e) => setForm({...form, assignee: e.target.value})} />
            <TextField label={gettext('Hours a week')} value={form.hours} onChange={(e) => setForm({...form, hours: e.target.value})} />
          </> : null}
          <Button disabled={busy || !form.title.trim() || !form.starts_on} onClick={add}>{gettext('Add to plan')}</Button>
        </Box>
      </section>
      <section aria-label={gettext('Dependencies')}>
        <h4 style={{margin: 0}}>{gettext('Dependencies')}</h4>
        <ul aria-label={gettext('Dependency list')} style={{margin: 0}}>
          {data.dependencies.map((d) => (
            <li key={d.id}>{titles.get(d.before_id) || d.before_id} {gettext('before')} {titles.get(d.after_id) || d.after_id}{' '}
              <button type="button" disabled={busy} onClick={() => act(() => client.removePlanDependency(d.id))} aria-label={`${gettext('Remove dependency')} ${titles.get(d.before_id)} ${titles.get(d.after_id)}`}>{gettext('Remove')}</button></li>))}
          {data.dependencies.length ? null : <li>{gettext('No dependencies.')}</li>}
        </ul>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add a dependency')}>
          <Select label={gettext('Finishes first')} value={dep.before_id} options={[{value: '', label: ''}, ...data.items.map((i) => ({value: i.id, label: i.title}))]} onChange={(v) => setDep({...dep, before_id: v})} />
          <Select label={gettext('Starts after it')} value={dep.after_id} options={[{value: '', label: ''}, ...data.items.map((i) => ({value: i.id, label: i.title}))]} onChange={(v) => setDep({...dep, after_id: v})} />
          <Button disabled={busy || !dep.before_id || !dep.after_id} onClick={() => act(async () => { await client.addPlanDependency(dep.before_id, dep.after_id); setDep({before_id: '', after_id: ''}); })}>{gettext('Add dependency')}</Button>
        </Box>
      </section>
    </Box>
  );
}
PlanPanel.propTypes = {client: PropTypes.object.isRequired, onChanged: PropTypes.func};
