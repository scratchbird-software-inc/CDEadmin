/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Containment (docs/HEALTH_REPORTER.md 5.9, HR-ORG-01 to 04, 07): the estate as a tree whose levels the user names (site, rack, ...), with the worst state of everything below
// each place and counts, opening to the problems and drilling to the failing host. Containment is separate from host groups and parents; placing a host changes neither.
// Unknown and stale count as their own thing in the roll-up, never as fine.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Checkbox, Select} from '../../primitives/Choice';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import AttachmentsPanel from '../../attachments/AttachmentsPanel';
import {healthError} from './healthClient';
import {healthSelection} from './healthSelection';

const find = (nodes, id) => { for (const n of nodes) { if (n.id === id) return n; const hit = find(n.children, id); if (hit) return hit; } return null; };
const hasProblem = (n) => n.rollup.problems > 0 || n.rollup.unknown > 0;

function Rollup({r}) {
  if (!r.objects) return <span>{gettext('empty')}</span>;
  return <span>{r.worst}: {r.problems} {gettext('of')} {r.objects}{r.unknown ? `, ${r.unknown} ${gettext('unknown or stale')}` : ''}</span>;
}
Rollup.propTypes = {r: PropTypes.object.isRequired};

function Place({node, only, selected, onSelect}) {
  if (only && !hasProblem(node)) return null;
  return (
    <li>
      <Button aria-label={`${gettext('Select place')} ${node.name}`} aria-pressed={selected === node.id} onClick={() => onSelect(node.id)}>{node.name}</Button>
      {' '}<em>{node.level}</em> <Rollup r={node.rollup} />
      <ul style={{listStyle: 'none', paddingLeft: 16}}>
        {node.children.map((c) => <Place key={c.id} node={c} only={only} selected={selected} onSelect={onSelect} />)}
        {node.hosts.filter((h) => !only || h.problem || h.service_problems).map((h) => (
          <li key={h.key}><Button aria-label={`${gettext('Show')} ${h.key}`} onClick={() => healthSelection.set({view: 'problems', key: h.key})}>{h.host}</Button>
            {' '}{h.state}{h.service_problems ? `, ${h.service_problems} ${gettext('service problems')}` : ''}</li>))}
      </ul>
    </li>
  );
}
Place.propTypes = {node: PropTypes.object.isRequired, only: PropTypes.bool, selected: PropTypes.string, onSelect: PropTypes.func.isRequired};

export default function HierarchyPanel({client}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState(null);
  const [only, setOnly] = useState(true);
  const [selected, setSelected] = useState(null);
  const [name, setName] = useState('');
  const [levels, setLevels] = useState(null);
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => {
    let live = true;
    client.hierarchy().then((a) => { if (live) { setData(a); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [client, tick]);
  if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
  if (!data) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  const run = async (work) => { setMessage(null); try { await work(); reload(); } catch (e) { setMessage(healthError(e).message); } };
  const chosen = selected ? find(data.places, selected) : null;
  const allHosts = [...data.unplaced.hosts, ...(function collect(nodes) { return nodes.flatMap((n) => [...n.hosts, ...collect(n.children)]); }(data.places))];
  const empty = data.places.length === 0;
  return (
    <Box data-testid="health-hierarchy" sx={{padding: 2}}>
      <p role="status" style={{margin: '0 0 8px'}}>{gettext('Containment is separate from host groups and parents: placing a host changes neither. Each place shows the worst state below it, how many of what is below are in a problem, and unknown or stale ones apart.')}</p>
      <Checkbox label={gettext('Only places with a problem or unknown state')} checked={only} onChange={(c) => setOnly(Boolean(c))} />
      {message ? <div role="alert">{message}</div> : null}
      {empty ? <div>{gettext('No place is defined yet.')}{data.can_edit ? ` ${gettext('Name the levels, then add the top place.')}` : ''}</div> : (
        <ul aria-label={gettext('Containment')} style={{listStyle: 'none', paddingLeft: 0}}>
          {data.places.map((n) => <Place key={n.id} node={n} only={only} selected={selected} onSelect={setSelected} />)}
        </ul>)}
      <h4 style={{margin: '8px 0 0'}}>{gettext('Not placed')}: <Rollup r={data.unplaced.rollup} /></h4>
      <ul style={{listStyle: 'none', paddingLeft: 16}}>
        {data.unplaced.hosts.filter((h) => !only || h.problem || h.service_problems).map((h) => (
          <li key={h.key}><Button aria-label={`${gettext('Show')} ${h.key}`} onClick={() => healthSelection.set({view: 'problems', key: h.key})}>{h.host}</Button> {h.state}</li>))}
      </ul>
      {data.can_edit ? (
        <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, paddingTop: 1}}>
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label={chosen ? `${gettext('New place under')} ${chosen.name}` : gettext('New top place')} value={name} onChange={(e) => setName(e.target.value)} />
            <Button disabled={!name.trim()} onClick={() => run(async () => { await client.addPlace(name.trim(), selected); setName(''); })}>{gettext('Add place')}</Button>
            {chosen ? <Button disabled={!name.trim()} onClick={() => run(async () => { await client.changePlace(chosen.id, {name: name.trim()}); setName(''); })}>{gettext('Rename selected')}</Button> : null}
            {chosen ? <Button onClick={() => run(async () => { await client.deletePlace(chosen.id); setSelected(null); })}>{gettext('Remove selected')}</Button> : null}
          </Box>
          {chosen ? (
            <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Place hosts')}>
              <Select label={`${gettext('Place a host in')} ${chosen.name}`} value="" options={[{value: '', label: gettext('Choose a host')}, ...allHosts.map((h) => ({value: h.key, label: h.host}))]}
                onChange={(v) => { if (v) run(() => client.placeHosts(chosen.id, [v])); }} />
              {chosen.hosts.map((h) => <Button key={h.key} aria-label={`${gettext('Take out')} ${h.host}`} onClick={() => run(() => client.placeHosts('-', [h.key]))}>{gettext('Take out')} {h.host}</Button>)}
            </Box>) : null}
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label={gettext('Level names, top first (comma separated)')} value={levels ?? data.levels.join(', ')} onChange={(e) => setLevels(e.target.value)} />
            <Button onClick={() => run(async () => { await client.setLevels((levels ?? data.levels.join(', ')).split(',').map((s) => s.trim()).filter(Boolean)); setLevels(null); })}>{gettext('Save levels')}</Button>
          </Box>
        </Box>) : <p>{gettext('Changing the hierarchy needs the permission to edit the configuration.')}</p>}
      {chosen ? <AttachmentsPanel key={chosen.id} ownerKind="hr.place" ownerId={chosen.id} /> : null}
    </Box>
  );
}
HierarchyPanel.propTypes = {client: PropTypes.object.isRequired};
