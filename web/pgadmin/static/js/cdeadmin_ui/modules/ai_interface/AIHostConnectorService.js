/////////////////////////////////////////////////////////////
// CDEadmin AI connectors, host-backed.
//
// A database connector (a Data Manager connection the AI was given) lives in the host: the host holds its state,
// session, preparation and execution. This service shows the host's view of those connectors and sends lifecycle requests
// by connector id (the host reads the stored profile; the page never sends one). Connectors of any other class stay in
// the page's own connector service and are passed through unchanged.
/////////////////////////////////////////////////////////////

import {immutable, platformValue} from '../../platform/serviceUtils';

export const AI_HOST_CONNECTOR_CLASSES = Object.freeze(['database_provider']);

export class AIHostConnectorService {
  constructor({host, local}={}) {
    if(!host || typeof host.syncConnectors !== 'function') throw new TypeError(
      'The host connector service requires the AI host client.');
    if(!local || typeof local.get !== 'function') throw new TypeError(
      'The host connector service requires the page connector service for other classes.');
    this.host = host; this.local = local; this.adapters = local.adapters;
    this.views = new Map(); this.projects = new Map(); this.synced = new Set();
  }

  _isHost(id) { return this.views.has(String(id)); }
  _project(id) {
    const project = this.projects.get(String(id));
    if(!project) throw new Error(`The AI connector ${id} is not known to the host.`);
    return project;
  }
  _store(projectId, view) {
    this.views.set(view.profile.connectorId, immutable(view));
    this.projects.set(view.profile.connectorId, projectId);
    return this.views.get(view.profile.connectorId);
  }

  /** Make every connector stored in the project known to the host and show them. */
  async sync(projectId) {
    projectId = platformValue(projectId, 'AI project', 256);
    const answer = await this.host.syncConnectors(projectId);
    answer.connectors.filter((view) => AI_HOST_CONNECTOR_CLASSES.includes(view.profile.connectorClass))
      .forEach((view) => this._store(projectId, view));
    this.synced.add(projectId);
    return this.list();
  }

  /** Learn of a project once (fire and forget): its connectors appear in the list when the host answers. */
  noteProject(projectId) {
    if(!projectId || this.synced.has(projectId)) return;
    this.synced.add(projectId);
    this.sync(projectId).catch(() => this.synced.delete(projectId));
  }

  list() {
    const hosted = [...this.views.values()];
    const own = this.local.list().filter((view) => !this.views.has(view.profile.connectorId));
    return immutable([...hosted, ...own].sort((a, b) => a.profile.name.localeCompare(b.profile.name)));
  }
  get(id) { return this.views.get(String(id)) ?? this.local.get(id); }

  async _act(action, id) {
    const view = await this.host.connectorAction(action, this._project(id), String(id));
    return this._store(this._project(id), view);
  }

  /** The profile was saved as a project asset by the caller; the host reads it from there. */
  async create(profile, {projectId}={}) {
    if(AI_HOST_CONNECTOR_CLASSES.includes(profile.connectorClass)) {
      await this.sync(projectId);
      return this.get(profile.connectorId);
    }
    return this.local.create(profile);
  }
  async update(id, profile, context={}) {
    if(!this._isHost(id) && !AI_HOST_CONNECTOR_CLASSES.includes(profile.connectorClass)) return this.local.update(id, profile, context);
    const project = context.projectId ?? this._project(id);
    this.projects.set(String(id), project);
    return this._store(project, await this.host.connectorAction('update', project, String(id)));
  }
  enable(id, context={}) { return this._isHost(id) ? this._act('enable', id) : this.local.enable(id, context); }
  async test(id, context={}) {
    if(!this._isHost(id)) return this.local.test(id, context);
    const answer = await this.host.connectorAction('test', this._project(id), String(id));
    const {testResult, ...view} = answer; this._store(this._project(id), view);
    return immutable({...view, testResult});
  }
  disable(id) { return this._isHost(id) ? this._act('disable', id) : this.local.disable(id); }
  revoke(id) { return this._isHost(id) ? this._act('revoke', id) : this.local.revoke(id); }
  refreshCapabilities(id) { return this._isHost(id) ? this._act('refresh', id) : this.local.refreshCapabilities(id); }
  async health(id) {
    if(!this._isHost(id)) return this.local.health(id);
    return this.host.connectorAction('health', this._project(id), String(id));
  }
  // Operations on a connector outside a plan or a direct query (MCP tools and the like) stay with the page's own service.
  prepare(id, operation) { return this.local.prepare(id, operation); }
  execute(id, preparedId, approval) { return this.local.execute(id, preparedId, approval); }
  cancel(id, reference) { return this.local.cancel(id, reference); }
  close() { return this.local.close(); }
}
