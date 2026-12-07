/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the report screens need to know about a report's parts (docs/REPORTING.md RP-D9, RP-D10): which text is generated, edited by the person or written by
// them, what a part says as plain text, and what the person may do to it. The host decides everything that matters; this only reads its answer.

export const MARKS = {generated: 'Generated', edited: 'Edited by you', written: 'Written by you'};
export const EDITABLE = ['heading', 'paragraph', 'prompt'];

export function partMark(part) {
  if (part.origin === 'written') return 'written';
  return part.edited ? 'edited' : 'generated';
}

export const effective = (part) => (part.edited ? part.edited : part.generated) || {};

export function runsText(runs) { return (runs || []).map((r) => r.text).join(''); }

// The plain text a part shows (tables and images are shown as their own controls).
export function partText(part) {
  const data = effective(part);
  if (part.kind === 'heading') return data.text || '';
  if (part.kind === 'paragraph') return runsText(data.runs);
  if (part.kind === 'prompt') return (part.edited && part.edited.text) || '';
  if (part.kind === 'gap') return data.text || '';
  return '';
}

export function editContent(part, text) {
  if (part.kind === 'paragraph') return {runs: [{text}]};
  return {text};
}

export const REPORT_STATUS_WORDS = {WIP: 'Work in progress', DRAFT: 'Draft', PENDING: 'Awaiting sign-off', APPROVED: 'Approved'};

// What may be done at this status: a pending report is not edited, an approved one starts the next version when edited (RP-D18, RP-D19).
export function canEdit(report) { return report.status === 'WIP' || report.status === 'DRAFT' || report.status === 'APPROVED'; }

export function nextStatuses(report) {
  if (report.status === 'WIP') return [['DRAFT', 'Mark as draft']];
  if (report.status === 'DRAFT') return [['PENDING', 'Send for sign-off'], ['WIP', 'Back to work in progress']];
  return [];
}

export const SEND_OUTCOME_WORDS = {
  delivered: 'Delivered', failed: 'Failed', outcome_unknown: 'Outcome unknown: check, then confirm',
  confirmed_delivered: 'Confirmed delivered', confirmed_not_delivered: 'Confirmed not delivered',
};

export function splitAddresses(text) {
  return String(text || '').split(/[\s,;]+/).map((a) => a.trim()).filter(Boolean);
}
