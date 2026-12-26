/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, render} from '@testing-library/react';
import '@testing-library/jest-dom';
import {withTheme} from '../fake_theme';
import CodeMirror from '../../../pgadmin/static/js/components/ReactCodeMirror';

describe('shared editor commands', () => {
  it('exposes find, replace, go to line, comment and case commands to a host menu, and changes the case of the selection', async () => {
    const commandsRef = {current: null};
    let view = null;
    const Editor = withTheme(CodeMirror);
    await act(async () => {
      render(<Editor value="select abc from t" language="sql" commandsRef={commandsRef} currEditor={(v) => { view = v; }} />);
    });
    expect(Object.keys(commandsRef.current).sort()).toEqual(
      ['clear', 'find', 'gotoLine', 'lowerCase', 'replace', 'toggleCase', 'toggleComment', 'upperCase']);
    commandsRef.current.upperCase();                       // nothing selected: nothing changes
    expect(view.getValue()).toBe('select abc from t');
    view.dispatch({selection: {anchor: 7, head: 10}});
    await act(async () => { commandsRef.current.upperCase(); });
    expect(view.getValue()).toBe('select ABC from t');
    view.dispatch({selection: {anchor: 0, head: 6}});
    await act(async () => { commandsRef.current.upperCase(); });
    expect(view.getValue()).toBe('SELECT ABC from t');
    await act(async () => { commandsRef.current.lowerCase(); });
    expect(view.getValue()).toBe('select ABC from t');
    // Toggle Case (EDC-05): upper unless the selection already is upper, then lower.
    view.dispatch({selection: {anchor: 7, head: 10}});
    await act(async () => { commandsRef.current.toggleCase(); });
    expect(view.getValue()).toBe('select abc from t');
    await act(async () => { commandsRef.current.toggleCase(); });
    expect(view.getValue()).toBe('select ABC from t');
    await act(async () => { commandsRef.current.gotoLine(); });
    // Clear (the Clear Editor key): the whole text goes.
    await act(async () => { commandsRef.current.clear(); });
    expect(view.getValue()).toBe('');
  });
});
