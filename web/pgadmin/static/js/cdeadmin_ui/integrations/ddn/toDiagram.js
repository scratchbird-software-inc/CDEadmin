/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// To Diagram (owner direction 2026-11-06): a database, or some of its tables and views, goes into a diagram. The host reads the catalog and
// changes the diagram's text (workspace/catalog_diagrams.py); the browser hands it the diagram and saves what comes back.

import {DDN_ASSET_SCHEMA} from './contracts.js';

export async function addToDiagram({client, post, projectId, assetId, databaseTargetId, resourceIds=null}) {
  const asset = await client.asset(projectId, assetId);
  const {format, entry, view, files} = asset.content;
  const merged = await post({action: 'catalog_diagram', request: {
    database_target_id: databaseTargetId, diagram: {format, entry, view, files},
    ...(resourceIds ? {resource_ids: resourceIds} : {}),
  }});
  const saved = await client.saveAsset(projectId, assetId, {
    schema: DDN_ASSET_SCHEMA,
    assetRef: {...asset.assetRef, assetVersion: asset.version},
    snapshot: merged.snapshot,
    ...(asset.metadata ? {metadata: asset.metadata} : {}),
  });
  return {...merged, saved, warnings: merged.warnings ?? []};
}
