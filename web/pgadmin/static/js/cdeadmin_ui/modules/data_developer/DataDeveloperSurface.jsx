/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Data Developer module's own surface (docs/DATA_DEVELOPER.md, docs/MODULE_MAP.md): Home lists the tools that already do its
// work; Test data opens the engine's own test-data dialog for a connected database (the same dialog its tools menu opens, named by its
// tools.json, so no new dialog and no engine named here); Masked copy copies tables with masking rules between connected databases.

import {useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {DataDeveloperHome} from '../../shell/home/ModuleHomes';
import {useSQLConnections} from '../../editors/SQLConnections';
import MaskedCopyWorkspace from './MaskedCopyWorkspace';
import TestDataLauncher from './TestDataLauncher';
import {MaskedCopyClient} from './maskedCopyClient';

export default function DataDeveloperSurface({appId = 'data-developer', client}) {
  const [tab, setTab] = useState('home');
  const copyClient = useMemo(() => client || new MaskedCopyClient(), [client]);
  const {entries} = useSQLConnections();
  return (
    <Box data-testid="data-developer-surface">
      <Box role="tablist" aria-label="Data Developer" sx={{display: 'flex', gap: 1, padding: 1}}>
        <Button role="tab" aria-selected={tab === 'home'} intent={tab === 'home' ? 'primary' : 'neutral'} onClick={() => setTab('home')}>Home</Button>
        <Button role="tab" aria-selected={tab === 'testdata'} intent={tab === 'testdata' ? 'primary' : 'neutral'} onClick={() => setTab('testdata')}>Test data</Button>
        <Button role="tab" aria-selected={tab === 'copy'} intent={tab === 'copy' ? 'primary' : 'neutral'} onClick={() => setTab('copy')}>Masked copy</Button>
      </Box>
      {tab === 'copy' ? <MaskedCopyWorkspace client={copyClient} connections={entries} />
        : tab === 'testdata' ? <TestDataLauncher client={copyClient} connections={entries} /> : <DataDeveloperHome connections={entries} openTab={setTab} />}
    </Box>
  );
}

DataDeveloperSurface.propTypes = {appId: PropTypes.string, client: PropTypes.object};
