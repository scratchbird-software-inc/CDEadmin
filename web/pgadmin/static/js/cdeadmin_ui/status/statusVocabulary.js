/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The one status vocabulary every module uses (docs/UI_PATTERNS.md section 8a,
// confirmed by the owner 3 December 2026). A mark is a glyph and a word, with a
// tone as the third cue; colour is never the only signal. The glyph is the same
// in every language, the word is localised, the tone is a theme token.
//
// States describe health. "Downtime" and "acknowledged" are FLAGS that a state
// can carry (a CRITICAL service can be acknowledged), not states of their own.
//
// Rules kept here so every module gets them the same way:
//   1. Unknown is never good: unknown, not checked, stale and checks-off all
//      count as UNKNOWN TIME in a report (unknownTime()).
//   2. A roll-up shows the worst state below it (rollUp()); idle, planned and
//      not-reported states are not health and are ignored by it.

import gettext from 'sources/gettext';

export const TONES = ['ok', 'warn', 'bad', 'unknown', 'neutral', 'dim'];

// rank: how bad, for roll-ups. null means "not a health state".
const STATE_TABLE = {
  ok: {glyph: '✓', tone: 'ok', rank: 1, unknownTime: false},
  warning: {glyph: '▲', tone: 'warn', rank: 4, unknownTime: false},
  failed: {glyph: '✕', tone: 'bad', rank: 6, unknownTime: false},
  unknown: {glyph: '?', tone: 'unknown', rank: 3, unknownTime: true},
  not_checked: {glyph: '…', tone: 'unknown', rank: 3, unknownTime: true},
  stale: {glyph: '?', tone: 'unknown', rank: 3, unknownTime: true},
  checks_off: {glyph: '?', tone: 'unknown', rank: 3, unknownTime: true},
  flapping: {glyph: '≈', tone: 'warn', rank: 4, unknownTime: false},
  unreachable: {glyph: '◇', tone: 'warn', rank: 5, unknownTime: false},
  idle: {glyph: '○', tone: 'dim', rank: null, unknownTime: false},
  planned: {glyph: '○', tone: 'dim', rank: null, unknownTime: false},
  not_reported: {glyph: '○', tone: 'dim', rank: null, unknownTime: false},
};

const FLAG_TABLE = {
  downtime: {glyph: '‖', tone: 'neutral'},
  acknowledged: {glyph: '✎', tone: 'neutral'},
};

// Words are looked up through gettext at call time so the locale switches
// without a restart and the extractor sees every literal.
function stateWord(id, kind) {
  switch (id) {
  case 'ok': return kind === 'host' ? gettext('UP') : gettext('OK');
  case 'warning': return gettext('WARNING');
  case 'failed': return kind === 'host' ? gettext('DOWN') : gettext('CRITICAL');
  case 'unknown': return gettext('UNKNOWN');
  case 'not_checked': return gettext('NOT CHECKED');
  case 'stale': return gettext('STALE');
  case 'checks_off': return gettext('CHECKS OFF');
  case 'flapping': return gettext('FLAPPING');
  case 'unreachable': return gettext('UNREACHABLE');
  case 'idle': return gettext('NOT AVAILABLE');
  case 'planned': return gettext('PLANNED');
  case 'not_reported': return gettext('NOT REPORTED');
  default: return gettext('UNKNOWN');
  }
}

function flagWord(id) {
  switch (id) {
  case 'downtime': return gettext('DOWNTIME');
  case 'acknowledged': return gettext('ACKNOWLEDGED');
  default: return '';
  }
}

export const STATE_IDS = Object.freeze(Object.keys(STATE_TABLE));
export const FLAG_IDS = Object.freeze(Object.keys(FLAG_TABLE));

export function isState(id) {
  return Object.prototype.hasOwnProperty.call(STATE_TABLE, id);
}

// An id Studio does not know is shown as unknown, never as good.
export function normaliseState(id) {
  return isState(id) ? id : 'unknown';
}

// kind: 'service' (default) or 'host' changes only the word (OK/UP,
// CRITICAL/DOWN); the glyph and tone are the same.
export function statusMark(id, {kind = 'service'} = {}) {
  const state = normaliseState(id);
  const row = STATE_TABLE[state];
  return {
    id: state,
    glyph: row.glyph,
    tone: row.tone,
    word: stateWord(state, kind),
    unknownTime: row.unknownTime,
  };
}

export function flagMark(id) {
  const row = FLAG_TABLE[id];
  if (!row) return null;
  return {id, glyph: row.glyph, tone: row.tone, word: flagWord(id)};
}

// Unknown time in a report: unknown, not checked, stale and checks-off are all
// counted as unknown, never as good time and never as bad time.
export function unknownTime(id) {
  return STATE_TABLE[normaliseState(id)].unknownTime;
}

// The worst state among the given ones. Idle, planned and not-reported are not
// health and are ignored; nothing to roll up is unknown, never good.
export function rollUp(ids) {
  let worst = null;
  (ids || []).forEach((raw) => {
    const id = normaliseState(raw);
    const rank = STATE_TABLE[id].rank;
    if (rank === null) return;
    if (worst === null || rank > STATE_TABLE[worst].rank) worst = id;
  });
  return worst === null ? 'unknown' : worst;
}

// Counts per state for a roll-up caption ("1 critical of 240"). Unknown ids
// are counted as unknown.
export function countStates(ids) {
  const counts = {};
  (ids || []).forEach((raw) => {
    const id = normaliseState(raw);
    counts[id] = (counts[id] || 0) + 1;
  });
  return counts;
}
