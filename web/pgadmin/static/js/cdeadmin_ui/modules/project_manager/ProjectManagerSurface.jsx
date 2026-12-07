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
// Incidents and Runbooks are not built and are not shown as tabs.

import {useCallback, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import ProjectManagerHome from './ProjectManagerHome';
import AssetGrid from './AssetGrid';
import AssetDetails from './AssetDetails';
import AssetImport from './AssetImport';
import {WorkClient} from './workClient';
import {useWorkSelection, workSelection} from './workSelection';

const TABS = [['home', 'Home'], ['assets', 'Assets'], ['import', 'Import']];

export default function ProjectManagerSurface({appId = 'project-manager', client}) {
  const selection = useWorkSelection();
  const [types, setTypes] = useState([]);
  const [details, setDetails] = useState(null);
  const work = useMemo(() => client || new WorkClient(), [client]);
  const tab = selection.tab;
  const type = types.find((item) => item.id === selection.typeId) || null;
  const changed = useCallback(() => workSelection.changed(), []);
  const chooseType = useCallback((id) => { workSelection.set({typeId: id}); setDetails(null); }, []);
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
            onTypesLoaded={setTypes} onOpenDetails={setDetails} />
          {details ? <Box sx={{padding: 2}}><AssetDetails key={details.id} client={work} asset={details}
            onClose={() => setDetails(null)} onChanged={changed} /></Box> : null}
        </>
      ) : null}
      {tab === 'import' ? <AssetImport client={work} type={type} onChanged={changed} /> : null}
      {tab === 'home' ? <ProjectManagerHome client={work} refreshKey={selection.changes} /> : null}
    </Box>
  );
}

ProjectManagerSurface.propTypes = {appId: PropTypes.string, client: PropTypes.object};
