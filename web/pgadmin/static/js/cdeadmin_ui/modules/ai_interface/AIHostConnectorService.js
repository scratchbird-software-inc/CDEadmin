/////////////////////////////////////////////////////////////
// CDEadmin AI connectors, host-backed.
//
// Every connector lives in the host: the host holds its state, session, credential, preparation and execution. This
// service shows the host's view of the connectors and sends lifecycle requests by connector id (the host reads the
// stored profile; the page never sends one and never holds an adapter or a credential). A class the host has no
// adapter for is shown by the host as unconfigured.
/////////////////////////////////////////////////////////////

import {immutable, platformValue} from '../../platform/serviceUtils';

export class AIHostConnectorService {
  constructor({host}={}) {
    if(!host || typeof host.syncConnectors !== 'function') throw new TypeError(
      'The host connector service requires the AI host client.');
    this.host = host; this.classes = [];
    // the connector classes the host has an adapter for (from its last answer), in the shape the runtime lists them
    this.adapters = {list: () => this.classes.map((connectorClass) => ({connectorClass}))};
    this.views = new Map(); this.projects = new Map(); this.synced = new Set();
  }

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
    answer.connectors.forEach((view) => this._store(projectId, view));
    this.classes = [...(answer.classes ?? [])];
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
    return immutable([...this.views.values()].sort((a, b) => a.profile.name.localeCompare(b.profile.name)));
  }
  get(id) {
    const view = this.views.get(String(id));
    if(!view) throw new Error(`The AI connector ${id} is not known to the host.`);
    return view;
  }

  async _act(action, id) {
    const view = await this.host.connectorAction(action, this._project(id), String(id));
    return this._store(this._project(id), view);
  }

  /** The profile was saved as a project asset by the caller; the host reads it from there. */
  async create(profile, {projectId}={}) {
    await this.sync(projectId);
    return this.get(profile.connectorId);
  }
  async update(id, _profile, context={}) {
    const project = context.projectId ?? this._project(id);
    this.projects.set(String(id), project);
    return this._store(project, await this.host.connectorAction('update', project, String(id)));
  }
  enable(id) { return this._act('enable', id); }
  async test(id) {
    const answer = await this.host.connectorAction('test', this._project(id), String(id));
    const {testResult, ...view} = answer; this._store(this._project(id), view);
    return immutable({...view, testResult});
  }
  disable(id) { return this._act('disable', id); }
  revoke(id) { return this._act('revoke', id); }
  refreshCapabilities(id) { return this._act('refresh', id); }
  health(id) { return this.host.connectorAction('health', this._project(id), String(id)); }
  close() { return undefined; }
}
