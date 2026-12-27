/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Reporting module's own surface (docs/REPORTING.md, docs/MODULE_MAP.md). Templates lists the report templates, makes a new one or brings one in from a
// file, and opens the designer; Home lists the tools that already do the module's work. The Report Navigator (the left drawer) and this surface share
// the chosen template through ``reportSelection``. Reports (made, edited, signed off, sent), schedules with recipient groups and the standard templates have their own tabs.

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {useProjectInstanceScope, useProjectShell} from '../../shell/ProjectShell';
import {HOME_CUSTOMISE_EVENT} from '../../shell/home/HomePage';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import ReportingHome from './ReportingHome';
import TemplateDesigner from './TemplateDesigner';
import ReportEditor from './ReportEditor';
import ReportsTab from './ReportsTab';
import SchedulesTab from './SchedulesTab';
import StandardTemplates from './StandardTemplates';
import {CommandBinder, reportCommands, useReportCommands} from './reportCommands';
import {buildReportingMenus, buildReportingTiB} from './reportingTib';
import {StandardUpdate, TemplateGit} from './TemplateExtras';
import {ReportClient, reportError} from './reportClient';
import {reportSelection, useReportSelection} from './reportSelection';
import {STATUS_WORDS} from './templateModel';

const TABS = [['home', 'Home'], ['templates', 'Templates'], ['reports', 'Reports'], ['schedules', 'Schedules']];

function TemplateList({client, list, can, onChanged}) {
  const [name, setName] = useState('');
  const [message, setMessage] = useState(null);
  const guard = async (work) => {
    setMessage(null);
    try { await work(); } catch (error) { setMessage(reportError(error).message); }
  };
  const create = () => guard(async () => { const made = await client.create(name.trim()); setName(''); onChanged(); reportSelection.set({templateId: made.id}); });
  const importFile = (event) => guard(async () => {
    const file = event.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    const made = await client.importText(text);
    onChanged(); reportSelection.set({templateId: made.id});
  });
  return (
    <Box sx={{padding: 2}} data-testid="template-list">
      <Stack sx={{gap: 1.5}}>
        <p style={{margin: 0}}>A template is the shape of a report: headings, text with fields, tables, charts, prompted fields and sign-off, built without typing code. Open one to design it and preview it with sample or real data.</p>
        {can ? (
          <Box sx={{display: 'flex', gap: 2, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label="New template" value={name} onChange={(event) => setName(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && name.trim()) create(); }} />
            <Button intent="primary" onClick={create} disabled={!name.trim()}>Create template</Button>
            <label>Import a template file{' '}<input type="file" accept=".json,application/json" aria-label="Choose a template file" onChange={importFile} /></label>
          </Box>) : <div role="status">You can read templates. Designing them needs the permission to design report templates.</div>}
        {message ? <div role="alert">{message}</div> : null}
        {list.length === 0 ? <div>No templates yet.</div> : (
          <table aria-label="Templates" style={{borderCollapse: 'collapse', width: '100%'}}>
            <thead><tr><th scope="col" style={{textAlign: 'left'}}>Name</th><th scope="col" style={{textAlign: 'left'}}>Status</th><th scope="col" style={{textAlign: 'left'}}>Version</th>
              <th scope="col" style={{textAlign: 'left'}}>Blocks</th><th scope="col" style={{textAlign: 'left'}}>Changed</th><th scope="col" /></tr></thead>
            <tbody>
              {list.map((item) => (
                <tr key={item.id}>
                  <td>{item.name}</td><td>{STATUS_WORDS[item.status]}</td><td>{item.version}</td><td>{item.blocks}</td><td>{item.updated_at}</td>
                  <td><Button aria-label={`Open ${item.name}`} onClick={() => reportSelection.set({templateId: item.id})}>Open</Button></td>
                </tr>))}
            </tbody>
          </table>)}
      </Stack>
    </Box>
  );
}
TemplateList.propTypes = {client: PropTypes.object.isRequired, list: PropTypes.array.isRequired, can: PropTypes.bool, onChanged: PropTypes.func.isRequired};

export default function ReportingSurface({appId = 'reporting', client}) {
  const selection = useReportSelection();
  const reports = useMemo(() => client || new ReportClient(), [client]);
  const [list, setList] = useState({items: [], can_edit: false});
  const [catalog, setCatalog] = useState(null);
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);
  const changed = useCallback(() => reportSelection.changed(), []);
  useEffect(() => {
    let live = true;
    reports.list().then((answer) => { if (live) setList(answer); }).catch((e) => { if (live) setError(reportError(e).message); });
    return () => { live = false; };
  }, [reports, selection.changes]);
  useEffect(() => {
    let live = true;
    reports.catalog().then((answer) => { if (live) setCatalog(answer); }).catch(() => {});
    return () => { live = false; };
  }, [reports]);
  const tab = selection.tab;
  // The icon bar and menus (docs/UI_REPORTING_SCREENS.md): rebuilt when the screen, the item open or the commands the screen offers change.
  const shell = useProjectShell();
  const shellRef = useRef(shell);
  shellRef.current = shell;
  const instId = useProjectInstanceScope()?.instanceId || '';
  const available = useReportCommands();
  const handlers = {
    home: () => reportSelection.set({tab: 'home', templateId: null, reportId: null}), templates: () => reportSelection.set({tab: 'templates', templateId: null}),
    reports: () => reportSelection.set({tab: 'reports', reportId: null}), schedules: () => reportSelection.set({tab: 'schedules'}), refresh: () => reportSelection.changed(),
    customise: () => { reportSelection.set({tab: 'home'}); setTimeout(() => window.dispatchEvent(new CustomEvent(HOME_CUSTOMISE_EVENT, {detail: {moduleId: appId}})), 0); },
    toggleLeftDrawer: () => shellRef.current?.toggleLeftDrawer?.(), toggleRightDrawer: () => shellRef.current?.actionsRegistry?.execute?.('shell.right_drawer.toggle'),
    run: (name) => reportCommands.run(name),
  };
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;
  const availableKey = available.join('|');
  useEffect(() => {
    const current = shellRef.current;
    if (!current?.updateInstance || !instId) return;
    const proxy = Object.fromEntries(Object.keys(handlersRef.current).map((name) => [name, (...args) => handlersRef.current[name](...args)]));
    const set = new Set(available);
    const state = {tab, templateId: selection.templateId, reportId: selection.reportId};
    const {actions, ribbonTabs, ids} = buildReportingTiB({pfx: `reporting.${instId}`, state, available: set, handlers: proxy});
    const where = {home: gettext('Home'), templates: gettext('Templates'), reports: gettext('Reports'), schedules: gettext('Schedules')}[tab] || '';
    current.updateInstance(instId, {actions, ribbonTabs, menus: buildReportingMenus(`reporting.${instId}`, ids, set, state), ribbonMode: 'ms-grouped', useUnderTabs: true,
      renderStatus: () => <span aria-label={gettext('Status')}>{`${gettext('Reporting')} · ${where}`}</span>});
  }, [instId, tab, selection.templateId, selection.reportId, availableKey]);
  const surfaceCommands = {
    'report.new': tab === 'reports' && selection.reportId ? () => reportSelection.set({reportId: null, partKey: null}) : null,
  };
  return (
    <Box data-testid="reporting-surface">
      <CommandBinder commands={surfaceCommands} />
      <Box role="tablist" aria-label="Reporting" sx={{display: 'flex', gap: 1, padding: 1}}>
        {TABS.map(([id, label]) => (
          <Button key={id} role="tab" aria-selected={tab === id} intent={tab === id ? 'primary' : 'neutral'} onClick={() => reportSelection.set({tab: id})}>{label}</Button>))}
      </Box>
      {error ? <div role="alert" style={{padding: 8}}>{error}</div> : null}
      {tab === 'templates' && !selection.templateId ? (
        <>
          <Box sx={{padding: 2, paddingBottom: 0}}><StandardTemplates client={reports} can={list.can_edit} onChanged={changed} /></Box>
          <TemplateList client={reports} list={list.items} can={list.can_edit} onChanged={changed} />
        </>) : null}
      {tab === 'templates' && selection.templateId ? (
        <>
          <Box sx={{padding: 1}}><Button onClick={() => reportSelection.set({templateId: null})}>All templates</Button></Box>
          <StandardUpdate client={reports} templateId={selection.templateId} can={list.can_edit} onChanged={() => { changed(); setReload((n) => n + 1); }} />
          <TemplateGit client={reports} templateId={selection.templateId} can={list.can_edit} onChanged={changed} />
          <TemplateDesigner key={`${selection.templateId}-${reload}`} client={reports} templateId={selection.templateId} catalog={catalog} onChanged={changed}
            onOpen={(id) => reportSelection.set({templateId: id})} onClose={() => reportSelection.set({templateId: null})} />
        </>) : null}
      {tab === 'reports' && !selection.reportId ? <ReportsTab client={reports} templates={list.items} onChanged={changed} /> : null}
      {tab === 'reports' && selection.reportId ? <ReportEditor key={selection.reportId} client={reports} reportId={selection.reportId} onChanged={changed} onClose={() => reportSelection.set({reportId: null, partKey: null})} /> : null}
      {tab === 'schedules' ? <SchedulesTab client={reports} templates={list.items} /> : null}
      {tab === 'home' ? <ReportingHome client={reports} canEdit={list.can_edit} onChanged={changed} /> : null}
    </Box>
  );
}

ReportingSurface.propTypes = {appId: PropTypes.string, client: PropTypes.object};
