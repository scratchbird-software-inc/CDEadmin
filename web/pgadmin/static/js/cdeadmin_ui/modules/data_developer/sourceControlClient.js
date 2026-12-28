/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/data_developer/source';

// Transport for pgadmin/cdeadmin/data_developer/source_routes.py. It carries no credential: a side is a registered server and a database.
export class SourceControlClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _post(action, body) {
    const response = await this.api.post(`${BASE}/${action}`, body);
    return response?.data?.data || null;
  }

  async repositories() {
    const response = await this.api.get(`${BASE}/repositories`);
    return response?.data?.data || {repositories: [], can_write: false};
  }

  create(repository) { return this._post('create', {repository}); }

  status(repository) { return this._post('status', {repository}); }

  exportStructure(repository, side, label, commit, message) { return this._post('export', {repository, side, label, commit, message}); }

  commit(repository, message) { return this._post('commit', {repository, message}); }

  createBranch(repository, name) { return this._post('branch', {repository, name}); }

  switchBranch(repository, name) { return this._post('switch', {repository, name}); }

  tag(repository, name) { return this._post('tag', {repository, name}); }

  history(repository, path) { return this._post('history', {repository, path}); }

  diff(repository, base, target) { return this._post('diff', {repository, base, target}); }

  migrationDrift(repository, side, path) { return this._post('migrations/drift', {repository, side, path: path || undefined}); }

  migrationStatus(repository, side, sync) { return this._post('migrations/status', {repository, side, sync: sync || undefined}); }

  migrationApply(repository, body) { return this._post('migrations/apply', {repository, ...body}); }

  migration(repository, side, name, write, commit, renames) { return this._post('migration', {repository, side, name, write: write || undefined, commit: commit || undefined, renames: renames && renames.length ? renames : undefined}); }

  compareFiles(repository, left, right, path) { return this._post('compare_files', {repository, left, right, path: path || undefined}); }

  planFiles(repository, body) { return this._post('plan_files', {repository, ...body}); }

  seedExport(repository, body) { return this._post('seed/export', {repository, ...body}); }

  seedList(repository, state) { return this._post('seed/list', {repository, state: state || undefined}); }

  seedPlan(repository, body) { return this._post('seed/plan', {repository, ...body}); }

  seedApply(repository, body) { return this._post('seed/apply', {repository, ...body}); }

  deploy(repository, body) { return this._post('deploy', {repository, ...body}); }

  deploys(repository, id) { return this._post('deploys', {repository, id}); }

  setRemote(repository, url) { return this._post('remote', {repository, url}); }

  pull(repository) { return this._post('pull', {repository}); }

  push(repository) { return this._post('push', {repository}); }

  resolve(repository, path, choice, text) { return this._post('resolve', {repository, path, choice, text}); }

  finishMerge(repository) { return this._post('finish_merge', {repository}); }

  abortMerge(repository) { return this._post('abort_merge', {repository}); }

  compare(repository, side, commit, path) { return this._post('compare', {repository, side, commit: commit || undefined, path: path || undefined}); }

  file(repository, path, commit) { return this._post('file', {repository, path, commit}); }
}
