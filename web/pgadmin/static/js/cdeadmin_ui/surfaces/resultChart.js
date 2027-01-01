/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Choices of the SQL Editor's Graph view (data_navigator_surfaces.rst GRV-01 to
 * GRV-04): which chart types, which columns may be axes, and the request the host
 * turns into an SBN chart. Pure; the host validates every request again.
 */

import gettext from 'sources/gettext';

export const ROW_NUMBER = '<Row Number>';

export function chartTypes() {
  return [
    {value: 'line', label: gettext('Line Chart')},
    {value: 'stacked_line', label: gettext('Stacked Line Chart')},
    {value: 'bar', label: gettext('Bar Chart')},
    {value: 'stacked_bar', label: gettext('Stacked Bar Chart')},
    {value: 'pie', label: gettext('Pie Chart')},
  ];
}

const isArrayColumn = (column) => {
  const native = String(column?.native_type || column?.data_type || '');
  return Boolean(column?.is_array) || native.endsWith('[]') || native.startsWith('_');
};

const isNumber = (value) => value !== null && value !== undefined && value !== '' &&
  typeof value !== 'boolean' && Number.isFinite(Number(value));

/** Columns usable as the X axis (a pie's label): not arrays, plus the row number. */
export function xAxisOptions(columns) {
  return [{value: ROW_NUMBER, label: gettext('<Row Number>')},
    ...(columns || []).filter((column) => !isArrayColumn(column))
      .map((column) => ({value: column.name, label: column.name}))];
}

/** Columns whose every non-NULL value in the loaded rows is a number (and at least one is present). */
export function yAxisOptions(columns, rows) {
  return (columns || []).filter((column) => {
    if(isArrayColumn(column)) return false;
    const present = (rows || []).map((row) => row?.values?.[column.name])
      .filter((value) => value !== null && value !== undefined);
    return present.length > 0 && present.every(isNumber);
  }).map((column) => ({value: column.name, label: column.name}));
}

/** Choices that still name a column of the new result are kept; the rest are dropped. */
export function reconcileChoices(choices, columns, rows) {
  const x = new Set(xAxisOptions(columns).map((option) => option.value));
  const y = new Set(yAxisOptions(columns, rows).map((option) => option.value));
  return {
    ...choices,
    x: x.has(choices.x) ? choices.x : '',
    y: (choices.y || []).filter((name) => y.has(name)),
  };
}

/** The host request, or null while the choices are incomplete. A pie takes one value column. */
export function chartRequest({type, x, y}) {
  const values = type === 'pie' ? (y || []).slice(0, 1) : (y || []);
  if(!type || !x || !values.length) return null;
  return {chart_type: type, x, y: values};
}
