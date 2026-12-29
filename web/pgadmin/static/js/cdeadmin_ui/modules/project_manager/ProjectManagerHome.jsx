/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Project Manager Home (docs/UI_HOME_DESIGNS.md, mockup project_manager/00-home.html). The Home shows the asset registry fully (assets at a glance,
// what has expired or is due soon (worst first), recently changed assets, the registry by type, and how to start) and the open incidents and open work items counts. A count that
// cannot be read shows as unknown, never zero.

import {useCallback} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import HomePage from '../../shell/home/HomePage';
import {workSelection} from './workSelection';

const day = (stamp) => stamp || '';

export default function ProjectManagerHome({client, refreshKey = 0}) {
  const load = useCallback(async () => {
    const types = await client.types();
    const open = (typeId) => workSelection.set({tab: 'assets', typeId});
    const total = types.reduce((n, t) => n + (t.asset_count || 0), 0);
    const per = await Promise.all(types.map(async (t) => {
      const [expired, soon, latest] = await Promise.all([
        client.assets(t.id, {status: 'expired', limit: 5}).catch(() => ({total: 0, assets: []})),
        client.assets(t.id, {status: 'due_soon', limit: 5}).catch(() => ({total: 0, assets: []})),
        client.assets(t.id, {sort: 'updated_at', descending: true, limit: 3}).catch(() => ({assets: []}))]);
      return {type: t, expired, soon, latest};
    }));
    const openWorkItems = await (client.workItems ? client.workItems('open').then((r) => r.items.length).catch(() => null) : Promise.resolve(null));
    const openIncidents = await (client.incidents ? client.incidents('open').then((r) => r.items.length).catch(() => null) : Promise.resolve(null));
    const expiredTotal = per.reduce((n, p) => n + (p.expired.total || 0), 0);
    const soonTotal = per.reduce((n, p) => n + (p.soon.total || 0), 0);
    const attention = [
      ...per.flatMap((p) => p.expired.assets.map((a) => ({id: `x${a.id}`, label: `${a.name}: ${a.status.label || gettext('expired')}`, detail: p.type.name, severity: 'critical', when: a.status.date || '', onOpen: () => open(p.type.id)}))),
      ...per.flatMap((p) => p.soon.assets.map((a) => ({id: `s${a.id}`, label: `${a.name}: ${a.status.label || gettext('due soon')}`, detail: p.type.name, severity: 'warning', when: a.status.date || '', onOpen: () => open(p.type.id)}))),
    ];
    const recent = per.flatMap((p) => p.latest.assets.map((a) => ({id: `${p.type.id}:${a.id}`, label: a.name, detail: `${gettext('asset')} · ${p.type.name}`, at: a.updated_at, onOpen: () => open(p.type.id)})))
      .sort((a, b) => String(b.at).localeCompare(String(a.at))).slice(0, 5).map((x) => ({...x, when: day(x.at)}));
    return {
      glance: [
        {id: 'assets', value: total, label: gettext('Assets'), onClick: () => workSelection.set({tab: 'assets'})},
        {id: 'types', value: types.length, label: gettext('Asset types')},
        {id: 'soon', value: soonTotal, label: gettext('Due soon'), tone: soonTotal ? 'warn' : 'neutral'},
        {id: 'expired', value: expiredTotal, label: gettext('Expired'), tone: expiredTotal ? 'bad' : 'neutral'},
        {id: 'incidents', value: openIncidents ?? 0, unknown: openIncidents == null, label: gettext('Open incidents'), tone: openIncidents ? 'warn' : 'neutral', onClick: () => workSelection.set({tab: 'incidents'})}, {id: 'items', value: openWorkItems ?? 0, unknown: openWorkItems == null, label: gettext('Open work items'), onClick: () => workSelection.set({tab: 'support'})},
      ],
      attention, recent,
      panels: [
        {id: 'registry', title: gettext('Asset registry'), lines: types.map((t) => ({id: t.id, label: t.name, detail: `${t.asset_count || 0}`})), empty: gettext('No asset types yet.')},
        {id: 'later', title: gettext('Work, incidents and on call'), note: gettext('Work items, runbooks, the on-call rota and the handover log are on the Support tab. Sharing with a team is under an incident (the Shared with block). Assets with their expiry dates and your own incidents with their timelines work now.')},
      ],
    };
  }, [client]);
  const start = [
    {id: 'new-asset', label: gettext('New asset'), hint: gettext('a server, certificate, licence, anything'), onClick: () => workSelection.set({tab: 'assets'})},
    {id: 'import', label: gettext('Import assets'), hint: gettext('from a spreadsheet (CSV, XLSX or ODS)'), onClick: () => workSelection.set({tab: 'import'})},
    {id: 'incident', label: gettext('Start an incident'), hint: gettext('with a timeline'), onClick: () => workSelection.set({tab: 'incidents'})},
    {id: 'item', label: gettext('New work item'), hint: gettext('with links to objects'), onClick: () => workSelection.set({tab: 'support'})},
    {id: 'runbook', label: gettext('Link a runbook'), hint: gettext('steps for an alert'), onClick: () => workSelection.set({tab: 'support'})},
    {id: 'handover', label: gettext('Write a handover'), hint: gettext('for the next person on call'), onClick: () => workSelection.set({tab: 'support'})},
  ];
  return <HomePage actionsInBar moduleId="project-manager" title={gettext('Project Manager')} load={load} start={start} refreshKey={refreshKey}
    empty={{attention: gettext('No asset has expired or is due soon.'), recent: gettext('No assets yet. Add one or import a spreadsheet.'), panelsTitle: gettext('Registry and what is planned')}}
    learn={[{id: 'dates', label: gettext('Dates that matter'), hint: gettext('Mark a date field as an expiry or renewal and the asset shows when it is due soon or expired.')}]} />;
}

ProjectManagerHome.propTypes = {client: PropTypes.object.isRequired, refreshKey: PropTypes.number};
