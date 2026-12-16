/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import '@testing-library/jest-dom';
import {withTheme} from '../fake_theme';
import SqlMacrosPanel from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlMacrosPanel';
import SqlScratchPad from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlScratchPad';
import {
  CHORDS, chordToKey, freeChords, isChord, macroEntries, macroKeymap, substituteSelection,
} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/sqlMacros';

const Macros = withTheme(SqlMacrosPanel);
const Scratch = withTheme(SqlScratchPad);
const snippets = [
  {snippet_id: 'a', title: 'Count', sql_text: 'select count(*) from $SELECTION$', scope: 'personal', engine_id: 'postgresql',
    macro: {chord: 'Alt+C', run: true}},
  {snippet_id: 'b', title: 'Plain snippet', sql_text: 'select 1', scope: 'personal'},
  {snippet_id: 'c', title: 'Imported', sql_text: 'select 2', scope: 'personal', macro: {chord: '', run: false}},
];

describe('macro helpers', () => {
  it('knows the allowed chords and maps them to editor keys', () => {
    expect(CHORDS).toHaveLength(72);
    expect(['Alt+A', 'Alt+0', 'Ctrl+Shift+Z'].every(isChord)).toBe(true);
    expect(['F5', 'Ctrl+C', 'Alt+a', 'Alt+10', 'Shift+A', ''].some(isChord)).toBe(false);
    expect(chordToKey('Alt+C')).toBe('Alt-c');
    expect(chordToKey('Ctrl+Shift+1')).toBe('Ctrl-Shift-1');
    expect(chordToKey('F5')).toBe('');
  });

  it('replaces $SELECTION$ literally, in any case, with nothing when there is no selection', () => {
    expect(substituteSelection('select * from $SELECTION$', 't1')).toBe('select * from t1');
    expect(substituteSelection('$selection$ and $Selection$', 'x')).toBe('x and x');
    expect(substituteSelection('select $SELECTION$', "a$&b$1'$'")).toBe("select a$&b$1'$'");
    expect(substituteSelection('select $SELECTION$ 1', undefined)).toBe('select  1');
  });

  it('lists macros with chords first and offers only free chords', () => {
    const entries = macroEntries(snippets);
    expect(entries.map((m) => m.id)).toEqual(['a', 'c']);
    expect(entries[1]).toMatchObject({chord: '', run: false});
    expect(freeChords(entries)).not.toContain('Alt+C');
    expect(freeChords(entries, 'a')).toContain('Alt+C');
  });

  it('binds only macros that have a chord and runs the one pressed', () => {
    const run = jest.fn();
    const map = macroKeymap(macroEntries(snippets), run);
    expect(map.map((k) => k.key)).toEqual(['Alt-c']);
    expect(map[0].run()).toBe(true);
    expect(run).toHaveBeenCalledWith(expect.objectContaining({id: 'a'}));
  });
});

describe('Macros panel', () => {
  const base = {snippets, current: {sql: 'select now()', selection: ''}, engineId: 'postgresql', disabled: false};

  it('lists macros and runs or inserts as each is set', () => {
    const onRun = jest.fn();
    render(<Macros {...base} onRun={onRun} onSave={jest.fn()} onDelete={jest.fn()} />);
    expect(screen.getByText('Count')).toBeInTheDocument();
    expect(screen.getByText('Imported')).toBeInTheDocument();
    expect(screen.queryByText('Plain snippet')).toBeNull();
    fireEvent.click(screen.getByText('Run'));
    fireEvent.click(screen.getByText('Insert'));
    expect(onRun.mock.calls.map(([m]) => m.id)).toEqual(['a', 'c']);
  });

  it('creates a macro from the editor with a free chord and saves it as a snippet with a macro object', async () => {
    const onSave = jest.fn().mockResolvedValue();
    render(<Macros {...base} onRun={jest.fn()} onSave={onSave} onDelete={jest.fn()} />);
    fireEvent.click(screen.getByText('New from editor'));
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'Now'}});
    await act(async () => { fireEvent.click(screen.getByText('Save')); });
    const saved = onSave.mock.calls[0][0];
    expect(saved).toMatchObject({title: 'Now', sql_text: 'select now()', engine_id: 'postgresql'});
    expect(saved.macro.run).toBe(true);
    expect(isChord(saved.macro.chord)).toBe(true);
    expect(saved.macro.chord).not.toBe('Alt+C');
  });

  it('starts a new macro from the selection when there is one', () => {
    render(<Macros {...base} current={{sql: 'a b', selection: 'b'}} onRun={jest.fn()} onSave={jest.fn()} onDelete={jest.fn()} />);
    fireEvent.click(screen.getByText('New from editor'));
    expect(screen.getByLabelText('SQL')).toHaveValue('b');
  });

  it('shows the host refusal, for example a taken chord, and stays in the editor', async () => {
    const onSave = jest.fn().mockRejectedValue({response: {data: {errormsg: 'Alt+C is already used by the macro "Count".'}}});
    render(<Macros {...base} onRun={jest.fn()} onSave={onSave} onDelete={jest.fn()} />);
    fireEvent.click(screen.getByText('New from editor'));
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'X'}});
    await act(async () => { fireEvent.click(screen.getByText('Save')); });
    await screen.findByText(/already used by the macro/);
    expect(screen.getByText('Save')).toBeInTheDocument();
  });

  it('deletes a macro', async () => {
    const onDelete = jest.fn().mockResolvedValue();
    render(<Macros {...base} onRun={jest.fn()} onSave={jest.fn()} onDelete={onDelete} />);
    await act(async () => { fireEvent.click(screen.getAllByText('Delete')[0]); });
    expect(onDelete).toHaveBeenCalledWith('a');
  });

  it('does not offer edit or delete for built-in items', () => {
    render(<Macros {...base} snippets={[{...snippets[0], scope: 'builtin'}]} onRun={jest.fn()} onSave={jest.fn()} onDelete={jest.fn()} />);
    expect(screen.queryByText('Delete')).toBeNull();
    expect(screen.queryByText('Edit')).toBeNull();
  });
});

describe('Scratch Pad', () => {
  beforeEach(() => window.sessionStorage.clear());

  it('keeps text per editor tab in the browser session and offers the editor actions', async () => {
    const onInsert = jest.fn(); const onReplace = jest.fn(); const onSaveSnippet = jest.fn();
    const {unmount} = render(<Scratch storageKey="tab-1" onInsert={onInsert} onReplace={onReplace} onSaveSnippet={onSaveSnippet} />);
    expect(screen.getByText('Insert at cursor')).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Scratch Pad'), {target: {value: 'note 42'}});
    fireEvent.click(screen.getByText('Insert at cursor'));
    fireEvent.click(screen.getByText('Replace query'));
    fireEvent.click(screen.getByText('Save as snippet'));
    expect(onInsert).toHaveBeenCalledWith('note 42');
    expect(onReplace).toHaveBeenCalledWith('note 42');
    expect(onSaveSnippet).toHaveBeenCalledWith('note 42');
    unmount();
    render(<Scratch storageKey="tab-1" onInsert={onInsert} onReplace={onReplace} onSaveSnippet={onSaveSnippet} />);
    expect(screen.getByLabelText('Scratch Pad')).toHaveValue('note 42');
    render(<Scratch storageKey="tab-2" onInsert={onInsert} onReplace={onReplace} onSaveSnippet={onSaveSnippet} />);
    expect(screen.getAllByLabelText('Scratch Pad')[1]).toHaveValue('');
  });

  it('clears the pad and its stored text', () => {
    render(<Scratch storageKey="tab-3" onInsert={jest.fn()} onReplace={jest.fn()} onSaveSnippet={jest.fn()} />);
    fireEvent.change(screen.getByLabelText('Scratch Pad'), {target: {value: 'x'}});
    fireEvent.click(screen.getByText('Clear'));
    expect(screen.getByLabelText('Scratch Pad')).toHaveValue('');
    expect(window.sessionStorage.getItem('scratchrobin.sql-scratch.tab-3')).toBeNull();
  });
});
