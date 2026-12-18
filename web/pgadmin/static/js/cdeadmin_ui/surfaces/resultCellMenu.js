/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Cell menu entries of the SQL Editor result grid: Filter by Selection, Exclude by
 * Selection (EDC-06) and Show Geometry (GEO-01). Pure: the surface supplies the
 * callbacks.
 */

import gettext from 'sources/gettext';

const isStructure = (value) => value !== null && typeof value === 'object';

/** The result filter for "equal to" or "not equal to" the cell's value, or null when the value cannot be selected. */
export function selectionFilter(column, value, exclude) {
  if(!column) return null;
  if(value === null || value === undefined) {
    return {column, op: exclude ? 'not_null' : 'is_null', value: ''};
  }
  if(isStructure(value)) return null;           // JSON values and binary values have no stable text to match
  return {column, op: exclude ? 'neq_exact' : 'eq_exact', value: String(value)};
}

/** The existing filters plus the new one (an identical filter is not added twice). */
export function withFilter(filters, next) {
  const same = (f) => f.column === next.column && f.op === next.op && String(f.value ?? '') === String(next.value ?? '');
  return [...(filters || []).filter((f) => !same(f)), next];
}

/**
 * `rows[rowIndex].values[colName]` is the cell. `geometryColumns` names the result's
 * geometry columns. Returns items for the grid cell menu (possibly none).
 */
export function cellMenuItems({rows, rowIndex, colName, filters, geometryColumns, applyFilters, openGeometry}) {
  const items = [];
  const row = rows?.[rowIndex];
  if(!row || !colName) return items;
  const value = row.values?.[colName];
  const keep = selectionFilter(colName, value, false);
  const drop = selectionFilter(colName, value, true);
  if(keep) {
    items.push({id: 'filter_by_selection', label: gettext('Filter by Selection'),
      action: () => applyFilters(withFilter(filters, keep))});
    items.push({id: 'exclude_by_selection', label: gettext('Exclude by Selection'),
      action: () => applyFilters(withFilter(filters, drop))});
  }
  if((geometryColumns || []).includes(colName) && value !== null && value !== undefined) {
    items.push({id: 'show_geometry', label: gettext('Show Geometry'),
      action: () => openGeometry(colName, rowIndex)});
  }
  if(items.length) items.push({id: 'sep_cell_selection', separator: true});
  return items;
}
