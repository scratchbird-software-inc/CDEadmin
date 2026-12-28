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

  // From the incident screen: bring the start earlier (so earlier activity joins the timeline), make the draft report, and add a follow-up action (PM-SUP-04).
  async moveIncidentStart(id, startedAt) {
    const response = await this.api.post(`${BASE}/incidents/${encodeURIComponent(id)}/start`, {started_at: startedAt});
    return response?.data?.data || null;
  }

  async draftIncidentReport(id) {
    const response = await this.api.post(`${BASE}/incidents/${encodeURIComponent(id)}/report`, {});
    return response?.data?.data || null;
  }

  async addFollowUp(id, request) {
    const response = await this.api.post(`${BASE}/incidents/${encodeURIComponent(id)}/follow-ups`, request);
    return response?.data?.data || null;
  }

  // Work items (PM-WI-01, 02): a simple local list; a follow-up is one linked to its incident.
  async workItems(status) {
    const response = await this.api.get(`${BASE}/items`, {params: status ? {status} : {}});
    return response?.data?.data || {items: [], attention: {overdue: 0, due_soon: 0, items: []}};
  }

  async createWorkItem(request) {
    const response = await this.api.post(`${BASE}/items`, request);
    return response?.data?.data || null;
  }

  async updateWorkItem(id, request) {
    const response = await this.api.put(`${BASE}/items/${encodeURIComponent(id)}`, request);
    return response?.data?.data || null;
  }

  // Runbooks linked to alert types, connections and assets (PM-SUP-01).
  async runbooks() {
    const response = await this.api.get(`${BASE}/runbooks`);
    return response?.data?.data?.items || [];
  }

  async linkRunbook(request) {
    const response = await this.api.post(`${BASE}/runbooks`, request);
    return response?.data?.data || null;
  }

  async unlinkRunbook(id) {
    const response = await this.api.delete(`${BASE}/runbooks/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  // The on-call rota (PM-SCH-02) and the handover log (PM-SUP-02).
  async onCall() {
    const response = await this.api.get(`${BASE}/on-call`);
    return response?.data?.data || {person: null, shifts: []};
  }

  async addShift(request) {
    const response = await this.api.post(`${BASE}/on-call/shifts`, request);
    return response?.data?.data || null;
  }

  async removeShift(id) {
    const response = await this.api.delete(`${BASE}/on-call/shifts/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async handover() {
    const response = await this.api.get(`${BASE}/handover`);
    return response?.data?.data || {on_call: {person: null}, entries: [], open_incidents: []};
  }

  async writeHandover(request) {
    const response = await this.api.post(`${BASE}/handover`, request);
    return response?.data?.data || null;
  }

  // System checks, runbook authoring and tracker links (system_checks.py, runbook_docs.py, trackers.py).
  async versionCurrency() {
    const response = await this.api.get(`${BASE}/systems/version-currency`);
    return response?.data?.data || {items: [], counts: {}};
  }

  async runbookDocs() {
    const response = await this.api.get(`${BASE}/runbook-docs`);
    return response?.data?.data?.items || [];
  }

  async runbookDoc(id) {
    const response = await this.api.get(`${BASE}/runbook-docs/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async addRunbookDoc(request) {
    const response = await this.api.post(`${BASE}/runbook-docs`, request);
    return response?.data?.data || null;
  }

  async saveRunbookDoc(id, request) {
    const response = await this.api.put(`${BASE}/runbook-docs/${encodeURIComponent(id)}`, request);
    return response?.data?.data || null;
  }

  async deleteRunbookDoc(id, version) {
    const response = await this.api.delete(`${BASE}/runbook-docs/${encodeURIComponent(id)}`, {params: {version}});
    return response?.data?.data || null;
  }

  async linkRunbookDoc(id, request) {
    const response = await this.api.post(`${BASE}/runbook-docs/${encodeURIComponent(id)}/link`, request);
    return response?.data?.data || null;
  }

  async trackerLinks(params = {}) {
    const response = await this.api.get(`${BASE}/trackers`, {params});
    return response?.data?.data || {items: [], providers: []};
  }

  async addTrackerLink(request) {
    const response = await this.api.post(`${BASE}/trackers`, request);
    return response?.data?.data || null;
  }

  async refreshTrackerLink(id) {
    const response = await this.api.post(`${BASE}/trackers/${encodeURIComponent(id)}/refresh`);
    return response?.data?.data || null;
  }

  async removeTrackerLink(id) {
    const response = await this.api.delete(`${BASE}/trackers/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  // Planning (planning.py, plan_ddn.py).
  async plan(params = {}) {
    const response = await this.api.get(`${BASE}/plan`, {params});
    return response?.data?.data || {items: [], dependencies: []};
  }

  async addPlanItem(request) {
    const response = await this.api.post(`${BASE}/plan`, request);
    return response?.data?.data || null;
  }

  async updatePlanItem(id, request) {
    const response = await this.api.put(`${BASE}/plan/${encodeURIComponent(id)}`, request);
    return response?.data?.data || null;
  }

  async deletePlanItem(id, version) {
    const response = await this.api.delete(`${BASE}/plan/${encodeURIComponent(id)}`, {params: {version}});
    return response?.data?.data || null;
  }

  async addPlanDependency(beforeId, afterId) {
    const response = await this.api.post(`${BASE}/plan/dependencies`, {before_id: beforeId, after_id: afterId});
    return response?.data?.data || null;
  }

  async removePlanDependency(id) {
    const response = await this.api.delete(`${BASE}/plan/dependencies/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async planView(view, params = {}) {
    const response = await this.api.get(`${BASE}/plan/ddn`, {params: {view, ...params}});
    return response?.data?.data || null;
  }

  // On-call rotations, overrides, swaps, tiers and escalation (rotations.py).
  async rotations() {
    const response = await this.api.get(`${BASE}/rotations`);
    return response?.data?.data || {items: [], tiers: []};
  }

  async addRotation(request) {
    const response = await this.api.post(`${BASE}/rotations`, request);
    return response?.data?.data || null;
  }

  async removeRotation(id) {
    const response = await this.api.delete(`${BASE}/rotations/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async rotationTimeline(id, from, to) {
    const response = await this.api.get(`${BASE}/rotations/${encodeURIComponent(id)}/timeline`, {params: {from, to}});
    return response?.data?.data || {items: [], overrides: []};
  }

  async addOverride(rotationId, request) {
    const response = await this.api.post(`${BASE}/rotations/${encodeURIComponent(rotationId)}/overrides`, request);
    return response?.data?.data || null;
  }

  async removeOverride(id) {
    const response = await this.api.delete(`${BASE}/overrides/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async swapShifts(rotationId, request) {
    const response = await this.api.post(`${BASE}/rotations/${encodeURIComponent(rotationId)}/swap`, request);
    return response?.data?.data?.items || [];
  }

  async escalationPolicies() {
    const response = await this.api.get(`${BASE}/escalation/policies`);
    return response?.data?.data?.items || [];
  }

  async addEscalationPolicy(request) {
    const response = await this.api.post(`${BASE}/escalation/policies`, request);
    return response?.data?.data || null;
  }

  async removeEscalationPolicy(id) {
    const response = await this.api.delete(`${BASE}/escalation/policies/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async incidentEscalation(incidentId) {
    const response = await this.api.get(`${BASE}/incidents/${encodeURIComponent(incidentId)}/escalation`);
    return response?.data?.data || {due: [], history: []};
  }

  async escalateIncident(incidentId) {
    const response = await this.api.post(`${BASE}/incidents/${encodeURIComponent(incidentId)}/escalate`, {});
    return response?.data?.data || {escalated: [], history: []};
  }

  // Schedules of the module's chores (scheduler.py).
  async schedules() {
    const response = await this.api.get(`${BASE}/schedules`);
    return response?.data?.data || {items: [], jobs: []};
  }

  async addSchedule(request) {
    const response = await this.api.post(`${BASE}/schedules`, request);
    return response?.data?.data || null;
  }

  async updateSchedule(id, request) {
    const response = await this.api.put(`${BASE}/schedules/${encodeURIComponent(id)}`, request);
    return response?.data?.data || null;
  }

  async removeSchedule(id) {
    const response = await this.api.delete(`${BASE}/schedules/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async runSchedule(id) {
    const response = await this.api.post(`${BASE}/schedules/${encodeURIComponent(id)}/run`);
    return response?.data?.data || null;
  }

  // Database assets and their connection's state (asset_state.py).
  async assetState(assetId) {
    const response = await this.api.get(`${BASE}/assets/${encodeURIComponent(assetId)}/state`);
    return response?.data?.data || null;
  }

  async assetConnections() {
    const response = await this.api.get(`${BASE}/asset-state/connections`);
    return response?.data?.data?.items || [];
  }

  async linkConnection(assetId, connectionId) {
    const response = await this.api.put(`${BASE}/assets/${encodeURIComponent(assetId)}/connection`, {connection_id: connectionId});
    return response?.data?.data || null;
  }

  async unlinkConnection(assetId) {
    const response = await this.api.delete(`${BASE}/assets/${encodeURIComponent(assetId)}/connection`);
    return response?.data?.data || null;
  }

  async checkAsset(assetId) {
    const response = await this.api.post(`${BASE}/assets/${encodeURIComponent(assetId)}/check`);
    return response?.data?.data || null;
  }

  async startAssets(assetIds) {
    const response = await this.api.post(`${BASE}/asset-state/start`, {asset_ids: assetIds});
    return response?.data?.data?.items || [];
  }

  // Sharing and capabilities (access.py): who a record is shared with, and what this person may do store-wide.
  async access() {
    const response = await this.api.get(`${BASE}/access/me`);
    return response?.data?.data || {capabilities: {}, labels: {}, teams: [], shared_with_me: []};
  }

  async grants(kind, id = '*') {
    const response = await this.api.get(`${BASE}/access/grants`, {params: {kind, id}});
    return response?.data?.data?.items || [];
  }

  async share(request) {
    const response = await this.api.post(`${BASE}/access/grants`, request);
    return response?.data?.data?.items || [];
  }

  async revokeShare(id) {
    const response = await this.api.delete(`${BASE}/access/grants/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  // The people directory (PM-D17): people, teams, the management tree and the sources they come from.
  async people(params = {}) {
    const response = await this.api.get(`${BASE}/people`, {params});
    return response?.data?.data?.items || [];
  }

  async person(id) {
    const response = await this.api.get(`${BASE}/people/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async addPerson(request) {
    const response = await this.api.post(`${BASE}/people`, request);
    return response?.data?.data || null;
  }

  async updatePerson(id, request) {
    const response = await this.api.put(`${BASE}/people/${encodeURIComponent(id)}`, request);
    return response?.data?.data || null;
  }

  async setManager(id, managerId, version) {
    const response = await this.api.put(`${BASE}/people/${encodeURIComponent(id)}/manager`, {manager_id: managerId || null, version});
    return response?.data?.data || null;
  }

  async managementTree(params = {}) {
    const response = await this.api.get(`${BASE}/people/tree`, {params});
    return response?.data?.data?.tree || [];
  }

  async resources(params = {}) {
    const response = await this.api.get(`${BASE}/people/resources`, {params});
    return response?.data?.data?.items || [];
  }

  async teams() {
    const response = await this.api.get(`${BASE}/teams`);
    return response?.data?.data || {items: [], tree: []};
  }

  async team(id) {
    const response = await this.api.get(`${BASE}/teams/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async addTeam(request) {
    const response = await this.api.post(`${BASE}/teams`, request);
    return response?.data?.data || null;
  }

  async updateTeam(id, request) {
    const response = await this.api.put(`${BASE}/teams/${encodeURIComponent(id)}`, request);
    return response?.data?.data || null;
  }

  async deleteTeam(id, version) {
    const response = await this.api.delete(`${BASE}/teams/${encodeURIComponent(id)}`, {params: {version}});
    return response?.data?.data || null;
  }

  async addMember(teamId, personId, role = 'member') {
    const response = await this.api.post(`${BASE}/teams/${encodeURIComponent(teamId)}/members`, {person_id: personId, role});
    return response?.data?.data || null;
  }

  async removeMember(teamId, personId) {
    const response = await this.api.delete(`${BASE}/teams/${encodeURIComponent(teamId)}/members/${encodeURIComponent(personId)}`);
    return response?.data?.data || null;
  }

  async peopleSources() {
    const response = await this.api.get(`${BASE}/people/sources`);
    return response?.data?.data?.items || [];
  }

  async addPeopleSource(request) {
    const response = await this.api.post(`${BASE}/people/sources`, request);
    return response?.data?.data || null;
  }

  async removePeopleSource(id) {
    const response = await this.api.delete(`${BASE}/people/sources/${encodeURIComponent(id)}`);
    return response?.data?.data || null;
  }

  async syncPeopleSource(id, {apply = false, fullSync} = {}) {
    const response = await this.api.post(`${BASE}/people/sources/${encodeURIComponent(id)}/sync`, {apply, full_sync: fullSync});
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

  exportUrl(typeId, format = 'csv') {
    return `${BASE}/asset_types/${encodeURIComponent(typeId)}/export.${format === 'xlsx' ? 'xlsx' : 'csv'}`;
  }
}
