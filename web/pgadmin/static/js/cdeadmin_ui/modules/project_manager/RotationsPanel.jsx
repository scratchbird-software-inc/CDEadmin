/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// On-call rotations (docs/PROJECT_MANAGER.md PM-D22): who is on at each tier now, the next weeks of a rotation with overrides marked, an override form, a swap of two shifts
// and the escalation policies. The host decides every rule (work_store/rotations.py); times are UTC and a rotation does not follow daylight saving time.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import SharePanel from './SharePanel';
import {workErrorMessage} from './workClient';

const iso = (date) => date.toISOString().replace(/\.\d+Z$/, 'Z');
const BLANK = {name: '', people: '', tier: '1', shift_hours: '168', anchor_at: ''};

export default function RotationsPanel({client}) {
  const [data, setData] = useState({items: [], tiers: []});
  const [policies, setPolicies] = useState([]);
  const [chosen, setChosen] = useState('');
  const [line, setLine] = useState({items: [], overrides: []});
  const [form, setForm] = useState(BLANK);
  const [over, setOver] = useState({person: '', starts_at: '', ends_at: '', reason: ''});
  const [swap, setSwap] = useState({at_a: '', at_b: '', reason: ''});
  const [policy, setPolicy] = useState({name: '', steps: '1:0; 2:30'});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [rots, pols] = await Promise.all([client.rotations(), client.escalationPolicies()]);
      setData(rots); setPolicies(pols);
    } catch (e) { setProblem(workErrorMessage(e)); }
  }, [client]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!chosen) { setLine({items: [], overrides: []}); return; }
    const from = new Date(); const to = new Date(from.getTime() + 28 * 86400000);
    client.rotationTimeline(chosen, iso(from), iso(to)).then(setLine).catch((e) => setProblem(workErrorMessage(e)));
  }, [client, chosen, data]);

  const act = async (work) => {
    setBusy(true); setProblem('');
    try { await work(); await load(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  const addRotation = () => act(async () => {
    const people = form.people.split(/[;,\n]/).map((p) => p.trim()).filter(Boolean);
    await client.addRotation({name: form.name, people, tier: Number(form.tier), shift_hours: Number(form.shift_hours), ...(form.anchor_at ? {anchor_at: form.anchor_at} : {})});
    setForm(BLANK);
  });
  const addPolicy = () => act(async () => {
    const steps = policy.steps.split(/[;\n]/).map((x) => x.trim()).filter(Boolean).map((x) => { const [tier, after] = x.split(':'); return {tier: Number(tier), after_minutes: Number(after)}; });
    await client.addEscalationPolicy({name: policy.name, steps});
    setPolicy({...policy, name: ''});
  });

  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1.5, padding: 1}} data-testid="rotations-panel">
      <h3 style={{margin: 0}}>{gettext('Rotations and escalation')}</h3>
      {problem ? <div role="alert">{problem}</div> : null}
      <section aria-label={gettext('On now by tier')}>
        <h4 style={{margin: 0}}>{gettext('On now, by tier')}</h4>
        <ul aria-label={gettext('Tiers')} style={{margin: 0}}>
          {data.tiers.map((t) => <li key={t.tier}>{gettext('Tier')} {t.tier}: {t.person} {t.source === 'override' || t.source === 'swap' ? `(${t.source})` : ''}{t.until ? ` ${gettext('until')} ${t.until}` : ''}</li>)}
          {data.tiers.length ? null : <li>{gettext('Nobody is on at any tier.')}</li>}
        </ul>
      </section>
      <section aria-label={gettext('Rotations')}>
        <h4 style={{margin: 0}}>{gettext('Rotations')}</h4>
        <ul aria-label={gettext('Rotation list')} style={{margin: 0}}>
          {data.items.map((r) => (
            <li key={r.id}><button type="button" onClick={() => setChosen(r.id === chosen ? '' : r.id)} aria-label={`${gettext('Show')} ${r.name}`}>{r.name}</button> · {gettext('tier')} {r.tier} · {r.people.join(', ')} · {r.shift_hours} {gettext('h')}
              {' '}<button type="button" disabled={busy} onClick={() => act(() => client.removeRotation(r.id))} aria-label={`${gettext('Remove rotation')} ${r.name}`}>{gettext('Remove')}</button></li>))}
          {data.items.length ? null : <li>{gettext('No rotation yet.')}</li>}
        </ul>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add a rotation')}>
          <TextField label={gettext('Rotation name')} value={form.name} onChange={(e) => setForm({...form, name: e.target.value})} />
          <TextField label={gettext('People in order (; separated)')} value={form.people} onChange={(e) => setForm({...form, people: e.target.value})} />
          <TextField label={gettext('Tier')} value={form.tier} onChange={(e) => setForm({...form, tier: e.target.value})} />
          <TextField label={gettext('Shift hours')} value={form.shift_hours} onChange={(e) => setForm({...form, shift_hours: e.target.value})} />
          <TextField label={gettext('First shift starts (UTC)')} value={form.anchor_at} onChange={(e) => setForm({...form, anchor_at: e.target.value})} />
          <Button disabled={busy || !form.name.trim() || !form.people.trim()} onClick={addRotation}>{gettext('Add rotation')}</Button>
        </Box>
      </section>
      {chosen ? (
        <section aria-label={gettext('Next four weeks')} data-testid="rotation-timeline">
          <h4 style={{margin: 0}}>{gettext('Next four weeks')}</h4>
          <ul style={{margin: 0}}>
            {line.items.map((s) => <li key={`${s.starts_at}-${s.person}`}>{s.starts_at} → {s.ends_at}: {s.person || gettext('nobody')}{s.source === 'override' || s.source === 'swap' ? ` (${s.source})` : ''}</li>)}
          </ul>
          <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Override')}>
            <TextField label={gettext('Override: person')} value={over.person} onChange={(e) => setOver({...over, person: e.target.value})} />
            <TextField label={gettext('From (UTC)')} value={over.starts_at} onChange={(e) => setOver({...over, starts_at: e.target.value})} />
            <TextField label={gettext('Until (UTC)')} value={over.ends_at} onChange={(e) => setOver({...over, ends_at: e.target.value})} />
            <TextField label={gettext('Reason')} value={over.reason} onChange={(e) => setOver({...over, reason: e.target.value})} />
            <Button disabled={busy || !over.person.trim() || !over.starts_at || !over.ends_at} onClick={() => act(async () => { await client.addOverride(chosen, over); setOver({person: '', starts_at: '', ends_at: '', reason: ''}); })}>{gettext('Add override')}</Button>
          </Box>
          <ul aria-label={gettext('Overrides')} style={{margin: 0}}>
            {line.overrides.map((o) => (
              <li key={o.id}>{o.person} · {o.starts_at} → {o.ends_at} · {o.kind}{o.reason ? ` · ${o.reason}` : ''}
                {o.kind === 'override' ? <> <button type="button" disabled={busy} onClick={() => act(() => client.removeOverride(o.id))} aria-label={`${gettext('Remove override of')} ${o.person}`}>{gettext('Remove')}</button></> : null}</li>))}
          </ul>
          <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Swap two shifts')}>
            <TextField label={gettext('Swap: a time in the first shift')} value={swap.at_a} onChange={(e) => setSwap({...swap, at_a: e.target.value})} />
            <TextField label={gettext('with a time in the second shift')} value={swap.at_b} onChange={(e) => setSwap({...swap, at_b: e.target.value})} />
            <TextField label={gettext('Swap reason')} value={swap.reason} onChange={(e) => setSwap({...swap, reason: e.target.value})} />
            <Button disabled={busy || !swap.at_a || !swap.at_b} onClick={() => act(async () => { await client.swapShifts(chosen, swap); setSwap({at_a: '', at_b: '', reason: ''}); })}>{gettext('Swap')}</Button>
          </Box>
        </section>) : null}
      <section aria-label={gettext('Escalation policies')}>
        <h4 style={{margin: 0}}>{gettext('Escalation policies')}</h4>
        <ul aria-label={gettext('Policies')} style={{margin: 0}}>
          {policies.map((p) => (
            <li key={p.id}>{p.name}{p.default ? ` (${gettext('default')})` : ''}: {p.steps.map((s) => `${gettext('tier')} ${s.tier} ${gettext('after')} ${s.after_minutes} ${gettext('min')}`).join(', ')}{' '}
              <button type="button" disabled={busy} onClick={() => act(() => client.removeEscalationPolicy(p.id))} aria-label={`${gettext('Remove policy')} ${p.name}`}>{gettext('Remove')}</button></li>))}
          {policies.length ? null : <li>{gettext('No escalation policy. Nothing is escalated until one is added.')}</li>}
        </ul>
        <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Add a policy')}>
          <TextField label={gettext('Policy name')} value={policy.name} onChange={(e) => setPolicy({...policy, name: e.target.value})} />
          <TextField label={gettext('Steps (tier:minutes; ...)')} value={policy.steps} onChange={(e) => setPolicy({...policy, steps: e.target.value})} />
          <Button disabled={busy || !policy.name.trim() || !policy.steps.trim()} onClick={addPolicy}>{gettext('Add policy')}</Button>
        </Box>
      </section>
      <SharePanel client={client} kind="rota" label={gettext('Share my rotations')} />
    </Box>
  );
}
RotationsPanel.propTypes = {client: PropTypes.object.isRequired};
