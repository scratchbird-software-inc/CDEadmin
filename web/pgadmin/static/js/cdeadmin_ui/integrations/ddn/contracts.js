/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {upgradeFileName, upgradeFiles} from './format.js';

export const DDN_ASSET_SCHEMA = 'cdeadmin.ddn-asset.v1';
export const DDN_SURFACE_SCHEMA = 'cdeadmin.ddn-surface.v1';
export const DDN_SNAPSHOT_FORMATS = Object.freeze([
  'ddn-source-workspace@1',
]);

const SAFE_ID = /^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,255}$/;
const MAX_FILES = 64;
const MAX_FILE_BYTES = 8 * 1024 * 1024;
const MAX_WORKSPACE_BYTES = 8 * 1024 * 1024;

function stableId(value, name) {
  const normalized = String(value ?? '').trim();
  if(!SAFE_ID.test(normalized)) {
    throw new TypeError(`${name} must be a stable opaque identifier.`);
  }
  return normalized;
}
function validPath(path) {
  return typeof path === 'string' && path.length > 0 && path.length <= 1024 &&
    !path.startsWith('/') && !path.includes(':') && !path.includes('\\') &&
    !path.split('/').some((part) => !part || part === '.' || part === '..' ||
      part.includes('\0'));
}

export function validateDDNFiles(value) {
  if(!value || Array.isArray(value) || typeof value !== 'object') {
    throw new TypeError('SBN files must be an object keyed by relative path.');
  }
  // Files written before the notation was renamed are read in today's form.
  const entries = Object.entries(upgradeFiles(value));
  if(entries.length === 0 || entries.length > MAX_FILES) {
    throw new TypeError(`SBN workspaces require 1-${MAX_FILES} source files.`);
  }
  let total = 0;
  const files = {};
  for(const [path, source] of entries) {
    if(!validPath(path) || !path.toLowerCase().endsWith('.sbnd')) {
      throw new TypeError(`Invalid SBN source path: ${path}`);
    }
    if(typeof source !== 'string') {
      throw new TypeError(`SBN source ${path} must be text.`);
    }
    const bytes = new TextEncoder().encode(source).byteLength;
    if(source.length > 2000000 || bytes > MAX_FILE_BYTES) {
      throw new TypeError(`SBN source ${path} exceeds its size limit.`);
    }
    total += bytes;
    if(total > MAX_WORKSPACE_BYTES) {
      throw new TypeError('SBN workspace exceeds its size limit.');
    }
    files[path] = source;
  }
  return Object.freeze(files);
}

export function validateDDNAssetRef(value) {
  if(!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new TypeError('SBN AssetRef must be an object.');
  }
  return Object.freeze({
    schemaVersion: Number(value.schemaVersion ?? 1),
    projectId: stableId(value.projectId, 'Project ID'),
    assetId: stableId(value.assetId, 'Asset ID'),
    assetType: value.assetType === 'ddn-workspace' ? value.assetType :
      (() => { throw new TypeError('SBN asset type must be ddn-workspace.'); })(),
    assetVersion: Number.isSafeInteger(value.assetVersion) &&
      value.assetVersion >= 0 ? value.assetVersion :
      (() => { throw new TypeError('Asset version must be non-negative.'); })(),
    path: String(value.path ?? ''),
    displayName: String(value.displayName ?? ''),
  });
}

export function validateDDNSnapshot(value) {
  if(!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new TypeError('SBN snapshot must be an object.');
  }
  if(!DDN_SNAPSHOT_FORMATS.includes(value.format)) {
    throw new TypeError(`Unsupported SBN snapshot format: ${value.format}. Legacy diagrams require an explicit migration; their source is retained.`);
  }
  if(value.overrides || value.layoutState) throw new TypeError('Legacy appearance state requires explicit migration into SBN source.');
  const entry = upgradeFileName(String(value.entry ?? '').trim());
  const view = String(value.view ?? '').trim();
  if(!validPath(entry) || !view) {
    throw new TypeError('SBN snapshot requires a valid entry and view.');
  }
  return Object.freeze({
    format: value.format,
    files: validateDDNFiles(value.files),
    entry,
    view,
  });
}

// Native design baselines are host storage attachments, never SBN source.
export function splitDDNAssetContent(content) {
  const sourceKeys=['format','entry','view','files'];
  const attachments={};
  for(const key of Object.keys(content || {}).filter(key=>!sourceKeys.includes(key))) {
    const value=content[key];
    if(!['firebirdDesign','mysqlDesign','mariadbDesign','duckdbDesign','sqliteDesign'].includes(key) ||
        Object.keys(attachments).length || !value || Object.keys(value).join()!=='baseline' ||
        Object.keys(value.baseline || {}).sort().join()!=='entry,files,format,view') {
      throw new TypeError('Unsupported SBN asset attachment; explicit migration is required.');
    }
    attachments[key]={baseline:validateDDNSnapshot(value.baseline)};
  }
  return {snapshot:validateDDNSnapshot(content),attachments};
}

export function ddnAssetPayload(assetRef, snapshot) {
  const source=splitDDNAssetContent(snapshot);
  return Object.freeze({
    schema: DDN_ASSET_SCHEMA,
    assetRef: validateDDNAssetRef(assetRef),
    snapshot: {...source.snapshot,...source.attachments},
  });
}
