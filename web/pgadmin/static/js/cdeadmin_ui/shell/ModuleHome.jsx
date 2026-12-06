/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Home page of a module that has no surfaces of its own yet (docs/MODULE_MAP.md). The launcher shows the seven modules; a
// module whose screens are not built opens here, says so, and lists the tools that already exist for its work, each with a button
// that opens it. When a module's first surface lands it replaces this page.

import PropTypes from 'prop-types';
import {Button} from '../primitives/Button';
import {Box, Stack} from '../primitives/Layout';
import {useProjectShell} from './ProjectShell';
import {translateShell} from './shellMenuI18n';

// The existing applications that do a module's work, until the module has surfaces for them (owner decision, 2026-12-06: the
// tools belong inside their module). A module with an empty list has nothing built yet.
export const MODULE_HOME_TOOLS = Object.freeze({
  'project-manager': Object.freeze(['project-explorer']),
  'health-reporter': Object.freeze([]),
  reporting: Object.freeze([]),
  'data-developer': Object.freeze(['schema-compare', 'screen-mesh-designer']),
  'design-planning': Object.freeze(['erd-designer', 'cube-designer']),
});

export default function ModuleHome({appId}) {
  const shell = useProjectShell();
  const locale = shell?.locale || 'en';
  const apps = shell?.authorizedApps || [];
  const tr = (key, text) => translateShell(locale, key, text);
  const tools = (MODULE_HOME_TOOLS[appId] || [])
    .map((id) => apps.find((app) => app.id === id))
    .filter(Boolean);
  const label = tr(`app.${appId}.label`, apps.find((app) => app.id === appId)?.label || appId);
  return (
    <Box sx={{padding: 3, maxWidth: 720}} data-testid={`module-home-${appId}`}>
      <Stack sx={{gap: 2}}>
        <h2 style={{margin: 0}}>{label}</h2>
        <p style={{margin: 0}}>{tr(`app.${appId}.hint`, '')}</p>
        <p style={{margin: 0}}>{tr('module.home.planned', 'This module is not built yet. What already exists is listed below.')}</p>
        {tools.length === 0 ? (
          <p style={{margin: 0}}>{tr('module.home.nothing', 'Nothing in this module is available yet.')}</p>
        ) : (
          <Stack sx={{gap: 1}}>
            {tools.map((tool) => {
              const toolLabel = tr(`app.${tool.id}.label`, tool.label);
              return (
                <Box key={tool.id} sx={{display: 'flex', alignItems: 'center', gap: 2}}>
                  <span style={{minWidth: 200}}>{toolLabel}</span>
                  <Button intent="primary" onClick={() => shell?.openApplication?.(tool.id)}
                    aria-label={`${tr('module.home.open', 'Open')} ${toolLabel}`}>
                    {tr('module.home.open', 'Open')}
                  </Button>
                </Box>
              );
            })}
          </Stack>
        )}
      </Stack>
    </Box>
  );
}

ModuleHome.propTypes = {appId: PropTypes.string.isRequired};
