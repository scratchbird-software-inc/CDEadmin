/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The pieces every module's icon bar is built from (docs/UI_PATTERNS.md): reg runs a handler the surface owns; cmd runs a command a screen registered and is enabled
// only while that command is registered; wait is a control that is not built yet and says why. Controls are shown disabled with their reason, never hidden.

import {T_ACTION_STATUS, T_ACTION_TARGET_KIND} from '../../actions/t_actions';

export function makeRibbonKit({pfx, application, available, run}) {
  const actions = [];
  const have = (name) => available.has(name);
  const add = (suffix, icon, text, invoke, enabled, hint) => {
    const id = `${pfx}.${suffix}`;
    actions.push({id, icon, application, defaultText: text, defaultHint: hint || text, focusScoped: true,
      status: enabled ? T_ACTION_STATUS.ENABLED : T_ACTION_STATUS.DISABLED, target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke}});
    return id;
  };
  const reg = (suffix, icon, text, invoke, hint) => add(suffix, icon, text, invoke, true, hint);
  const cmd = (suffix, icon, text, name, hint, why) => add(suffix, icon, text, () => run(name), have(name), have(name) ? hint : why || hint);
  const wait = (suffix, icon, text, why) => add(suffix, icon, text, () => {}, false, why);
  const group = (id, label, controls) => ({id, label, controls: controls.map((control, i) => (i === 0 ? {id: control, actionId: control, size: 'large'} : control))});
  // Navigation sections (Start, Go to) and shared sections hold large buttons only (docs/UI_PATTERNS.md; owner, 2026-12-28).
  const groupLarge = (id, label, controls) => ({id, label, controls: controls.map((control) => ({id: control, actionId: control, size: 'large'}))});
  const item = (id, label, iconKey, index) => ({id, actionId: id, label, iconKey, index});
  return {actions, have, reg, cmd, wait, group, groupLarge, item};
}
