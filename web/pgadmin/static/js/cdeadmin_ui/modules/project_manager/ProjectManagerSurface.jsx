/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Project Manager module's own surface (docs/PROJECT_MANAGER.md, docs/MODULE_MAP.md). Home lists the tools that already do its
// work; Assets is the registry grid. Work, Plan, Incidents and Runbooks are not built and are not shown as tabs.

import {useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import ModuleHome from '../../shell/ModuleHome';
import AssetGrid from './AssetGrid';
import {WorkClient} from './workClient';

export default function ProjectManagerSurface({appId = 'project-manager', client}) {
  const [tab, setTab] = useState('assets');
  const work = useMemo(() => client || new WorkClient(), [client]);
  return (
    <Box data-testid="project-manager-surface">
      <Box role="tablist" aria-label="Project Manager" sx={{display: 'flex', gap: 1, padding: 1}}>
        <Button role="tab" aria-selected={tab === 'assets'} intent={tab === 'assets' ? 'primary' : 'neutral'}
          onClick={() => setTab('assets')}>Assets</Button>
        <Button role="tab" aria-selected={tab === 'home'} intent={tab === 'home' ? 'primary' : 'neutral'}
          onClick={() => setTab('home')}>Home</Button>
      </Box>
      {tab === 'assets' ? <AssetGrid client={work} /> : <ModuleHome appId={appId} />}
    </Box>
  );
}

ProjectManagerSurface.propTypes = {appId: PropTypes.string, client: PropTypes.object};
