/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, render} from '@testing-library/react';
import ToolBarHost from '../../../pgadmin/static/js/cdeadmin_ui/shell/ToolBarHost';
import {installToolBarBridge, publishToolBar, clearToolBar} from '../../../pgadmin/static/js/cdeadmin_ui/commands/toolBarBridge';
import {T_ACTION_STATUS} from '../../../pgadmin/static/js/cdeadmin_ui/actions/t_actions';

const mockShell = {instances: [{instanceId: 'tool-1', appId: 'data-navigator'}], updateInstance: jest.fn()};
jest.mock('../../../pgadmin/static/js/cdeadmin_ui/shell/ProjectShell', () => ({
  useProjectShell: () => mockShell,
  useProjectInstanceScope: () => ({instanceId: 'tool-1'}),
}));

describe('ToolBarHost', () => {
  let frame;
  beforeEach(() => {
    mockShell.updateInstance.mockClear();
    frame = document.createElement('iframe');
    frame.id = 'panel-1';
    document.body.appendChild(frame);
    installToolBarBridge(frame.contentWindow);
  });
  afterEach(() => frame.remove());

  // The bridge keeps its state in this module, as it would inside the tool's own frame.
  const frameBridge = () => frame.contentWindow.__cdeadminToolBar;
  const spec = (enabled) => ({
    groups: [{id: 'run', label: 'Run', items: [{id: 'start', label: 'Start', icon: 'action.play', enabled}]}],
    run: jest.fn(),
  });

  it('puts the commands a tool publishes in the icon bar of its tab, and runs them', async () => {
    const first = spec(true);
    publishToolBar(first);
    render(<ToolBarHost panelId="panel-1"><div /></ToolBarHost>);
    await act(async () => { await Promise.resolve(); });
    expect(mockShell.updateInstance).toHaveBeenCalledTimes(1);

    const patch = mockShell.updateInstance.mock.calls[0][1]({
      actions: [{id: 'tool-1.inspect'}],
      ribbonTabs: [{id: 'home', groups: [{id: 'inspect-group'}]}],
    });
    expect(patch.actions.map((a) => a.id)).toEqual(['tool-1.inspect', 'tool-1.tool.start']);
    expect(patch.actions[1].status).toBe(T_ACTION_STATUS.ENABLED);
    expect(patch.ribbonTabs[0].groups.map((g) => g.id)).toEqual(['tool-1.tool.group.run', 'inspect-group']);

    patch.actions[1].target.invoke();
    expect(first.run).toHaveBeenCalledWith('start');
    clearToolBar(first);
  });

  it('follows the tool when a command is enabled or disabled, without duplicating groups', async () => {
    const first = spec(true);
    publishToolBar(first);
    render(<ToolBarHost panelId="panel-1"><div /></ToolBarHost>);
    await act(async () => { await Promise.resolve(); });
    const second = spec(false);
    await act(async () => { publishToolBar(second); });
    expect(mockShell.updateInstance).toHaveBeenCalledTimes(2);

    const before = mockShell.updateInstance.mock.calls[0][1]({actions: [], ribbonTabs: [{id: 'home', groups: []}]});
    const after = mockShell.updateInstance.mock.calls[1][1]({actions: before.actions, ribbonTabs: before.ribbonTabs});
    expect(after.actions).toHaveLength(1);
    expect(after.actions[0].status).toBe(T_ACTION_STATUS.DISABLED);
    expect(after.ribbonTabs[0].groups).toHaveLength(1);
    expect(frameBridge()).toBeTruthy();
    clearToolBar(second);
  });
});
