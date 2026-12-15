/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {
  extractNodeQueryParams,
  withTreeHierarchy,
} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/ObjectDashboardSurface';

// A table of the inherited tree, as the tree hands it over: its own oid and its parent's (the schema's) id.
const table = {_type: 'table', _id: 16401, _pid: 2200, label: 'customers'};
const hierarchy = {
  server: {_type: 'server', _id: 18, label: 'Local PostgreSQL Demo'},
  database: {_type: 'database', _id: 16384, label: 'cdeadmin_demo'},
  schema: {_type: 'schema', _id: 2200, label: 'service'},
};

describe('dashboard scope of an inherited-tree node (G4)', () => {
  it('without the hierarchy the schema id is mistaken for the server id (the bug)', () => {
    expect(extractNodeQueryParams(table).server_id).toBe(2200);
  });

  it('takes the server, database and schema from the tree hierarchy', () => {
    const params = extractNodeQueryParams(withTreeHierarchy(table, hierarchy));
    expect(params.server_id).toBe(18);
    expect(params.database_target_id).toBe('16384');
    expect(params.database_name).toBe('cdeadmin_demo');
    expect(params.schema).toBe('service');
    expect(params.object_name).toBe('customers');
  });

  it('keeps the same object between renders so effects keyed on it do not re-run', () => {
    expect(withTreeHierarchy(table, hierarchy)).toBe(withTreeHierarchy(table, hierarchy));
  });

  it('leaves server nodes, provider-tree nodes and a missing hierarchy alone', () => {
    const server = {_type: 'server', _id: 18};
    const provider = {_type: 'cde_resource', server_id: 7, cde_resource_kind: 'table'};
    const carried = {_type: 'table', server_id: 7};
    expect(withTreeHierarchy(server, hierarchy)).toBe(server);
    expect(withTreeHierarchy(provider, hierarchy)).toBe(provider);
    expect(withTreeHierarchy(carried, hierarchy)).toBe(carried);
    expect(withTreeHierarchy(table, undefined)).toBe(table);
    expect(withTreeHierarchy(null, hierarchy)).toBeNull();
  });

  it('uses the catalog for a catalog object, which has no schema node', () => {
    const catalogObject = {_type: 'catalog_object', _id: 1259, _pid: 11, label: 'pg_class'};
    const scope = withTreeHierarchy(catalogObject, {
      ...hierarchy, schema: undefined, catalog: {_type: 'catalog', _id: 11, label: 'pg_catalog'},
    });
    expect(scope.schema).toBe('pg_catalog');
  });
});
