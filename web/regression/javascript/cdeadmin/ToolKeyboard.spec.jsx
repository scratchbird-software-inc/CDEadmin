/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, render} from '@testing-library/react';
import {useToolKeyboard} from 'sources/cdeadmin_ui/commands/useToolKeyboard';
import {registerToolKeys} from 'sources/cdeadmin_ui/commands/toolKeys';

const mockGet = jest.fn();
jest.mock('../../../pgadmin/static/js/api_instance', () => ({
  __esModule: true,
  default: () => ({get: (...args) => mockGet(...args)}),
}));

const table = {
  schema: 'cdeadmin.keybindings.v1',
  bindings: [{
    id: 'debugger.step_into', label: 'Step into', scope: 'debugger', key: 'Alt+Shift+I', inherited: [], status: 'active',
    target: {kind: 'tool', tool: 'debugger', command: 'step_into', unavailable: 'Not now.'},
  }],
  retired: [],
};

function Probe({notify}) {
  useToolKeyboard(notify);
  return <div data-cdeadmin-scope="debugger" tabIndex={0} data-testid="panel" />;
}

describe('useToolKeyboard', () => {
  beforeEach(() => mockGet.mockResolvedValue({data: {success: 1, data: table}}));

  const press = async (target) => {
    const event = new KeyboardEvent('keydown', {key: 'I', code: 'KeyI', altKey: true, shiftKey: true, bubbles: true, cancelable: true});
    await act(async () => { target.dispatchEvent(event); await new Promise((r) => setTimeout(r, 0)); });
    return event;
  };

  it('runs the registered tool command for a table key pressed in the tool window', async () => {
    const run = jest.fn();
    const off = registerToolKeys('debugger', {step_into: {run, enabled: () => true}});
    const {getByTestId} = render(<Probe notify={jest.fn()} />);
    await act(async () => { await Promise.resolve(); });
    const event = await press(getByTestId('panel'));
    expect(run).toHaveBeenCalledTimes(1);
    expect(event.defaultPrevented).toBe(true);
    off();
  });

  it('says why when the command cannot run now', async () => {
    const notify = jest.fn();
    const off = registerToolKeys('debugger', {step_into: {run: jest.fn(), enabled: () => false}});
    const {getByTestId} = render(<Probe notify={notify} />);
    await act(async () => { await Promise.resolve(); });
    await press(getByTestId('panel'));
    expect(notify).toHaveBeenCalledWith('Not now.');
    off();
  });

  it('stops listening when the tool closes', async () => {
    const run = jest.fn();
    const off = registerToolKeys('debugger', {step_into: {run, enabled: () => true}});
    const {getByTestId, unmount} = render(<Probe notify={jest.fn()} />);
    await act(async () => { await Promise.resolve(); });
    getByTestId('panel').focus();
    await press(getByTestId('panel'));
    expect(run).toHaveBeenCalledTimes(1);
    unmount();
    await press(document.body);
    expect(run).toHaveBeenCalledTimes(1);
    off();
  });
});
