/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Named diagrams made with the Diagrams tool (owner direction 2026-11-06). A diagram is an SBN workspace project asset whose metadata names it as a
// diagram and records its type. The host writes its first text, draws it and changes it (workspace/new_diagram.py, workspace/diagram_edit.py).

import {DDN_ASSET_SCHEMA} from './contracts.js';

export const DIAGRAM_SCHEMA = 'cdeadmin.diagram.v1';
export const DEFAULT_DIAGRAM_NOTATION = 'erd.crowfoot@1';

export function diagramName(value) {
  const name = String(value ?? '').trim();
  if(!name) throw new TypeError('A diagram needs a name.');
  return name;
}

function slug(name) {
  return name.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '').slice(0, 64) || 'diagram';
}

// crypto.randomUUID needs a secure context; a plain-HTTP server address is not one.
function randomHex() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return [...bytes].map((value) => value.toString(16).padStart(2, '0')).join('');
}

// The asset id is opaque and new. The path follows the name plus part of the
// id, because a path names one asset per project and names may repeat.
export function newDiagramAsset({projectId, name, notation=DEFAULT_DIAGRAM_NOTATION, snapshot,
  random=randomHex}) {
  const display = diagramName(name);
  const unique = random();
  const assetId = `diagram-${unique}`;
  return {
    schema: DDN_ASSET_SCHEMA,
    assetRef: {schemaVersion: 1, projectId, assetId, assetType: 'ddn-workspace',
      assetVersion: 0, path: `diagrams/${slug(display)}-${unique.slice(0, 8)}.sbnd`,
      displayName: display},
    snapshot,
    metadata: {diagram: {schema: DIAGRAM_SCHEMA, notation}},
  };
}

export function isDiagramAsset(asset) {
  return asset?.asset_type === 'ddn-workspace' &&
    asset?.metadata?.diagram?.schema === DIAGRAM_SCHEMA;
}

// Every diagram the user can open, grouped under its project.
export async function listDiagrams(client) {
  const projects = await client.listProjects();
  const states = await Promise.all(projects.map(async (project) => {
    try { return {project, state: await client.project(project.project_id)}; }
    catch(error) { return {project, error: error.message}; }
  }));
  return states.map(({project, state, error}) => ({
    project, error: error ?? '',
    diagrams: (state?.assets ?? []).filter(isDiagramAsset)
      .sort((left, right) => left.name.localeCompare(right.name)),
  }));
}

export async function createDiagram(client, host, {projectId, name, notation=DEFAULT_DIAGRAM_NOTATION, random}) {
  const snapshot = await host.newDiagram({type: notation, title: diagramName(name)});
  const payload = newDiagramAsset({projectId, name, notation, snapshot, random});
  const saved = await client.saveAsset(projectId, payload.assetRef.assetId, payload);
  return {payload, saved};
}
