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
