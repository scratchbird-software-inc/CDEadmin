/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import { act, render } from '@testing-library/react';
import '@testing-library/jest-dom';
import MockDebuggerComponent from './MockDebuggerComponent';
import EventBus from '../../../pgadmin/static/js/helpers/EventBus';
import { Results } from '../../../pgadmin/tools/debugger/static/js/components/Results';
import { DEBUGGER_EVENTS } from '../../../pgadmin/tools/debugger/static/js/DebuggerConstants';

describe('Debugger Result', () => {
  const mount = () => {
    const events = new EventBus();
    const view = render(
      <MockDebuggerComponent value={{docker: '', api: null, modal: {}, params: {}, preferences: {}}} eventsvalue={events}>
        <Results />
      </MockDebuggerComponent>
    );
    return {events, view};
  };
  const fire = async (events, name, ...args) => {
    await act(async () => { events.fireEvent(name, ...args); await Promise.resolve(); await Promise.resolve(); });
  };

  it('shows the parameters the function was called with beside its result', async () => {
    const {events, view} = mount();
    expect(view.container.querySelector('[data-test="debugger-result-params"]')).toHaveTextContent('Called without parameters');
    await fire(events, DEBUGGER_EVENTS.SET_PARAMETERS, [{name: 'a', value: '21'}, {name: 'label', value: null}]);
    await fire(events, DEBUGGER_EVENTS.SET_RESULTS, [{name: 'debug_demo_double'}], [{debug_demo_double: 42}]);
    const line = view.container.querySelector('[data-test="debugger-result-params"]');
    expect(line).toHaveTextContent('Called with: a = 21, label = NULL');
    expect(view.container).toHaveTextContent('42');
  });

  it('keeps the last parameters once the debugger stops reporting them', async () => {
    const {events, view} = mount();
    await fire(events, DEBUGGER_EVENTS.SET_PARAMETERS, [{name: 'a', value: '21'}]);
    await fire(events, DEBUGGER_EVENTS.SET_PARAMETERS, []);
    expect(view.container.querySelector('[data-test="debugger-result-params"]')).toHaveTextContent('Called with: a = 21');
  });
});
