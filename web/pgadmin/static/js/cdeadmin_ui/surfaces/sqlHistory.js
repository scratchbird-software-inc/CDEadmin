/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* SQL history list helpers (data_navigator_surfaces.rst HIS-01..HIS-03). Entries come from the host, newest first. */

export const STATUSES = Object.freeze(['ok', 'error', 'cancelled']);

/** Entries matching the search text (case-insensitive, in the SQL) and the status ('' for any). */
export function filterHistory(entries, search = '', status = '') {
  const needle = String(search || '').trim().toLowerCase();
  return (entries || []).filter((entry) => (!status || entry.status === status)
    && (!needle || String(entry.sql || '').toLowerCase().includes(needle)));
}

/** [{day: 'YYYY-MM-DD', entries}] in the order given, split where the local day changes. */
export function groupByDay(entries) {
  const groups = [];
  for (const entry of entries || []) {
    const when = new Date(entry.timestamp);
    const day = Number.isNaN(when.getTime()) ? '' :
      `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, '0')}-${String(when.getDate()).padStart(2, '0')}`;
    const last = groups[groups.length - 1];
    if (last && last.day === day) last.entries.push(entry);
    else groups.push({day, entries: [entry]});
  }
  return groups;
}

export function formatElapsed(ms) {
  const value = Number(ms);
  if (!Number.isFinite(value)) return '';
  return value >= 1000 ? `${(value / 1000).toFixed(2)} s` : `${Math.round(value)} ms`;
}
