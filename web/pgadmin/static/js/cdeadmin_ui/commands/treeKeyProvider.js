/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The object tree tells the keyboard dispatcher what is selected and which actions that node declares.
 * The tree registers itself here when it mounts; the shell reads it when a key is pressed, so the
 * shell never imports the tree.
 */
let provider = null;

export function setTreeKeyProvider(next) {
  provider = next;
  return () => {
    if(provider === next) provider = null;
  };
}

export const treeKeys = Object.freeze({
  selected: () => provider?.selected?.() ?? null,
  actions: (itemData, item) => provider?.actions?.(itemData, item) ?? [],
  refresh: (item) => provider?.refresh?.(item),
  openActionsMenu: (item) => provider?.openActionsMenu?.(item),
});
