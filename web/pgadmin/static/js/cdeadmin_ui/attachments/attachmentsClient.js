/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const BASE = '/cdeadmin/attachments';

// Transport for pgadmin/cdeadmin/attachments_api (docs/ATTACHMENTS.md), the same for every module. It never fetches a link and never opens a file by itself.
export class AttachmentsClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  async _data(promise) {
    const response = await promise;
    return response?.data?.data || null;
  }

  list(ownerKind, ownerId) { return this._data(this.api.get(BASE, {params: {owner_kind: ownerKind, owner_id: ownerId}})); }

  addFile(ownerKind, ownerId, file, {title, note, sensitive} = {}) {
    const form = new FormData();
    form.append('owner_kind', ownerKind);
    form.append('owner_id', ownerId);
    form.append('file', file);
    if (title) form.append('title', title);
    if (note) form.append('note', note);
    if (sensitive) form.append('sensitive', '1');
    return this._data(this.api.post(`${BASE}/file`, form));
  }

  addLink(ownerKind, ownerId, url, title, note = '', sensitive = false) {
    return this._data(this.api.post(`${BASE}/link`, {owner_kind: ownerKind, owner_id: ownerId, url, title, note, sensitive}));
  }

  remove(id) { return this._data(this.api.delete(`${BASE}/${id}`)); }

  setSensitive(id, sensitive) { return this._data(this.api.post(`${BASE}/${id}/sensitive`, {sensitive})); }

  fileUrl(id) { return `${BASE}/${id}/file`; }
}
