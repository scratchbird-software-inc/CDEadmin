/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/work';

// What a refusal says, for a person: the host's own message, never a status code alone.
export function workErrorMessage(error) {
  return error?.response?.data?.errormsg || error?.message || 'The request failed.';
}

// Transport for pgadmin/cdeadmin/work_store/routes.py (the asset registry, PM-AST). It carries no credential.
export class WorkClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  // The person's own incidents (PM-INC): {items, states}; one with its timeline; and the steps of working it.
  async incidents(state) {
    const response = await this.api.get(`${BASE}/incidents`, {params: state ? {state} : {}});
    return response?.data?.data || {items: [], states: []};
  }

  async incident(id) {
    const response = await this.api.get(`${BASE}/incidents/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async startIncident(request) {
    const response = await this.api.post(`${BASE}/incidents`, request);
    return response?.data?.data || null;
  }

  async setIncidentState(id, state, {version, note} = {}) {
    const response = await this.api.post(`${BASE}/incidents/${encodeURIComponent(id)}/state`, {state, version, note});
    return response?.data?.data || null;
  }

  async addIncidentNote(id, text, link = false) {
    const response = await this.api.post(`${BASE}/incidents/${encodeURIComponent(id)}/notes`, {text, link});
    return response?.data?.data || null;
  }

  async setIncidentCause(id, cause) {
    const response = await this.api.post(`${BASE}/incidents/${encodeURIComponent(id)}/cause`, {cause});
    return response?.data?.data || null;
  }

  async types() {
    const response = await this.api.get(`${BASE}/asset_types`);
    return response?.data?.data || [];
  }

  // A page of assets of one type: {total, limit, offset, assets}.
  async assets(typeId, {query, status, sort = 'name', descending = false, limit = 100, offset = 0, filters = {}} = {}) {
    const params = {sort, limit, offset};
    if (query) params.query = query;
    if (status) params.status = status;
    if (descending) params.descending = 1;
    Object.entries(filters).forEach(([key, value]) => { if (value) params[`filter.${key}`] = value; });
    const response = await this.api.get(`${BASE}/asset_types/${encodeURIComponent(typeId)}/assets`, {params});
    return response?.data?.data || {total: 0, assets: []};
  }

  async create(typeId, name, values = {}) {
    const response = await this.api.post(`${BASE}/asset_types/${encodeURIComponent(typeId)}/assets`, {name, values});
    return response?.data?.data || null;
  }

  // `expectedVersion` is the version the person read: an asset that has moved on is refused, never overwritten.
  async update(assetId, {name, values, expectedVersion}) {
    const response = await this.api.put(`${BASE}/assets/${encodeURIComponent(assetId)}`,
      {name, values, expected_version: expectedVersion});
    return response?.data?.data || null;
  }

  async remove(assetId, expectedVersion) {
    const response = await this.api.delete(`${BASE}/assets/${encodeURIComponent(assetId)}`,
      {params: expectedVersion == null ? {} : {expected_version: expectedVersion}});
    return response?.data?.data || null;
  }

  async history(assetId) {
    const response = await this.api.get(`${BASE}/assets/${encodeURIComponent(assetId)}/history`);
    return response?.data?.data || [];
  }

  async asset(assetId) {
    const response = await this.api.get(`${BASE}/assets/${encodeURIComponent(assetId)}`);
    return response?.data?.data || null;
  }

  // What the asset points to and what points to it: {links: [...], linked_from: [...]}.
  async relationships(assetId) {
    const response = await this.api.get(`${BASE}/assets/${encodeURIComponent(assetId)}/relationships`);
    return response?.data?.data || {links: [], linked_from: []};
  }

  // Back to an earlier version: a new version that holds what that one held. The version read guards against a change since.
  async restoreVersion(assetId, version, expectedVersion) {
    const response = await this.api.post(`${BASE}/assets/${encodeURIComponent(assetId)}/restore_version`,
      {version, expected_version: expectedVersion});
    return response?.data?.data || null;
  }

  // An XLSX or ODS read into the sheets it holds and the chosen one as CSV text (values only; nothing is written).
  async readWorkbook(workbook, sheet) {
    const response = await this.api.post(`${BASE}/import/workbook`, {workbook, sheet: sheet || undefined});
    return response?.data?.data || null;
  }

  // The spreadsheet import (PM-AST-04): preview says what each row would do and writes nothing; apply writes exactly what was previewed.
  async importPreview(typeId, {csv, mapping, keyColumn, dateFormat}) {
    const response = await this.api.post(`${BASE}/asset_types/${encodeURIComponent(typeId)}/import/preview`,
      {csv, mapping, key_column: keyColumn || null, date_format: dateFormat || null});
    return response?.data?.data || null;
  }

  async importApply(typeId, {csv, mapping, keyColumn, dateFormat, digest}) {
    const response = await this.api.post(`${BASE}/asset_types/${encodeURIComponent(typeId)}/import/apply`,
      {csv, mapping, key_column: keyColumn || null, date_format: dateFormat || null, digest});
    return response?.data?.data || null;
  }

  async importBatches(typeId) {
    const response = await this.api.get(`${BASE}/asset_types/${encodeURIComponent(typeId)}/import_batches`);
    return response?.data?.data || [];
  }

  async undoImport(batchId) {
    const response = await this.api.post(`${BASE}/import_batches/${encodeURIComponent(batchId)}/undo`, {});
    return response?.data?.data || null;
  }

  async bulkPreview(typeId, assetIds, values) {
    const response = await this.api.post(`${BASE}/asset_types/${encodeURIComponent(typeId)}/bulk/preview`,
      {asset_ids: assetIds, values});
    return response?.data?.data || null;
  }

  async bulkApply(typeId, assetIds, values, expectedVersions) {
    const response = await this.api.post(`${BASE}/asset_types/${encodeURIComponent(typeId)}/bulk/apply`,
      {asset_ids: assetIds, values, expected_versions: expectedVersions});
    return response?.data?.data || null;
  }

  exportUrl(typeId) {
    return `${BASE}/asset_types/${encodeURIComponent(typeId)}/export.csv`;
  }
}
