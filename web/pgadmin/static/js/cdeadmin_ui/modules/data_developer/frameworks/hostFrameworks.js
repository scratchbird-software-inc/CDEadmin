/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Connects the provider-neutral Data Developer frameworks to the host (pgadmin/cdeadmin/data_developer). There is one adapter per framework,
// registered under whatever engine ids the host reports for the person's connected databases: the browser holds no engine rules, the host does.
// A side is a registered server and a database; no credential is carried.

import getApiInstance from 'sources/api_instance';
import gettext from 'sources/gettext';

import {cdcAdapter} from './cdcAdapter';
import {replicationAdapter} from './replicationAdapter';
import {schemaCompareAdapter} from './schemaCompareAdapter';

const BASE = '/cdeadmin/data_developer';

export function hostError(error) {
  return new Error(error?.response?.data?.errormsg || error?.message || 'The request failed.');
}

export const sideOf = (reference) => ({sid: reference.sid, database_target_id: reference.databaseTargetId ?? null});

// A connected database as the frameworks refer to it, and as their resource picker lists it.
export function resourceOf(endpoint) {
  const canonical = `database:${endpoint.sid}:${endpoint.database_target_id ?? ''}`;
  return {id: canonical, label: endpoint.label, path: endpoint.engine, type: gettext('Connected database'),
    reference: {schema: 'cdeadmin.resource-ref.v1', canonical, provider: endpoint.engine, sid: endpoint.sid,
      databaseTargetId: endpoint.database_target_id, label: endpoint.label}};
}

export class HostFrameworks {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async post(path, body) {
    try {
      const response = await this.api.post(`${BASE}/${path}`, body);
      return response?.data?.data ?? null;
    } catch(error) {
      throw hostError(error);
    }
  }

  // The connected databases the host can serve, with the engine of each.
  async endpoints(connections) {
    if(!connections.length) return [];
    return (await this.post('endpoints', {connections: connections.map((item) => ({
      sid: item.serverId, database_target_id: item.databaseTargetId || null, label: item.label}))})) ?? [];
  }

  // Register the framework's adapter for each engine seen, once, and answer the picker's resources.
  connect(service, adapter, endpoints) {
    const known = new Set(service.adapters.list());
    for(const engine of new Set(endpoints.map((item) => item.engine))) {
      if(!known.has(engine)) service.adapters.register(engine, adapter);
    }
    return endpoints.map(resourceOf);
  }

  // One unread topology per connected database: the screen lists them, and reading one asks that server.
  async replication(service, connections) {
    const endpoints = await this.endpoints(connections);
    const known = new Set(service.adapters.list());
    for(const engine of new Set(endpoints.map((item) => item.engine))) {
      if(!known.has(engine)) service.adapters.register(engine, replicationAdapter(this, engine));
    }
    return endpoints.map((endpoint) => {
      const {reference, label} = resourceOf(endpoint);
      return {id: reference.canonical, name: label, scopeRef: reference, providerId: endpoint.engine, revision: 'not read',
        participants: [], groups: [], links: [], lagSamples: [], conflictPolicy: {}, healthPolicy: {}, events: [], nativeDetails: {}};
    });
  }

  async cdc(service, connections) {
    const endpoints = await this.endpoints(connections);
    const known = new Set(service.adapters.list());
    for(const engine of new Set(endpoints.map((item) => item.engine))) {
      if(!known.has(engine)) service.adapters.register(engine, cdcAdapter(this, engine));
    }
    return endpoints.map(resourceOf);
  }

  async schemaCompare(service, connections) {
    this._schemaCompare = this._schemaCompare ?? schemaCompareAdapter(this);
    return this.connect(service, this._schemaCompare, await this.endpoints(connections));
  }
}

let shared = null;
export function hostFrameworks() {
  shared = shared ?? new HostFrameworks();
  return shared;
}
