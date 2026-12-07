/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Data Developer module's own surface (docs/DATA_DEVELOPER.md, docs/MODULE_MAP.md): Home lists the tools that already do its
// work; Masked copy copies tables with masking rules between connected databases. Test data generation stays on each engine's tools
// menu, reached from the object in the tree (docs/en_US/ui_unified_design.rst rules 1 and 6): this surface does not repeat it.

import {useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import ModuleHome from '../../shell/ModuleHome';
import {useSQLConnections} from '../../editors/SQLConnections';
import MaskedCopyWorkspace from './MaskedCopyWorkspace';
import {MaskedCopyClient} from './maskedCopyClient';

export default function DataDeveloperSurface({appId = 'data-developer', client}) {
  const [tab, setTab] = useState('home');
  const copyClient = useMemo(() => client || new MaskedCopyClient(), [client]);
  const {entries} = useSQLConnections();
  return (
    <Box data-testid="data-developer-surface">
      <Box role="tablist" aria-label="Data Developer" sx={{display: 'flex', gap: 1, padding: 1}}>
        <Button role="tab" aria-selected={tab === 'home'} intent={tab === 'home' ? 'primary' : 'neutral'} onClick={() => setTab('home')}>Home</Button>
        <Button role="tab" aria-selected={tab === 'copy'} intent={tab === 'copy' ? 'primary' : 'neutral'} onClick={() => setTab('copy')}>Masked copy</Button>
      </Box>
      {tab === 'copy' ? <MaskedCopyWorkspace client={copyClient} connections={entries} /> : <ModuleHome appId={appId} />}
    </Box>
  );
}

DataDeveloperSurface.propTypes = {appId: PropTypes.string, client: PropTypes.object};
