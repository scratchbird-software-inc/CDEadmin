/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The tables, columns and keys of one registered database, read through its
// provider (the `catalog_model` endpoint action: Firebird, PostgreSQL, MariaDB,
// MySQL, SQLite and DuckDB) for the ERD designer's live-catalog import.

import getApiInstance from '../../../api_instance';

export async function readCatalogModel(endpointUrl, databaseTargetId, {api=getApiInstance()}={}) {
  if(!endpointUrl || !databaseTargetId) {
    throw new Error('Choose a registered database to read its catalog.');
  }
  let response;
  try {
    response = await api.post(endpointUrl, {
      action: 'catalog_model',
      request: {database_target_id: databaseTargetId},
    });
  } catch(error) {
    // The server says why (for example "This connection has no catalog to
    // read"); the bare "Request failed with status code 400" does not.
    const reason = error?.response?.data?.errormsg || error?.response?.data?.info;
    throw new Error(reason ? String(reason) : (error?.message || 'The database catalog could not be read.'));
  }
  const model = response?.data?.data;
  if(!model || !Array.isArray(model.tables)) {
    throw new Error('The database catalog could not be read.');
  }
  return {tables: model.tables, warnings: Array.isArray(model.warnings) ? model.warnings : [],
    engine: model.engine, database: model.database};
}
