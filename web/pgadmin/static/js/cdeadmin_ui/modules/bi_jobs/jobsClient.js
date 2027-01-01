/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const ROOT = '/cdeadmin/api/bi/jobs';

export class BIJobsClientError extends Error {
  constructor(error) {
    const response = error?.response?.data;
    super(response?.errormsg || error?.message || 'The BI job request failed.');
    this.name = 'BIJobsClientError';
    this.status = error?.response?.status ?? 0;
    this.code = response?.code || '';
    this.path = response?.path || '';
    this.cause = error;
  }
}

const seg = (value) => encodeURIComponent(String(value));
const unwrap = (response) => response?.data?.data;

async function call(fn) {
  try {
    return unwrap(await fn());
  } catch (error) {
    throw new BIJobsClientError(error);
  }
}

/** Transport for the BI job routes (pgadmin/cdeadmin/bi_jobs/routes.py). It never carries a credential. */
export class BIJobsClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  list({type, status, project, includeDeprecated = true} = {}) {
    const q = new URLSearchParams();
    if (type) q.set('type', type);
    if (status) q.set('status', status);
    if (project) q.set('project', project);
    if (!includeDeprecated) q.set('deprecated', '0');
    const suffix = q.toString() ? `?${q}` : '';
    return call(() => this.api.get(`${ROOT}${suffix}`));
  }

  create(job) { return call(() => this.api.post(ROOT, job)); }
  get(jobId) { return call(() => this.api.get(`${ROOT}/${seg(jobId)}`)); }
  update(jobId, patch) { return call(() => this.api.put(`${ROOT}/${seg(jobId)}`, patch)); }
  // Permanent delete: the job is in the trash and its exact name is given (the same rule as deletePermanently).
  remove(jobId, confirm) { return call(() => this.api.delete(`${ROOT}/${seg(jobId)}`, {params: {confirm}})); }

  setConnections(jobId, connections, expectedVersion = null) {
    return call(() => this.api.put(`${ROOT}/${seg(jobId)}/connections`,
      {connections, expected_version: expectedVersion}));
  }

  saveDatasource(jobId, datasource, expectedVersion = null) {
    return call(() => this.api.put(`${ROOT}/${seg(jobId)}/datasources/${seg(datasource.name)}`,
      {datasource, expected_version: expectedVersion}));
  }

  removeDatasource(jobId, name, expectedVersion = null) {
    return call(() => this.api.delete(`${ROOT}/${seg(jobId)}/datasources/${seg(name)}`,
      {data: {expected_version: expectedVersion}}));
  }

  saveDisplay(jobId, display, expectedVersion = null) {
    return call(() => this.api.put(`${ROOT}/${seg(jobId)}/displays`, {display, expected_version: expectedVersion}));
  }

  removeDisplay(jobId, name, expectedVersion = null) {
    return call(() => this.api.delete(`${ROOT}/${seg(jobId)}/displays/${seg(name)}`, {data: {expected_version: expectedVersion}}));
  }

  displayDdn(jobId, name, filters = {}) {
    const query = Object.keys(filters).length ? `?filters=${encodeURIComponent(JSON.stringify(filters))}` : '';
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/displays/${seg(name)}/ddn${query}`));
  }

  filterValues(jobId, name) {
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/dashboards/${seg(name)}/filter-values`));
  }

  /** Imports (or, with apply false, only checks) a Superset or Metabase export into the job; source is 'superset' or 'metabase'. */
  importBundle(jobId, source, file, connectionRef, apply = true) {
    const form = new FormData();
    form.append('bundle', file);
    form.append('connection_ref', connectionRef);
    form.append('apply', apply ? '1' : '0');
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/import/${seg(source)}`, form, {headers: {'Content-Type': 'multipart/form-data'}}));
  }

  /** The FirebirdSQL and output columns of a join definition, checked against the job; nothing is saved. */
  joinSql(jobId, datasource) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/joins/sql`, {datasource}));
  }

  /** Attaches the job to a project (an empty project detaches it).  Needs editor access to the project. */
  attachProject(jobId, projectRef) {
    return call(() => this.api.put(`${ROOT}/${seg(jobId)}/project`, {project_ref: projectRef || ''}));
  }

  /** What a project reads of the user's jobs attached to it: identity and status, never content. */
  jobsOfProject(projectRef) {
    return call(() => this.api.get(`${ROOT}/by-project/${seg(projectRef)}`));
  }

  /** Converts a project's earlier BI questions and dashboards into the job (or, with apply false, only checks). */
  convertLegacy(jobId, projectId, connectionRef, apply = true) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/convert/legacy`, {project_id: projectId, connection_ref: connectionRef, apply}));
  }

  /** The job as an export bundle for another BI tool: {filename, content_b64, size, counts, report}. */
  exportBundle(jobId, target) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/export/${seg(target)}`, {}));
  }

  /** Drill-through: the rows under a display, filtered by every active filter, not grouped. */
  // A display's rows as a file (csv, json, jsonl, xlsx, svg, pdf); the server refuses it unless the display's result policy allows the format.
  exportDisplay(jobId, name, format, filters = {}) {
    const q = new URLSearchParams({format});
    if (Object.keys(filters).length) q.set('filters', JSON.stringify(filters));
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/displays/${seg(name)}/export?${q}`));
  }

  usage(jobId, kind, name) {
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/usage?${new URLSearchParams({kind, name})}`));
  }
  compare(jobId, withJobId = null) {
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/compare${withJobId ? `?${new URLSearchParams({with: withJobId})}` : ''}`));
  }

  displayDetail(jobId, name, filters = {}, limit = 200) {
    const query = `?limit=${limit}${Object.keys(filters).length ? `&filters=${encodeURIComponent(JSON.stringify(filters))}` : ''}`;
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/displays/${seg(name)}/detail${query}`));
  }

  /** The application-wide Git default as stored, the settings in force for a job without a project, and whether the user may change them. */
  gitSettings() {
    return call(() => this.api.get(`${ROOT}/git/settings`));
  }

  saveGitSettings(settings) {
    return call(() => this.api.put(`${ROOT}/git/settings`, {settings}));
  }

  /** A project's Git settings at each scope, those in force, and what the signed-in user may change. */
  projectGit(projectRef) {
    return call(() => this.api.get(`${ROOT}/git/projects/${seg(projectRef)}`));
  }

  saveProjectGit(projectRef, scope, settings) {
    return call(() => this.api.put(`${ROOT}/git/projects/${seg(projectRef)}`, {scope, settings}));
  }

  /** The signed-in user's saved Git credentials (host, user name, kind); a secret is never returned. */
  gitCredentials() {
    return call(() => this.api.get(`${ROOT}/git/credentials`));
  }

  saveGitCredential(host, username, secret, kind = 'token') {
    return call(() => this.api.put(`${ROOT}/git/credentials`, {host, username, secret, kind}));
  }

  deleteGitCredential(host) {
    return call(() => this.api.delete(`${ROOT}/git/credentials/${seg(host)}`));
  }

  /** Clones a remote repository into a new or empty folder, on the user's request. */
  gitClone(url, folder, branch = 'main') {
    return call(() => this.api.post(`${ROOT}/git/clone`, {url, folder, branch}));
  }

  /** Brings the job back as it was at a commit of its history, as a new job; returns {job, report, counts, commit}. */
  gitRestore(jobId, commit) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/git/restore`, {commit}));
  }

  gitPull(jobId) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/git/pull`, {}));
  }

  gitPush(jobId) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/git/push`, {}));
  }

  /** Commits the job's SBN file to its repository (local only; nothing is pushed). */
  gitCommit(jobId, message = '') {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/git/commit`, {message}));
  }

  gitHistory(jobId, limit = 50) {
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/git/history?limit=${limit}`));
  }

  saveDashboard(jobId, dashboard, expectedVersion = null) {
    return call(() => this.api.put(`${ROOT}/${seg(jobId)}/dashboards`, {dashboard, expected_version: expectedVersion}));
  }

  removeDashboard(jobId, name, expectedVersion = null) {
    return call(() => this.api.delete(`${ROOT}/${seg(jobId)}/dashboards/${seg(name)}`, {data: {expected_version: expectedVersion}}));
  }

  checks(jobId) { return call(() => this.api.get(`${ROOT}/${seg(jobId)}/checks`)); }
  moveStatus(jobId, target, comment = '') {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/status`, {target, comment}));
  }
  newRevision(jobId) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/revision`, {})); }

  // The connection: catalog and preview run on the user's own open connection.
  catalog(serverId) { return call(() => this.api.post(`${ROOT}/catalog`, {server_id: serverId})); }
  columns(serverId, name) { return call(() => this.api.post(`${ROOT}/columns`, {server_id: serverId, name})); }
  // The query builder (SQ-15): for a query that runs on a connection, and for one that runs locally over the job's caches.
  remoteBuilder(serverId, request) { return call(() => this.api.post(`${ROOT}/query/remote`, {server_id: serverId, request})); }
  localBuilder(jobId, request) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/query/builder`, {request})); }

  preview(serverId, datasource, limit = 5, values = null) {
    return call(() => this.api.post(`${ROOT}/preview`, {server_id: serverId, datasource, limit, values}));
  }

  cacheStatus(jobId, name) {
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/datasources/${seg(name)}/cache`));
  }
  refresh(jobId, name, values = null) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/datasources/${seg(name)}/cache/refresh`, {values}));
  }
  rows(jobId, name, limit = 50) {
    return call(() => this.api.get(`${ROOT}/${seg(jobId)}/datasources/${seg(name)}/rows?limit=${Number(limit)}`));
  }
  write(jobId, name, kind, values) {
    return call(() => this.api.post(`${ROOT}/${seg(jobId)}/datasources/${seg(name)}/write`, {kind, values}));
  }

  // ---- library: the list, collections, tags, pins, recents, trash (docs/ANALYTICS_MODULE.md AN-LIB) ------------------------
  libraryItems({text, tag, bookmarked, collection, sort, archived = true} = {}) {
    const q = new URLSearchParams();
    if (text) q.set('text', text);
    if (tag) q.set('tag', tag);
    if (bookmarked) q.set('bookmarked', '1');
    if (collection !== undefined && collection !== null) q.set('collection', collection);
    if (sort) q.set('sort', sort);
    if (!archived) q.set('archived', '0');
    return call(() => this.api.get(`${ROOT}/library/items${q.toString() ? `?${q}` : ''}`));
  }
  // The Monitor (usage and health of Analytics) and Settings (the administrator's configuration, read only): docs/ANALYTICS_MODULE.md AN-MON-01, AN-ADM-01.
  monitor(window = '24h') { return call(() => this.api.get(`${ROOT}/monitor?window=${encodeURIComponent(window)}`)); }
  analyticsSettings() { return call(() => this.api.get(`${ROOT}/settings`)); }
  libraryOverview() { return call(() => this.api.get(`${ROOT}/library/overview`)); }
  trashList() { return call(() => this.api.get(`${ROOT}/trash`)); }
  createCollection(name, parentId = null, description = '') {
    return call(() => this.api.post(`${ROOT}/collections`, {name, parent_id: parentId, description}));
  }
  updateCollection(collectionId, patch) { return call(() => this.api.put(`${ROOT}/collections/${seg(collectionId)}`, patch)); }
  deleteCollection(collectionId) { return call(() => this.api.delete(`${ROOT}/collections/${seg(collectionId)}`)); }
  moveJob(jobId, collectionId) { return call(() => this.api.put(`${ROOT}/${seg(jobId)}/placement`, {collection_id: collectionId})); }
  renameJob(jobId, name) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/rename`, {name})); }
  duplicateJob(jobId, name = null) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/duplicate`, {name})); }
  addTag(jobId, tag) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/tags`, {tag})); }
  removeTag(jobId, tag) { return call(() => this.api.delete(`${ROOT}/${seg(jobId)}/tags/${seg(tag)}`)); }
  renameTag(oldTag, newTag) { return call(() => this.api.post(`${ROOT}/tags/rename`, {old: oldTag, new: newTag})); }
  deleteTag(tag) { return call(() => this.api.post(`${ROOT}/tags/delete`, {tag})); }
  setFlag(jobId, flag, on) { return call(() => this.api.put(`${ROOT}/${seg(jobId)}/flags`, {flag, on})); }
  opened(jobId) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/opened`, {})); }
  trashJob(jobId) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/trash`, {})); }
  restoreJob(jobId) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/restore`, {})); }
  deletePermanently(jobId, confirm) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/delete-permanently`, {confirm})); }
  emptyTrash(confirm) { return call(() => this.api.post(`${ROOT}/trash/empty`, {confirm})); }
  setTrashLimit(bytes) { return call(() => this.api.put(`${ROOT}/trash/limit`, {trash_bytes: bytes})); }

  // ---- sharing: levels, grants, inheritance, owner, principals, audit (AN-SHR). kind is 'job' or 'collection' -----------------
  _sharing(kind, id) { return kind === 'collection' ? `${ROOT}/collections/${seg(id)}` : `${ROOT}/${seg(id)}`; }
  access(kind, id) { return call(() => this.api.get(`${this._sharing(kind, id)}/access`)); }
  grants(kind, id) { return call(() => this.api.get(`${this._sharing(kind, id)}/grants`)); }
  addGrant(kind, id, principalType, principalId, level) {
    return call(() => this.api.post(`${this._sharing(kind, id)}/grants`, {principal_type: principalType, principal_id: principalId, level}));
  }
  updateGrant(kind, id, grantId, level) { return call(() => this.api.put(`${this._sharing(kind, id)}/grants/${seg(grantId)}`, {level})); }
  removeGrant(kind, id, grantId) { return call(() => this.api.delete(`${this._sharing(kind, id)}/grants/${seg(grantId)}`)); }
  setInherit(kind, id, inherit) { return call(() => this.api.put(`${this._sharing(kind, id)}/inherit`, {inherit})); }
  transferOwner(kind, id, ownerId, confirm) {
    return call(() => this.api.post(`${this._sharing(kind, id)}/owner`, {owner_id: ownerId, confirm}));
  }
  audit(kind, id) { return call(() => this.api.get(`${this._sharing(kind, id)}/audit`)); }

  // ---- delivery: alerts and subscriptions (AN-DLV) ----------------------------------------------------------------------------
  deliveryCatalog() { return call(() => this.api.get(`${ROOT}/deliveries/catalog`)); }
  deliveries(jobId) { return call(() => this.api.get(`${ROOT}/${seg(jobId)}/deliveries`)); }
  delivery(id) { return call(() => this.api.get(`${ROOT}/deliveries/${seg(id)}`)); }
  createDelivery(jobId, delivery) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/deliveries`, {delivery})); }
  updateDelivery(id, expectedRevision, delivery) { return call(() => this.api.put(`${ROOT}/deliveries/${seg(id)}`, {expected_revision: expectedRevision, delivery})); }
  removeDelivery(id) { return call(() => this.api.delete(`${ROOT}/deliveries/${seg(id)}`)); }
  switchDelivery(id, on) { return call(() => this.api.post(`${ROOT}/deliveries/${seg(id)}/switch`, {on})); }
  testDelivery(id) { return call(() => this.api.post(`${ROOT}/deliveries/${seg(id)}/test`, {})); }
  runDelivery(id) { return call(() => this.api.post(`${ROOT}/deliveries/${seg(id)}/run`, {})); }
  deliveryAction(id, action, body = {}) { return call(() => this.api.post(`${ROOT}/deliveries/${seg(id)}/${action}`, body)); }   // mute, unmute, rearm, pause, resume
  deliveryHistory(id) { return call(() => this.api.get(`${ROOT}/deliveries/${seg(id)}/history`)); }
  schedulePreview(schedule, count = 5) { return call(() => this.api.post(`${ROOT}/deliveries/schedule-preview`, {schedule, count})); }
  notifications(unreadOnly = false) { return call(() => this.api.get(`${ROOT}/deliveries/notifications${unreadOnly ? '?unread=1' : ''}`)); }
  embedCatalog() { return call(() => this.api.get(`${ROOT}/embeds/catalog`)); }
  embeds(jobId) { return call(() => this.api.get(`${ROOT}/${seg(jobId)}/embeds`)); }
  embed(id) { return call(() => this.api.get(`${ROOT}/embeds/${seg(id)}`)); }
  createEmbed(jobId, embed) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/embeds`, {embed})); }
  updateEmbed(id, expectedRevision, embed) { return call(() => this.api.put(`${ROOT}/embeds/${seg(id)}`, {expected_revision: expectedRevision, embed})); }
  removeEmbed(id) { return call(() => this.api.delete(`${ROOT}/embeds/${seg(id)}`)); }
  embedAction(id, action, body = {}) { return call(() => this.api.post(`${ROOT}/embeds/${seg(id)}/${action}`, body)); }   // enable, disable, rotate, retire-key, revoke, mint, preview
  embedStats(id, days = 7) { return call(() => this.api.get(`${ROOT}/embeds/${seg(id)}/stats?days=${days}`)); }
  publicationCatalog() { return call(() => this.api.get(`${ROOT}/publications/catalog`)); }
  publications(jobId) { return call(() => this.api.get(`${ROOT}/${seg(jobId)}/publications`)); }
  publication(id) { return call(() => this.api.get(`${ROOT}/publications/${seg(id)}`)); }
  createPublication(jobId, publication) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/publications`, {publication})); }
  updatePublication(id, expectedRevision, publication) { return call(() => this.api.put(`${ROOT}/publications/${seg(id)}`, {expected_revision: expectedRevision, publication})); }
  removePublication(id) { return call(() => this.api.delete(`${ROOT}/publications/${seg(id)}`)); }
  publicationAction(id, action) { return call(() => this.api.post(`${ROOT}/publications/${seg(id)}/${action}`, {})); }       // enable, disable
  mintDevice(id, label, days, filters) { return call(() => this.api.post(`${ROOT}/publications/${seg(id)}/devices`, {label, days, filters})); }
  revokeDevice(id, deviceId) { return call(() => this.api.delete(`${ROOT}/publications/${seg(id)}/devices/${seg(deviceId)}`)); }
  aiProviders() { return call(() => this.api.get(`${ROOT}/ai/providers`)); }
  saveAiProvider(provider) { return call(() => this.api.post(`${ROOT}/ai/providers`, {provider})); }
  removeAiProvider(id) { return call(() => this.api.delete(`${ROOT}/ai/providers/${seg(id)}`)); }
  /** The key travels in a header for this one request: it is never put in a URL or a body, and the server never stores or returns it. */
  aiDraft(jobId, body, key) { return call(() => this.api.post(`${ROOT}/${seg(jobId)}/ai/draft`, body, {headers: key ? {'X-AI-Key': key} : {}})); }
  markNotificationsRead(ids = null) { return call(() => this.api.post(`${ROOT}/deliveries/notifications/read`, {ids})); }
  principals(text = '', kinds = []) {
    const q = new URLSearchParams();
    if (text) q.set('text', text);
    kinds.forEach((k) => q.append('kind', k));
    return call(() => this.api.get(`${ROOT}/principals${q.toString() ? `?${q}` : ''}`));
  }
}
