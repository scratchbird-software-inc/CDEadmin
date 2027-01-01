/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Data Developer Home (docs/UI_HOME_DESIGNS.md, mockup data_developer/00-home.html): what needs action, what finished, the connections open, how to start, the environments and what is planned.
// Real figures come from the person's own journal (the Streams board) and the open connections; a figure with no source (pipelines, capture flows, drift) is unknown, never zero. The surfaces that
// are not built open their status page, and the existing frameworks are offered by name as frameworks that are not connected to an engine yet.

import {useCallback} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import HomePage from '../../shell/home/HomePage';
import {useMemberTiles} from '../../shell/home/useMemberTiles';
import {developerSelection} from './developerSelection';
import {STATUS_PAGES} from './statusPages';
import {ENGINE_WORDS, engineOf} from './limits';

const FRAMEWORKS = new Set(['member-etl', 'member-migration']);                       // screens with no engine adapter
const SURFACE_OF = {masked_copy: ['copy'], test_data: ['testdata'], import: ['status', 'move'], export: ['status', 'move'], transfer: ['status', 'move'], pipeline: ['status', 'pipelines'],
  capture: ['status', 'capture'], deploy: ['status', 'deploy'], replication: ['status', 'replication']};
const open = (item) => {
  const [tab, id] = SURFACE_OF[String(item.kind).replace(/^job\./, '')] || ['home'];
  if (tab === 'status') developerSelection.showStatus(id); else developerSelection.show(tab);
};

export default function DataDeveloperHome({client, connections, refreshKey = 0}) {
  const members = useMemberTiles('data-developer').map((m) => (FRAMEWORKS.has(m.id) ? {...m, hint: gettext('Opens the framework: it has screens and no engine adapter yet.')} : m));
  const load = useCallback(async () => {
    const streams = typeof client.streams === 'function' ? await client.streams() : {needs_action: [], idle: [], counts: {needs_action: 0, running: 0, idle: 0}};
    const rows = (items, severity) => items.slice(0, 5).map((i) => ({id: i.id, label: `${i.label}: ${i.outcome === 'unknown' ? gettext('outcome unknown') : gettext('failed')}`, detail: i.summary, severity: i.outcome === 'unknown' ? 'warning' : severity, when: i.at, onOpen: () => open(i)}));
    // The path is set on the Environments page of Data & Engine Manager and shown here read-only. If it cannot be read, say so: never a default that looks like the user's own.
    let environments = null;
    try { environments = typeof client.environments === 'function' ? await client.environments() : null; } catch(failure) { environments = null; }
    const pathLines = environments
      ? environments.path.map((e, index) => ({id: `env-${index}`, label: `${index + 1}. ${e.name}`, detail: e.connections.length === 1 ? gettext('1 connection') : gettext('%s connections').replace('%s', e.connections.length)}))
      : [];
    return {
      glance: [
        {id: 'action', value: streams.counts.needs_action, label: gettext('Need action'), tone: streams.counts.needs_action ? 'bad' : 'neutral'},
        {id: 'idle', value: streams.counts.idle, label: gettext('Finished')},
        {id: 'connections', value: connections.length, label: gettext('Connections open')},
        {id: 'pipelines', value: 0, unknown: true, label: gettext('Pipelines')}, {id: 'capture', value: 0, unknown: true, label: gettext('Capture flows')}, {id: 'drift', value: 0, unknown: true, label: gettext('Drift found')},
      ],
      attention: rows(streams.needs_action, 'critical'),
      recent: streams.idle.slice(0, 5).map((i) => ({id: i.id, label: i.label, detail: i.summary, when: i.at, onOpen: () => open(i)})),
      panels: [
        {id: 'env', title: gettext('Environments'), note: environments ? gettext('Changes move along this path. It is set on the Environments page in Data & Engine Manager and shown here read-only.') : gettext('The path could not be read. It is set on the Environments page in Data & Engine Manager.'), lines: pathLines},
        {id: 'conn', title: gettext('Open connections'), lines: connections.slice(0, 6).map((c) => ({id: c.id, label: c.label || c.name || c.id, detail: ENGINE_WORDS[engineOf(c)] || c.engine || ''})),
          empty: gettext('No connection is open. Open one in the Data Navigator to copy data or see its limits.')},
        {id: 'planned', title: gettext('Still planned'), lines: STATUS_PAGES.map((p) => ({id: p.id, label: p.label, state: 'planned'}))},
      ],
    };
  }, [client, connections]);
  const planned = (id, label, hint) => ({id, label, hint, disabled: true, reason: gettext('Planned, not available yet. Choose it under Surfaces to see what it waits on.')});
  const start = [
    {id: 'testdata', label: gettext('Make test data'), hint: gettext('rows that look real, safely'), onClick: () => developerSelection.show('testdata')},
    {id: 'copy', label: gettext('Masked copy'), hint: gettext('copy tables with sensitive columns masked; joins still match'), onClick: () => developerSelection.show('copy')},
    planned('compare', gettext('Compare two databases'), gettext('live, or against files in Git')), planned('git', gettext('Save structure to Git'), gettext('one file per object')),
    planned('deploy', gettext('Plan and deploy a change'), gettext('reviewed, with safeguards')), planned('pipeline', gettext('New pipeline'), gettext('read, transform, write')),
    planned('move', gettext('Import or export data'), gettext('files and database to database')),
    ...members.filter((m) => !FRAMEWORKS.has(m.id)),
  ];
  return <HomePage actionsInBar attentionFirst moduleId="data-developer" title={gettext('Data Developer')} load={load} start={start} refreshKey={refreshKey}
    empty={{attention: gettext('Nothing failed and no outcome is unknown. Items that need action appear here.'), recent: gettext('No finished work yet. Start with test data or a masked copy.'), panelsTitle: gettext('Environments, connections and what is planned')}}
    learn={[{id: 'copy', label: gettext('Masked copy'), hint: gettext('A copy never writes unmasked values; the plan is previewed before anything runs, and the same input always masks to the same output so joins still match.')},
      {id: 'unknown', label: gettext('An unknown outcome stays unknown'), hint: gettext('When Studio cannot confirm what a run did, it says so and never retries it by itself.')}]} />;
}

DataDeveloperHome.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array.isRequired, refreshKey: PropTypes.number};
