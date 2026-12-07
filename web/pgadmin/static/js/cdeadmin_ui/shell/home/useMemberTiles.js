/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The tools a module already offers (application or platform module), as Start-something tiles that open them: the same members the Applications menu lists.

import {useProjectShell} from '../ProjectShell';
import {translateShell} from '../shellMenuI18n';
import {resolveModuleMembers} from '../moduleCatalog';

export function useMemberTiles(moduleId) {
  const shell = useProjectShell();
  const locale = shell?.locale || 'en';
  const tr = (key, text) => translateShell(locale, key, text);
  return resolveModuleMembers(moduleId, {authorizedApps: shell?.authorizedApps || [], actionsRegistry: shell?.actionsRegistry,
    openApplication: shell?.openApplication, translate: tr}).map((tool) => ({id: `member-${tool.id}`, label: tool.label, hint: tool.hint, onClick: () => tool.open()}));
}
