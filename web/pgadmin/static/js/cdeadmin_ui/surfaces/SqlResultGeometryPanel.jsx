/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* Geometry view of the active result (data_navigator_surfaces.rst GEO-01 to GEO-04): decoded here, drawn by the shared DDN viewer. */

import PropTypes from 'prop-types';
import {useMemo} from 'react';
import gettext from 'sources/gettext';
import {Box, Stack} from '../primitives/Layout';
import {Select} from '../primitives/Choice';
import {Badge, Banner} from '../feedback/Indicators';
import {EmptyState} from '../feedback/EmptyState';
import {DDNViewerSurface} from '../integrations/ddn/DDNViewerSurface';
import {collectGeometries, geometryWorkspace} from './resultGeometry';

/**
 * `geometryColumns` are the names of the result's geometry columns; `column` the
 * one drawn; `rowIndex` (optional) restricts the drawing to one row's value.
 */
export default function SqlResultGeometryPanel({rows, geometryColumns, column, rowIndex = null, onColumnChange}) {
  const chosen = geometryColumns.includes(column) ? column : geometryColumns[0] || '';
  const found = useMemo(() => {
    const source = rowIndex !== null && rows[rowIndex] ? [rows[rowIndex]] : rows;
    return chosen ? collectGeometries(source, chosen) : null;
  }, [rows, chosen, rowIndex]);
  const workspace = useMemo(() => (found ? geometryWorkspace(found.features, found.srid) : null), [found]);

  if(!geometryColumns.length) {
    return <Box sx={{p: 1.5}}><EmptyState message={gettext('This result has no geometry column.')} /></Box>;
  }
  return <Box data-cdeadmin-qa-key="sql-surface-3b-geometry" sx={{p: 1.5, display: 'grid', gap: 1}}>
    <strong>{gettext('Geometry Viewer')}</strong>
    {geometryColumns.length > 1 && <Select label={gettext('Column')} value={chosen}
      options={geometryColumns.map((name) => ({value: name, label: name}))} onChange={onColumnChange} />}
    <Stack direction="row" gap="compact" style={{alignItems: 'center'}}>
      <Badge label={found?.srid === 4326 ? gettext('WGS 84 (SRID 4326)') : gettext('Cartesian (SRID %s)', found?.srid || 0)} status="info" />
      <span style={{fontSize: '0.74rem', opacity: 0.75}}>
        {gettext('Drawing %s geometries.', found?.features.length || 0)}
      </span>
    </Stack>
    {found?.beyondLimit > 0 && <Banner status="warning">
      {gettext('Only the first %s geometries are drawn; %s more are not.', found.limit, found.beyondLimit)}
    </Banner>}
    {found?.problems.length > 0 && <Banner status="warning">
      <div>{gettext('%s values could not be drawn:', found.problems.length)}</div>
      {found.problems.slice(0, 10).map((item) => <div key={item.row}>{gettext('Row %s: %s', item.row, item.reason)}</div>)}
    </Banner>}
    {workspace
      ? <Box style={{height: 320, overflow: 'auto'}}><DDNViewerSurface snapshot={workspace} presentation /></Box>
      : <EmptyState message={gettext('There is no geometry to draw.')} />}
  </Box>;
}

SqlResultGeometryPanel.propTypes = {
  rows: PropTypes.array.isRequired,
  geometryColumns: PropTypes.array.isRequired,
  column: PropTypes.string,
  rowIndex: PropTypes.number,
  onColumnChange: PropTypes.func,
};
