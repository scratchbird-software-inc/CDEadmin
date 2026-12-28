/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The small pure parts of the data dictionary screen (docs/DESIGN_PLANNING.md DP-DOC-01): what has been edited and not saved, which rows a filter shows, and the live tables as the host's compare wants
// them. No rule about the model lives here: the host checks every entry and every difference.

import gettext from 'sources/gettext';

export const COMMENT_ENGINES = ['postgresql', 'mysql', 'mariadb', 'firebird', 'duckdb', 'sqlite'];
export const SENSITIVITY_WORDS = {
  public: gettext('Public'), internal: gettext('Internal'), confidential: gettext('Confidential'), restricted: gettext('Restricted'), personal: gettext('Personal data'),
};
const FIELDS = ['description', 'owner', 'sensitivity'];

// The rows as the person sees them: the saved row with what has been typed since laid over it.
export function applyDraft(rows, draft) {
  return rows.map((row) => (draft[row.element_id] ? {...row, ...draft[row.element_id]} : row));
}

// How many elements differ from what is saved (typing something and typing it back is not a change).
export function countUnsaved(rows, draft) {
  return rows.filter((row) => draft[row.element_id] && FIELDS.some((f) => (draft[row.element_id][f] ?? row[f]) !== row[f])).length;
}

export function filterRows(rows, {query = '', only = 'all'} = {}) {
  const needle = String(query).trim().toLowerCase();
  return rows.filter((row) => {
    if (only === 'undescribed' && row.description) return false;
    if (only === 'unowned' && row.owner) return false;
    if (only === 'labelled' && !row.sensitivity) return false;
    if (!needle) return true;
    return [row.table, row.name, row.datatype, row.description, row.owner].some((v) => String(v || '').toLowerCase().includes(needle));
  });
}

// The live tables read through the provider (tables only, not views) as the compare takes them: a name, and each column's name, type and nullability.
export function comparable(tables) {
  return (tables || []).filter((t) => t.kind !== 'view').map((t) => ({
    name: t.name,
    columns: (t.fields || t.columns || []).map((c) => ({name: c.name, datatype: c.datatype || c.type || '', nullable: c.nullable !== false && !c.pk})),
  }));
}
