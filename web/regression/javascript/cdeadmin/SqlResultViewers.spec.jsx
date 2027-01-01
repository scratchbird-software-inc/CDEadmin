/* global Buffer */
/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import '@testing-library/jest-dom';
import {withTheme} from '../fake_theme';
import {fakeDiagramHost} from './fakeDiagramHost';
import {DesignStoreClient} from '../../../pgadmin/static/js/cdeadmin_ui/integrations/ddn/sharedDesignLibrary';
import cases from './fixtures/geometry_cases.json';
import {
  collectGeometries, decodeGeometryCell, geometryMap, isGeometryColumn,
} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/resultGeometry';
import {
  chartRequest, reconcileChoices, xAxisOptions, yAxisOptions, ROW_NUMBER,
} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/resultChart';
import {
  cellMenuItems, selectionFilter, withFilter,
} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/resultCellMenu';
import {sqlLanguageProfile} from '../../../pgadmin/static/js/cdeadmin_ui/editors/sqlLanguageProfiles';
import SqlResultChartPanel from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlResultChartPanel';
import SqlResultGeometryPanel from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlResultGeometryPanel';

const Chart = withTheme(SqlResultChartPanel);
const Geometry = withTheme(SqlResultGeometryPanel);

const columns = [
  {name: 'region', native_type: 'text'},
  {name: 'sales', native_type: 'integer'},
  {name: 'cost', native_type: 'numeric'},
  {name: 'tags', native_type: 'text[]'},
  {name: 'note', native_type: 'text'},
];
const rows = [
  {row_number: 1, values: {region: 'N', sales: 10, cost: '4.5', tags: ['a'], note: 'x'}},
  {row_number: 2, values: {region: 'S', sales: 20, cost: '5.5', tags: [], note: null}},
];

// The host draws: here it answers without drawing
let makeFigure, compile;
beforeEach(() => {
  const host = fakeDiagramHost();
  compile = jest.spyOn(DesignStoreClient.prototype, 'compileDdnScene').mockImplementation((request) => host.compileDdnScene(request));
  makeFigure = jest.spyOn(DesignStoreClient.prototype, 'makeFigure').mockResolvedValue({workspace: {
    format: 'ddn-source-workspace@1', entry: 'spatial.sbnd', view: 'spatial', files: {'spatial.sbnd': 'version sbnd_v1.00\nview "spatial" as "geo.outline@1"\n'}}});
});
afterEach(() => {compile.mockRestore(); makeFigure.mockRestore();});

describe('geometry cells (GEO-03)', () => {
  test.each(Object.entries(cases))('decodes %s from hex EWKB/WKB', (_name, c) => {
    const {geometry, srid} = decodeGeometryCell(c.hex);
    expect(geometry.type).toBe(c.type);
    expect(geometry.coordinates).toEqual(c.coordinates);
    expect(srid).toBe(c.srid);
  });

  test('decodes WKT, EWKT, GeoJSON text and object, and base64 binary', () => {
    expect(decodeGeometryCell('POINT(1 2)').geometry).toEqual({type: 'Point', coordinates: [1, 2]});
    expect(decodeGeometryCell('SRID=4326;LINESTRING(0 0, 1 1)')).toMatchObject({srid: 4326, geometry: {type: 'LineString'}});
    expect(decodeGeometryCell('POLYGON Z ((0 0 1, 4 0 1, 4 3 1, 0 0 1))').geometry.coordinates[0]).toHaveLength(4);
    expect(decodeGeometryCell('MULTIPOINT((1 1),(2 2))').geometry.coordinates).toEqual([[1, 1], [2, 2]]);
    expect(decodeGeometryCell('MULTIPOINT(1 1, 2 2)').geometry.coordinates).toEqual([[1, 1], [2, 2]]);
    expect(decodeGeometryCell('GEOMETRYCOLLECTION(POINT(1 2), LINESTRING(0 0, 1 1))').geometry.geometries).toHaveLength(2);
    expect(decodeGeometryCell('POINT EMPTY').geometry.coordinates).toEqual([]);
    expect(decodeGeometryCell('{"type":"Point","coordinates":[3,4]}').geometry.coordinates).toEqual([3, 4]);
    expect(decodeGeometryCell({type: 'Feature', geometry: {type: 'Point', coordinates: [5, 6]}}).geometry.coordinates).toEqual([5, 6]);
    const bytes = Buffer.from(cases.point_wkb.hex, 'hex');
    expect(decodeGeometryCell({encoding: 'base64', data: bytes.toString('base64')}).geometry.coordinates).toEqual([1.5, -2.5]);
    expect(decodeGeometryCell(`\\x${cases.point_wkb.hex}`).geometry.type).toBe('Point');
  });

  test('accepts MySQL internal form (SRID prefix then WKB)', () => {
    const wkb = Buffer.from(cases.point_wkb.hex, 'hex');
    const prefix = Buffer.alloc(4);
    prefix.writeUInt32LE(4326);
    const decoded = decodeGeometryCell({encoding: 'base64', data: Buffer.concat([prefix, wkb]).toString('base64')});
    expect(decoded).toMatchObject({srid: 4326, geometry: {type: 'Point', coordinates: [1.5, -2.5]}});
  });

  test('refuses what it cannot draw, saying why', () => {
    expect(() => decodeGeometryCell(cases.point_wkb.hex.slice(0, 20))).toThrow(/truncated/);
    expect(() => decodeGeometryCell('banana')).toThrow(/Unknown geometry type|not WKB, WKT or GeoJSON/);
    expect(() => decodeGeometryCell('{"type":"Nope"}')).toThrow(/geometry type/);
    expect(() => decodeGeometryCell('POINT(1)')).toThrow();
    expect(() => decodeGeometryCell('{broken')).toThrow(/not valid JSON/);
    // A hostile point count must fail before allocating, not allocate.
    const hostile = Buffer.concat([Buffer.from([1, 2, 0, 0, 0]), Buffer.from([0xff, 0xff, 0xff, 0x7f])]);
    expect(() => decodeGeometryCell(hostile.toString('hex'))).toThrow(/truncated/);
    // CircularString (WKB type 8) has no GeoJSON form.
    expect(() => decodeGeometryCell('0108000000')).toThrow(/cannot be drawn/);
  });

  test('collects a column: skips NULL, lists bad values, honours the limit', () => {
    const source = [
      {row_number: 1, values: {g: 'POINT(1 2)'}},
      {row_number: 2, values: {g: null}},
      {row_number: 3, values: {g: 'nonsense'}},
      {row_number: 4, values: {g: cases.polygon_ewkb_4326.hex}},
      {row_number: 5, values: {g: 'POINT(9 9)'}},
    ];
    const found = collectGeometries(source, 'g', {limit: 2});
    expect(found.features.map((f) => f.row)).toEqual([1, 4]);
    expect(found.problems).toEqual([{row: 3, reason: expect.stringMatching(/Unknown geometry type/)}]);
    expect(found).toMatchObject({skippedNull: 1, beyondLimit: 1, srid: 4326});
  });

  test('tells the host what to draw; nothing when there is nothing', () => {
    const found = collectGeometries([{row_number: 1, values: {g: cases.polygon_ewkb_4326.hex}}], 'g');
    expect(geometryMap(found.features, found.srid)).toEqual({map_mode: 'wgs84', rows: [{id: 'row 1', map_geometry: found.features[0].geometry}]});
    expect(geometryMap([], 0)).toBeNull();
    expect(geometryMap(found.features, 3857).map_mode).toBe('cartesian');
  });
});

describe('geometry capability is declared, not coded (GEO-02)', () => {
  test('PostgreSQL, MySQL and MariaDB declare it; other profiles do not', () => {
    const pg = sqlLanguageProfile('postgresql-sql', 'postgresql');
    expect(isGeometryColumn({native_type: 'geometry(Point,4326)'}, pg)).toBe(true);
    expect(isGeometryColumn({native_type: 'GEOGRAPHY'}, pg)).toBe(true);
    expect(isGeometryColumn({native_type: 'text'}, pg)).toBe(false);
    expect(isGeometryColumn({native_type: 'point'}, pg)).toBe(false);
    expect(isGeometryColumn({native_type: 'POLYGON'}, sqlLanguageProfile('mysql-sql', 'mysql'))).toBe(true);
    expect(isGeometryColumn({native_type: 'multipoint'}, sqlLanguageProfile('mariadb-sql', 'mariadb'))).toBe(true);
    expect(isGeometryColumn({native_type: 'geometry'}, sqlLanguageProfile('sqlite-sql', 'sqlite'))).toBe(false);
    expect(isGeometryColumn({native_type: 'geometry'}, null)).toBe(false);
  });
});

describe('graph choices (GRV-02)', () => {
  test('X offers the row number and non-array columns; Y only numeric ones with data', () => {
    expect(xAxisOptions(columns).map((o) => o.value)).toEqual([ROW_NUMBER, 'region', 'sales', 'cost', 'note']);
    expect(yAxisOptions(columns, rows).map((o) => o.value)).toEqual(['sales', 'cost']);
  });
  test('a pie takes one value; an incomplete choice makes no request', () => {
    expect(chartRequest({type: 'pie', x: 'region', y: ['sales', 'cost']})).toEqual({chart_type: 'pie', x: 'region', y: ['sales']});
    expect(chartRequest({type: 'bar', x: 'region', y: ['sales', 'cost']}).y).toEqual(['sales', 'cost']);
    expect(chartRequest({type: 'bar', x: '', y: ['sales']})).toBeNull();
    expect(chartRequest({type: 'bar', x: 'region', y: []})).toBeNull();
  });
  test('a new result keeps only choices that still name a column', () => {
    const next = reconcileChoices({type: 'line', x: 'region', y: ['sales', 'gone']}, columns.slice(1), rows);
    expect(next).toEqual({type: 'line', x: '', y: ['sales']});
  });
});

describe('graph panel hands the result to the host and the shared viewer (GRV-01)', () => {
  const chart = {files: {'result_chart.sbnd': 'version sbnd_v1.00\nview "display_view" as "chart.basic@1"\n'}, entry: 'result_chart.sbnd', view: 'display_view',
    rows_in_view: 2, rows_drawn: 2, truncated: false};
  test('Generate sends one request and shows the row count; a refusal is shown', async () => {
    const callHost = jest.fn().mockResolvedValueOnce(chart).mockRejectedValueOnce(new Error('Column cost is an array.'));
    render(<Chart columns={columns} rows={rows} resultKey="a" callHost={callHost} />);
    expect(screen.getByRole('button', {name: 'Generate'})).toBeDisabled();
    fireEvent.click(screen.getByLabelText('sales'));
    fireEvent.click(screen.getByRole('combobox', {name: /X Axis/}));
    fireEvent.click(await screen.findByRole('option', {name: 'region'}));
    fireEvent.click(screen.getByRole('button', {name: 'Generate'}));
    await waitFor(() => expect(callHost).toHaveBeenCalledWith('result_chart', {chart_type: 'line', x: 'region', y: ['sales']}));
    expect(await screen.findByText('Drawing 2 rows.')).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText('Rendering SBN view')).toBeNull());
    fireEvent.click(screen.getByRole('button', {name: 'Generate'}));
    expect(await screen.findByText('Column cost is an array.')).toBeInTheDocument();
  });
  test('says when a chart is truncated', async () => {
    const callHost = jest.fn().mockResolvedValue({...chart, rows_in_view: 900, rows_drawn: 500, truncated: true});
    render(<Chart columns={columns} rows={rows} resultKey="a" callHost={callHost} />);
    fireEvent.click(screen.getByLabelText('sales'));
    fireEvent.click(screen.getByRole('combobox', {name: /X Axis/}));
    fireEvent.click(await screen.findByRole('option', {name: ROW_NUMBER}));
    fireEvent.click(screen.getByRole('button', {name: 'Generate'}));
    expect(await screen.findByText(/Drawing 500 of 900 rows/)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText('Rendering SBN view')).toBeNull());
  });
});

describe('geometry panel', () => {
  const geoRows = [
    {row_number: 1, values: {g: cases.point_ewkb_4326.hex}},
    {row_number: 2, values: {g: 'bad'}},
    {row_number: 3, values: {g: null}},
  ];
  const settled = () => waitFor(() => expect(screen.queryByText('Rendering SBN view')).toBeNull());
  test('draws decodable values and lists the ones it could not', async () => {
    render(<Geometry rows={geoRows} geometryColumns={['g']} column="g" />);
    await settled();
    expect(screen.getByText('Drawing 1 geometries.')).toBeInTheDocument();
    expect(screen.getByText(/Row 2: Unknown geometry type: bad\./)).toBeInTheDocument();
    expect(screen.getByText('WGS 84 (SRID 4326)')).toBeInTheDocument();
    await waitFor(() => expect(document.querySelector('[src^="data:image/svg"]')).not.toBeNull());
    expect(makeFigure).toHaveBeenCalledWith('map', {map_mode: 'wgs84', rows: [{id: 'row 1', map_geometry: expect.objectContaining({type: 'Point'})}]});
  });
  test('one row only when a cell was chosen; an empty result says so', async () => {
    const {rerender} = render(<Geometry rows={geoRows} geometryColumns={['g']} column="g" rowIndex={0} />);
    await settled();
    expect(screen.getByText('Drawing 1 geometries.')).toBeInTheDocument();
    expect(screen.queryByText(/Row 2/)).toBeNull();
    rerender(<Geometry rows={geoRows} geometryColumns={[]} />);
    expect(screen.getByText('This result has no geometry column.')).toBeInTheDocument();
  });
});

describe('Filter and Exclude by Selection (EDC-06)', () => {
  test('filters carry the cell value; NULL maps to the null tests; structures offer none', () => {
    expect(selectionFilter('region', 'N', false)).toEqual({column: 'region', op: 'eq_exact', value: 'N'});
    expect(selectionFilter('region', 'N', true)).toEqual({column: 'region', op: 'neq_exact', value: 'N'});
    expect(selectionFilter('sales', 10, true)).toEqual({column: 'sales', op: 'neq_exact', value: '10'});
    expect(selectionFilter('note', null, false)).toMatchObject({op: 'is_null'});
    expect(selectionFilter('note', null, true)).toMatchObject({op: 'not_null'});
    expect(selectionFilter('tags', ['a'], false)).toBeNull();
    expect(selectionFilter('blob', {encoding: 'base64', data: 'AA=='}, true)).toBeNull();
  });
  test('adds to existing filters without duplicating', () => {
    const existing = [{column: 'sales', op: 'gt', value: '1'}, {column: 'region', op: 'neq_exact', value: 'N'}];
    expect(withFilter(existing, {column: 'region', op: 'neq_exact', value: 'N'})).toHaveLength(2);
    expect(withFilter(existing, {column: 'region', op: 'neq_exact', value: 'S'})).toHaveLength(3);
  });
  test('the cell menu offers the entries and runs them', () => {
    const applyFilters = jest.fn();
    const openGeometry = jest.fn();
    const items = cellMenuItems({rows, rowIndex: 1, colName: 'region', filters: [], geometryColumns: ['region'], applyFilters, openGeometry});
    expect(items.map((i) => i.id)).toEqual(['filter_by_selection', 'exclude_by_selection', 'show_geometry', 'sep_cell_selection']);
    items[1].action();
    expect(applyFilters).toHaveBeenCalledWith([{column: 'region', op: 'neq_exact', value: 'S'}]);
    items[2].action();
    expect(openGeometry).toHaveBeenCalledWith('region', 1);
    expect(cellMenuItems({rows, rowIndex: 0, colName: 'tags', filters: [], geometryColumns: [], applyFilters, openGeometry})).toEqual([]);
  });
});
