/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {useEffect, useRef} from 'react';
import PropTypes from 'prop-types';
import {T_ACTION_STATUS, T_ACTION_TARGET_KIND} from '../actions/t_actions';
import {toolBarBridgeOf} from '../commands/toolBarBridge';
import {useProjectInstanceScope, useProjectShell} from './ProjectShell';

const POLL_MS = 400;
const POLL_LIMIT = 150;

/*
 * A tool that runs in a frame of its own (the debugger) publishes its commands through the tool-bar bridge. This puts
 * them in the tabbed icon bar of the tool's tab, beside the Inspect group every tab has, so the tool carries no buttons
 * of its own. `panelId` is the id of the frame.
 */
export default function ToolBarHost({panelId, children}) {
  const shell = useProjectShell();
  const scope = useProjectInstanceScope();
  const instanceId = scope?.instanceId;
  const shellRef = useRef(shell);
  shellRef.current = shell;

  useEffect(() => {
    if(!instanceId) return undefined;
    const prefix = `${instanceId}.tool.`;
    let timer = null;
    let off = null;
    let tries = 0;
    let live = true;

    const apply = (spec, bridge) => {
      if(!live || !spec) return;
      const groups = spec.groups ?? [];
      const application = shellRef.current?.instances?.find?.((item) => item.instanceId === instanceId)?.appId;
      const actions = groups.flatMap((group) => group.items.map((item) => ({
        id: `${prefix}${item.id}`,
        icon: item.icon,
        application,
        defaultText: item.label,
        defaultHint: item.hint || item.label,
        focusScoped: true,
        ...(typeof item.checked === 'boolean' ? {checked: item.checked} : {}),
        status: item.enabled === false ? T_ACTION_STATUS.DISABLED : T_ACTION_STATUS.ENABLED,
        target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke: () => bridge.run(item.id)},
      })));
      const ribbonGroups = groups.map((group) => ({
        id: `${prefix}group.${group.id}`,
        label: group.label,
        controls: group.items.map((item) => `${prefix}${item.id}`),
      }));
      shellRef.current?.updateInstance?.(instanceId, (item) => {
        const kept = (item.actions ?? []).filter((action) => !action.id?.startsWith(prefix));
        const tabs = (item.ribbonTabs ?? []).map((tab, index) => {
          const own = (tab.groups ?? []).filter((group) => !group.id?.startsWith(prefix));
          return index === 0 ? {...tab, groups: [...ribbonGroups, ...own]} : {...tab, groups: own};
        });
        return {actions: [...kept, ...actions], ribbonTabs: tabs};
      });
    };

    const attach = () => {
      if(!live) return;
      const bridge = toolBarBridgeOf(document.getElementById(panelId)?.contentWindow);
      if(bridge) {
        off = bridge.subscribe((spec) => apply(spec, bridge));
        apply(bridge.get(), bridge);
      } else if(++tries < POLL_LIMIT) {
        timer = setTimeout(attach, POLL_MS);
      }
    };
    attach();

    return () => {
      live = false;
      clearTimeout(timer);
      off?.();
    };
  }, [instanceId, panelId]);

  return children;
}

ToolBarHost.propTypes = {
  panelId: PropTypes.string.isRequired,
  children: PropTypes.node,
};
