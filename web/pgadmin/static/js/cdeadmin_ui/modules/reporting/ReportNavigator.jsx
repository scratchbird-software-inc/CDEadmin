/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Report Library (docs/UI_PATTERNS.md UI-D3, docs/UI_REPORTING_SCREENS.md): the Reporting module's left drawer. A filterable list, not a tree: the filters with their counts
// (templates, templates in progress, drafts, awaiting sign-off, approved, scheduled), a name search, and the items the chosen filter matches, each with its status. Choosing a filter
// shows its list in the work area; choosing an item opens it. A filter with no screen or data behind it is not shown (Sent waits for reports to carry their sends).

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {TreeRow} from '../../navigation/AdvancedNavigation';
import {ReportClient, reportError} from './reportClient';
import {useReportSelection, reportSelection} from './reportSelection';
import {STATUS_WORDS} from './templateModel';
import {REPORT_STATUS_WORDS} from './reportModel';

const MATCH = {
  templates: {of: 'template', test: () => true}, templates_wip: {of: 'template', test: (i) => ['WIP', 'DRAFT'].includes(i.status)},
  drafts: {of: 'report', test: (i) => ['WIP', 'DRAFT'].includes(i.status)}, signoff: {of: 'report', test: (i) => i.status === 'PENDING'},
  approved: {of: 'report', test: (i) => i.status === 'APPROVED'}, schedules: {of: 'schedule', test: () => true},
};
const FILTERS = [['templates', gettext('Templates')], ['templates_wip', gettext('Templates in progress')], ['drafts', gettext('Drafts')], ['signoff', gettext('Awaiting sign-off')],
  ['approved', gettext('Approved reports')], ['schedules', gettext('Scheduled')]];

export default function ReportNavigator({client}) {
  const reports = useMemo(() => client || new ReportClient(), [client]);
  const selection = useReportSelection();
  const [data, setData] = useState({template: [], report: [], schedule: []});
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');

  useEffect(() => {
    let live = true;
    const ask = (name) => (typeof reports[name] === 'function' ? Promise.resolve(reports[name]()).then((a) => (a && a.items) || []).catch(() => []) : Promise.resolve([]));
    reports.list().then((answer) => {
      if (!live) return;
      setError(null);
      setData((d) => ({...d, template: answer.items}));
    }).catch((e) => { if (live) setError(reportError(e).message); });
    ask('reports').then((items) => { if (live) setData((d) => ({...d, report: items})); });
    ask('schedules').then((items) => { if (live) setData((d) => ({...d, schedule: items})); });
    return () => { live = false; };
  }, [reports, selection.changes]);

  const count = (key) => data[MATCH[key].of].filter(MATCH[key].test).length;
  const filter = MATCH[selection.filter] ? selection.filter : 'templates';
  const kind = MATCH[filter].of;
  const needle = search.trim().toLowerCase();
  const items = data[kind].filter(MATCH[filter].test).filter((i) => !needle || String(i.name || '').toLowerCase().includes(needle));
  const choose = (key) => {
    const of = MATCH[key].of;
    reportSelection.set({filter: key, tab: of === 'template' ? 'templates' : of === 'report' ? 'reports' : 'schedules', templateId: null, reportId: null});
  };
  const open = (item) => {
    if (kind === 'template') reportSelection.set({templateId: item.id, tab: 'templates'});
    else if (kind === 'report') reportSelection.set({reportId: item.id, tab: 'reports'});
    else reportSelection.set({tab: 'schedules'});
  };
  const trailing = (item) => (kind === 'template' ? `${STATUS_WORDS[item.status] || item.status} v${item.version}` : kind === 'report' ? `${REPORT_STATUS_WORDS[item.status] || item.status} v${item.version}`
    : String(item.kind || item.status || ''));
  const picked = (item) => (kind === 'template' ? selection.templateId === item.id : kind === 'report' ? selection.reportId === item.id : false);

  return (
    <Box role="tree" aria-label={gettext('Report Library')} data-testid="report-navigator" sx={{width: '100%', minWidth: 0, overflowX: 'hidden', contain: 'inline-size'}}>
      <Box sx={{padding: '6px 8px', '& > *, & input': {width: '100%', minWidth: 0, boxSizing: 'border-box'}}}>
        <TextField label={gettext('Find by name')} value={search} onChange={(event) => setSearch(event.target.value)} />
      </Box>
      {FILTERS.map(([key, label]) => (
        <TreeRow key={key} level={1} label={label} trailing={String(count(key))} selected={filter === key && !selection.templateId && !selection.reportId}
          onSelect={() => choose(key)} />))}
      <Box role="group" aria-label={gettext('Matching items')} sx={{borderTop: '1px solid', borderColor: 'divider', marginTop: '6px', paddingTop: '4px'}}>
        {items.length === 0 ? <Box sx={{padding: '6px 12px', opacity: 0.8}}>{gettext('Nothing matches.')}</Box> : null}
        {items.map((item) => (
          <TreeRow key={item.id} level={1} label={item.name} trailing={trailing(item)} selected={picked(item)} onSelect={() => open(item)} onOpen={() => open(item)} />))}
      </Box>
      {error ? <div role="alert" style={{padding: 8}}>{error}</div> : null}
    </Box>
  );
}

ReportNavigator.propTypes = {client: PropTypes.object};
