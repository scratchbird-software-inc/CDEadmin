/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Geometry cells of a result set (data_navigator_surfaces.rst GEO-01 to GEO-04).
 * Pure decoding of what a provider returns for a geometry value (WKB/EWKB hex,
 * WKT/EWKT, GeoJSON text or object, or a base64 binary value) into GeoJSON, and
 * the DDN `geo.outline@1` workspace the shared viewer draws. No map library, no
 * tiles, no network.
 */

import {mysqlSpatialFiles} from '../integrations/ddn/mysqlSpatial';

export const MAX_GEOMETRIES = 1000;
const MAX_DEPTH = 8;
const WKT_TYPES = ['POINT', 'LINESTRING', 'POLYGON', 'MULTIPOINT', 'MULTILINESTRING',
  'MULTIPOLYGON', 'GEOMETRYCOLLECTION'];
const NAMES = {1: 'Point', 2: 'LineString', 3: 'Polygon', 4: 'MultiPoint', 5: 'MultiLineString',
  6: 'MultiPolygon', 7: 'GeometryCollection'};

/** True when the column's native type is one the language profile declares as geometry. */
export function isGeometryColumn(column, profile) {
  const declared = profile?.result_geometry?.native_types;
  if(!Array.isArray(declared) || !declared.length) return false;
  const native = String(column?.native_type || column?.data_type || column?.engine_type || '')
    .toLowerCase().replace(/\(.*$/, '').replace(/\s+/g, ' ').trim();
  return declared.some((name) => String(name).toLowerCase() === native);
}

// ---------------------------------------------------------------- WKB / EWKB
function readWkb(bytes, start, depth) {
  if(depth > MAX_DEPTH) throw new Error('Geometry collections are nested too deeply.');
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let at = start;
  const need = (count) => {
    if(at + count > bytes.byteLength) throw new Error('The geometry value is truncated.');
  };
  need(5);
  const order = bytes[at];
  if(order !== 0 && order !== 1) throw new Error('Not a geometry value (unknown byte order).');
  const little = order === 1;
  at += 1;
  let code = view.getUint32(at, little);
  at += 4;
  const hasZ = Boolean(code & 0x80000000);
  const hasM = Boolean(code & 0x40000000);
  const hasSrid = Boolean(code & 0x20000000);
  let z = hasZ, m = hasM;
  code &= 0x0fffffff;
  if(code >= 1000) {                       // ISO WKB: 1000 Z, 2000 M, 3000 ZM
    const family = Math.floor(code / 1000);
    z = z || family === 1 || family === 3;
    m = m || family === 2 || family === 3;
    code %= 1000;
  }
  let srid = 0;
  if(hasSrid) {
    need(4);
    srid = view.getUint32(at, little);
    at += 4;
  }
  if(!NAMES[code]) {
    throw new Error(`Geometry type ${code} cannot be drawn.`);
  }
  const width = 2 + (z ? 1 : 0) + (m ? 1 : 0);
  const count = () => {
    need(4);
    const n = view.getUint32(at, little);
    at += 4;
    return n;
  };
  const points = (n) => {
    need(n * width * 8);                   // checked before allocating: a hostile count cannot allocate
    const out = [];
    for(let i = 0; i < n; i += 1) {
      const x = view.getFloat64(at, little);
      const y = view.getFloat64(at + 8, little);
      at += width * 8;
      out.push([x, y]);
    }
    return out;
  };
  let coordinates;
  if(code === 1) {
    const [p] = points(1);
    coordinates = Number.isNaN(p[0]) && Number.isNaN(p[1]) ? [] : p;
  } else if(code === 2) {
    coordinates = points(count());
  } else if(code === 3) {
    const rings = count();
    need(rings * 4);
    coordinates = [];
    for(let r = 0; r < rings; r += 1) coordinates.push(points(count()));
  } else {
    const parts = count();
    need(parts * 5);
    const members = [];
    for(let i = 0; i < parts; i += 1) {
      const sub = readWkb(bytes, at, depth + 1);
      at = sub.end;
      members.push(sub.geometry);
    }
    if(code === 7) {
      return {geometry: {type: 'GeometryCollection', geometries: members}, srid, end: at};
    }
    const expected = {4: 'Point', 5: 'LineString', 6: 'Polygon'}[code];
    if(members.some((member) => member.type !== expected)) {
      throw new Error(`A ${NAMES[code]} holds only ${expected} members.`);
    }
    coordinates = members.map((member) => member.coordinates);
  }
  return {geometry: {type: NAMES[code], coordinates}, srid, end: at};
}

function hexBytes(text) {
  const clean = text.replace(/^\\x/i, '').replace(/^0x/i, '');
  if(clean.length % 2 || !/^[0-9a-fA-F]+$/.test(clean)) throw new Error('Not a hexadecimal value.');
  const out = new Uint8Array(clean.length / 2);
  for(let i = 0; i < out.length; i += 1) out[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16);
  return out;
}

function base64Bytes(text) {
  const binary = atob(text);
  const out = new Uint8Array(binary.length);
  for(let i = 0; i < binary.length; i += 1) out[i] = binary.charCodeAt(i);
  return out;
}

function decodeBinary(bytes) {
  let first;
  try {
    const found = readWkb(bytes, 0, 0);
    if(found.end === bytes.byteLength) return found;
    first = new Error('The geometry value has extra bytes after it.');
  } catch(error) {
    first = error;
  }
  // MySQL's internal form: a four-byte SRID before the WKB. When that does not fit either, the first reason stands.
  if(bytes.byteLength > 9) {
    try {
      const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
      const found = readWkb(bytes, 4, 0);
      if(found.end === bytes.byteLength) {
        found.srid = found.srid || view.getUint32(0, true);
        return found;
      }
    } catch(error) { /* not that form either */ }
  }
  throw first;
}

// ----------------------------------------------------------------- WKT / EWKT
function tokenize(text) {
  return text.match(/[A-Za-z]+|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?|[(),]/g) || [];
}

function readWkt(tokens, state, depth) {
  if(depth > MAX_DEPTH) throw new Error('Geometry collections are nested too deeply.');
  const word = String(tokens[state.at] || '').toUpperCase();
  if(!WKT_TYPES.includes(word)) throw new Error(`Unknown geometry type: ${tokens[state.at] || 'end of value'}.`);
  state.at += 1;
  while(['Z', 'M', 'ZM'].includes(String(tokens[state.at] || '').toUpperCase())) state.at += 1;
  if(String(tokens[state.at] || '').toUpperCase() === 'EMPTY') {
    state.at += 1;
    return word === 'GEOMETRYCOLLECTION'
      ? {type: 'GeometryCollection', geometries: []}
      : {type: NAMES[WKT_TYPES.indexOf(word) + 1], coordinates: []};
  }
  const expect = (token) => {
    if(tokens[state.at] !== token) throw new Error(`Expected ${token} in the geometry text.`);
    state.at += 1;
  };
  const point = () => {
    const numbers = [];
    while(state.at < tokens.length && /^[-+.\d]/.test(tokens[state.at])) {
      numbers.push(Number(tokens[state.at]));
      state.at += 1;
    }
    if(numbers.length < 2 || numbers.some((n) => !Number.isFinite(n))) throw new Error('A coordinate needs two numbers.');
    return [numbers[0], numbers[1]];
  };
  const list = (item) => {
    expect('(');
    const out = [item()];
    while(tokens[state.at] === ',') {
      state.at += 1;
      out.push(item());
    }
    expect(')');
    return out;
  };
  const ringList = () => list(() => list(point));
  switch(word) {
  case 'POINT': return {type: 'Point', coordinates: list(point)[0]};
  case 'LINESTRING': return {type: 'LineString', coordinates: list(point)};
  case 'POLYGON': return {type: 'Polygon', coordinates: ringList()};
  case 'MULTIPOINT': {
    expect('(');
    const out = [];
    do {
      if(tokens[state.at] === ',') state.at += 1;
      const wrapped = tokens[state.at] === '(';
      if(wrapped) state.at += 1;
      out.push(point());
      if(wrapped) expect(')');
    } while(tokens[state.at] === ',');
    expect(')');
    return {type: 'MultiPoint', coordinates: out};
  }
  case 'MULTILINESTRING': return {type: 'MultiLineString', coordinates: list(() => list(point))};
  case 'MULTIPOLYGON': return {type: 'MultiPolygon', coordinates: list(ringList)};
  default: {
    expect('(');
    const out = [readWkt(tokens, state, depth + 1)];
    while(tokens[state.at] === ',') {
      state.at += 1;
      out.push(readWkt(tokens, state, depth + 1));
    }
    expect(')');
    return {type: 'GeometryCollection', geometries: out};
  }
  }
}

function decodeText(text) {
  const trimmed = text.trim();
  if(!trimmed) throw new Error('The value is empty.');
  if(trimmed.startsWith('{')) {
    let parsed;
    try {
      parsed = JSON.parse(trimmed);
    } catch(error) {
      throw new Error('The value looks like GeoJSON but is not valid JSON.');
    }
    return decodeObject(parsed);
  }
  const ewkt = /^SRID\s*=\s*(\d+)\s*;\s*([\s\S]+)$/i.exec(trimmed);
  const body = ewkt ? ewkt[2] : trimmed;
  if(/^[A-Za-z]/.test(body)) {
    const tokens = tokenize(body);
    const state = {at: 0};
    const geometry = readWkt(tokens, state, 0);
    if(state.at !== tokens.length) throw new Error('Unexpected text after the geometry.');
    return {geometry, srid: ewkt ? Number(ewkt[1]) : 0};
  }
  if(/^(\\x|0x)?[0-9a-fA-F]+$/.test(body)) return decodeBinary(hexBytes(body));
  throw new Error('The value is not WKB, WKT or GeoJSON.');
}

const GEOJSON_TYPES = Object.values(NAMES);

function checkGeoJson(geometry, depth = 0) {
  if(depth > MAX_DEPTH) throw new Error('Geometry collections are nested too deeply.');
  if(!geometry || !GEOJSON_TYPES.includes(geometry.type)) throw new Error('GeoJSON needs a geometry type.');
  if(geometry.type === 'GeometryCollection') {
    if(!Array.isArray(geometry.geometries)) throw new Error('A GeometryCollection needs geometries.');
    geometry.geometries.forEach((member) => checkGeoJson(member, depth + 1));
  } else if(!Array.isArray(geometry.coordinates)) {
    throw new Error('GeoJSON geometry needs coordinates.');
  }
  return geometry;
}

function decodeObject(value) {
  if(value?.type === 'Feature') return decodeObject(value.geometry);
  const srid = Number(value?.crs?.properties?.name?.match?.(/(\d+)$/)?.[1]) || 0;
  return {geometry: checkGeoJson(value), srid};
}

/** Decode one cell into {geometry, srid} (GeoJSON geometry). Throws an Error saying why not. */
export function decodeGeometryCell(value) {
  if(value === null || value === undefined) throw new Error('NULL');
  if(typeof value === 'string') return decodeText(value);
  if(value && typeof value === 'object') {
    if(value.encoding === 'base64' && typeof value.data === 'string') return decodeBinary(base64Bytes(value.data));
    return decodeObject(value);
  }
  throw new Error('The value is not a geometry.');
}

/**
 * The geometries of one column of a result. `rows` are the grid rows (`values` by
 * column name). NULL cells are skipped silently; undecodable cells are listed.
 */
export function collectGeometries(rows, columnName, {limit = MAX_GEOMETRIES} = {}) {
  const features = [];
  const problems = [];
  let srid = 0;
  let skippedNull = 0;
  let beyondLimit = 0;
  (rows || []).forEach((row, index) => {
    const value = row?.values?.[columnName];
    if(value === null || value === undefined) {
      skippedNull += 1;
      return;
    }
    if(features.length >= limit) {
      beyondLimit += 1;
      return;
    }
    try {
      const decoded = decodeGeometryCell(value);
      if(decoded.srid && !srid) srid = decoded.srid;
      features.push({row: row.row_number ?? index + 1, geometry: decoded.geometry, srid: decoded.srid});
    } catch(error) {
      problems.push({row: row?.row_number ?? index + 1, reason: error.message});
    }
  });
  return {features, problems, srid, skippedNull, beyondLimit, limit};
}

/** The DDN workspace (`geo.outline@1`) the shared viewer draws. Null when nothing can be drawn. */
export function geometryWorkspace(features, srid) {
  if(!features.length) return null;
  const files = mysqlSpatialFiles({
    map_mode: Number(srid) === 4326 ? 'wgs84' : 'cartesian',
    rows: features.map((f) => ({id: `row ${f.row}`, map_geometry: f.geometry})),
  });
  return files ? {entry: 'spatial.ddn', view: 'spatial', files} : null;
}
