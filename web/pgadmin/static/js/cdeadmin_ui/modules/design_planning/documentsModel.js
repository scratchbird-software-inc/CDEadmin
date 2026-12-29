/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import gettext from 'sources/gettext';

// Plain functions of the Markdown documents panel (docs/DESIGN_PLANNING.md DP-DOC-04): the asset request, the formatting buttons, and the
// path of a document. The host reads and resolves the text; nothing here parses Markdown.

export const DOCUMENT_TYPE = 'cdeadmin.markdown-document.v1';
export const DOCUMENT_FORMAT = 'scratchrobin.markdown-document@1';

export const slug = (name) => String(name || '').trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60) || 'document';

export function documentRequest(name, text, version) {
  return {
    asset_type: DOCUMENT_TYPE, schema_name: DOCUMENT_TYPE, schema_version: 1,
    name: String(name).trim(), path: `documents/${slug(name)}.md`, expected_version: version,
    content: {format: DOCUMENT_FORMAT, text}, source_control_eligible: true, editor_capable: true,
  };
}

// Each button wraps the selection (or inserts a marker) and says where the caret goes.
export const FORMATS = {
  bold: {label: gettext('Bold'), wrap: ['**', '**'], sample: 'bold'},
  italic: {label: gettext('Italic'), wrap: ['*', '*'], sample: 'italic'},
  code: {label: gettext('Code'), wrap: ['`', '`'], sample: 'code'},
  heading: {label: gettext('Heading'), prefix: '## ', sample: 'Heading'},
  bullet: {label: gettext('Bullet list'), prefix: '- ', sample: 'item'},
  number: {label: gettext('Numbered list'), prefix: '1. ', sample: 'item'},
  quote: {label: gettext('Quote'), prefix: '> ', sample: 'quote'},
  link: {label: gettext('Web link'), wrap: ['[', '](https://)'], sample: 'text'},
  table: {label: gettext('Table'), block: '| Name | Description |\n| --- | --- |\n|  |  |\n'},
};

export function applyFormat(text, start, end, id) {
  const f = FORMATS[id];
  if (!f) return {text, start, end};
  const picked = text.slice(start, end) || f.sample || '';
  let insert;
  if (f.block) insert = f.block;
  else if (f.wrap) insert = f.wrap[0] + picked + f.wrap[1];
  else insert = picked.split('\n').map((line) => f.prefix + line).join('\n');
  const next = text.slice(0, start) + insert + text.slice(end);
  const from = start + (f.wrap ? f.wrap[0].length : (f.prefix ? f.prefix.length : 0));
  return {text: next, start: from, end: f.block ? start + insert.length : from + picked.length};
}

export function insertLink(text, start, end, kind, name) {
  const insert = `[[${kind}:${name}]]`;
  return {text: text.slice(0, start) + insert + text.slice(end), start: start + insert.length, end: start + insert.length};
}

export const LINK_KINDS = ['model', 'cube', 'screen', 'question', 'dashboard', 'document', 'dictionary'];
export const PUBLISH_FORMATS = [['pdf', 'PDF'], ['docx', gettext('Word')], ['odt', 'ODT'], ['html', 'HTML'], ['markdown', gettext('Markdown')]];
