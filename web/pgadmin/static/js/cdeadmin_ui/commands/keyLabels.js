/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {SURFACE_PREFIX, effectiveKeys} from './KeyboardDispatcher';

/*
 * The key a ribbon button or menu item shows (G-2). It is read from the shared key table, with the user's own keys on
 * top, so the label can never differ from the key that actually runs the command. The dispatcher finds a surface
 * command by `<prefix>.<instance>.<command>` and a tool command by `<instance>.tool.<command>`; the labels follow the
 * same two shapes.
 */
let source = {table: null, overrides: {}};
const PREFIXES = Object.values(SURFACE_PREFIX);

export function setKeyLabelSource(table, user = {}) {
  source = {table, overrides: user?.overrides ?? {}};
}

function bindingFor(actionId) {
  const id = String(actionId ?? '');
  return (source.table?.bindings ?? []).find((binding) => {
    if(binding.status !== 'active') return false;
    const {kind, command} = binding.target ?? {};
    if(!command) return false;
    if(kind === 'surface') return PREFIXES.some((prefix) => id.startsWith(`${prefix}.`)) && id.endsWith(`.${command}`);
    if(kind === 'tool') return id.endsWith(`.tool.${command}`);
    return false;
  });
}

/** The key label for an action id ("Alt+Shift+F"), or '' when no key runs it. */
export function keyLabelFor(actionId) {
  const binding = bindingFor(actionId);
  return binding ? (effectiveKeys(binding, source.overrides)[0] ?? '') : '';
}
