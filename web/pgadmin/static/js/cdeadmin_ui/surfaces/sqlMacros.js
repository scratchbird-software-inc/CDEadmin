/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* Macros of the SQL Editor (docs/en_US/data_navigator_surfaces.rst MAC-01..MAC-04): a snippet with a ``macro`` object. */

const KEYS = [...'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'];
export const CHORDS = Object.freeze([
  ...KEYS.map((key) => `Alt+${key}`),
  ...KEYS.map((key) => `Ctrl+Shift+${key}`),
]);
const CHORD = /^(?:Alt\+|Ctrl\+Shift\+)[0-9A-Z]$/;

export function isChord(value) {
  return CHORD.test(String(value || ''));
}

/** The CodeMirror key name for a chord ('Alt+C' -> 'Alt-c', 'Ctrl+Shift+1' -> 'Ctrl-Shift-1'). */
export function chordToKey(chord) {
  if (!isChord(chord)) return '';
  const parts = chord.split('+');
  const key = parts.pop();
  return [...parts, key.toLowerCase()].join('-');
}

/**
 * The macro's SQL for one run: ``$SELECTION$`` (any case) becomes the selected text by literal substitution. A function replacer is
 * used on purpose: a selection holding ``$&`` or ``$1`` must come through unchanged.
 */
export function substituteSelection(sql, selection) {
  const text = String(selection ?? '');
  return String(sql ?? '').replace(/\$SELECTION\$/gi, () => text);
}

/** The macros among a snippets list, ordered by chord (those still needing one last). */
export function macroEntries(snippets) {
  return (snippets || []).filter((item) => item && item.macro && typeof item.macro === 'object')
    .map((item) => ({id: item.snippet_id, title: item.title, sql: item.sql_text, chord: item.macro.chord || '',
      run: item.macro.run !== false, scope: item.scope, engine: item.engine_id, builtin: item.scope === 'builtin',
      raw: item}))
    .sort((a, b) => (a.chord ? 0 : 1) - (b.chord ? 0 : 1) || a.chord.localeCompare(b.chord) || a.title.localeCompare(b.title));
}

/** Chords no macro holds yet. */
export function freeChords(macros, ownId = '') {
  const used = new Set(macros.filter((m) => m.id !== ownId && m.chord).map((m) => m.chord));
  return CHORDS.filter((chord) => !used.has(chord));
}

/** CodeMirror key bindings for the macros that have a chord. ``run(macro)`` does the work. */
export function macroKeymap(macros, run) {
  return macros.filter((m) => m.chord).map((m) => ({
    key: chordToKey(m.chord),
    run: () => { run(m); return true; },
  }));
}
