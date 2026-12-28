/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Project Manager module's own surface (docs/PROJECT_MANAGER.md, docs/MODULE_MAP.md). Assets is the registry grid with the selected
// asset's history and relationships beneath it; Import maps a spreadsheet into the chosen asset type; Home lists the tools that already
// do its work. The Work Navigator (the left drawer) and this surface share the chosen type through ``workSelection``. Work, Plan,
// Incidents is the person's own incident record; Support holds the on-call rota, the handover log, the linked runbooks and the work items.

import {useCallback, useMemo, useState} from 'react';
import gettext from 'sources/gettext';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {useProjectShell} from '../../shell/ProjectShell';
import {HOME_CUSTOMISE_EVENT} from '../../shell/home/HomePage';
import {useModuleChrome} from '../shared/useModuleChrome';
import {pmCommands, usePmCommands} from './pmCommands';
import {buildPmMenus, buildPmTiB} from './projectManagerTib';
import ProjectManagerHome from './ProjectManagerHome';
import AssetGrid from './AssetGrid';
import AssetImport from './AssetImport';
import IncidentsPanel from './IncidentsPanel';
import SupportPanel from './SupportPanel';
import PeoplePanel from './PeoplePanel';
import SchedulePanel from './SchedulePanel';
import PlanPanel from './PlanPanel';
import SystemsPanel from './SystemsPanel';
import RunbookDocsPanel from './RunbookDocsPanel';
import TrackerLinksPanel from './TrackerLinksPanel';
import RotationsPanel from './RotationsPanel';
import {WorkClient} from './workClient';
import {useWorkSelection, workSelection} from './workSelection';

const TABS = [['home', 'Home'], ['assets', 'Assets'], ['import', 'Import'], ['incidents', 'Incidents'], ['support', 'Support'], ['people', 'People'], ['plan', 'Plan'], ['systems', 'Systems'], ['schedule', 'Schedules']];

export default function ProjectManagerSurface({appId = 'project-manager', client}) {
  const selection = useWorkSelection();
  const [types, setTypes] = useState([]);
  const work = useMemo(() => client || new WorkClient(), [client]);
  const tab = selection.tab;
  const type = types.find((item) => item.id === selection.typeId) || null;
  const shell = useProjectShell();
  const available = usePmCommands();
  const handlers = {
    home: () => workSelection.set({tab: 'home'}), assets: () => workSelection.set({tab: 'assets'}), importAssets: () => workSelection.set({tab: 'import'}), incidents: () => workSelection.set({tab: 'incidents'}), support: () => workSelection.set({tab: 'support'}), people: () => workSelection.set({tab: 'people'}), plan: () => workSelection.set({tab: 'plan'}), systems: () => workSelection.set({tab: 'systems'}), schedule: () => workSelection.set({tab: 'schedule'}),
    refresh: () => workSelection.changed(),
    customise: () => { workSelection.set({tab: 'home'}); setTimeout(() => window.dispatchEvent(new CustomEvent(HOME_CUSTOMISE_EVENT, {detail: {moduleId: appId}})), 0); },
    toggleLeftDrawer: () => shell?.toggleLeftDrawer?.(), toggleRightDrawer: () => shell?.actionsRegistry?.execute?.('shell.right_drawer.toggle'),
    run: (name) => pmCommands.run(name),
  };
  const where = {home: gettext('Home'), assets: gettext('Assets'), import: gettext('Import'), incidents: gettext('Incidents'), support: gettext('Support'), people: gettext('People'), plan: gettext('Plan'), systems: gettext('Systems'), schedule: gettext('Schedules')}[tab] || '';
  useModuleChrome({
    prefix: 'project-manager', handlers, available, stateKey: tab, status: `${gettext('Project Manager')} · ${where}`,
    build: ({pfx, available: set, handlers: proxy}) => {
      const {actions, ribbonTabs, ids} = buildPmTiB({pfx, state: {tab}, available: set, handlers: proxy});
      return {actions, ribbonTabs, menus: buildPmMenus(pfx, ids, set)};
    },
  });
  const changed = useCallback(() => workSelection.changed(), []);
  // A runbook is a document or notebook of a project, kept where it is written: opening it takes the person to Design & Planning (it is linked here, never copied).
  const openRunbook = useCallback(() => shell?.openApplication?.('design-planning'), [shell]);
  const chooseType = useCallback((id) => { workSelection.set({typeId: id, asset: null}); }, []);
  return (
    <Box data-testid="project-manager-surface">
      <Box role="tablist" aria-label="Project Manager" sx={{display: 'flex', gap: 1, padding: 1}}>
        {TABS.map(([id, label]) => (
          <Button key={id} role="tab" aria-selected={tab === id} intent={tab === id ? 'primary' : 'neutral'}
            onClick={() => workSelection.set({tab: id})}>{label}</Button>
        ))}
      </Box>
      {tab === 'assets' ? (
        <>
          <AssetGrid client={work} typeId={selection.typeId} onTypeChange={chooseType} onChanged={changed}
            onTypesLoaded={setTypes} onOpenDetails={(row) => workSelection.set({asset: row})} />
        </>
      ) : null}
      {tab === 'import' ? <AssetImport client={work} type={type} onChanged={changed} /> : null}
      {tab === 'incidents' ? <IncidentsPanel client={work} onChanged={changed} onOpenRunbook={openRunbook} /> : null}
      {tab === 'support' ? <><SupportPanel client={work} onChanged={changed} onOpenRunbook={openRunbook} /><RotationsPanel client={work} /><RunbookDocsPanel client={work} /><TrackerLinksPanel client={work} /></> : null}
      {tab === 'systems' ? <SystemsPanel client={work} /> : null}
      {tab === 'plan' ? <PlanPanel client={work} onChanged={changed} /> : null}
      {tab === 'schedule' ? <SchedulePanel client={work} /> : null}
      {tab === 'people' ? <PeoplePanel client={work} onChanged={changed} /> : null}
      {tab === 'home' ? <ProjectManagerHome client={work} refreshKey={selection.changes} /> : null}
    </Box>
  );
}

ProjectManagerSurface.propTypes = {appId: PropTypes.string, client: PropTypes.object};
