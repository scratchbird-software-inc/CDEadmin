/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';

const ROOT = '/cdeadmin/api/projects';

export class LibraryClientError extends Error {
  constructor(error) {
    const response = error?.response?.data;
    super(response?.errormsg || error?.message || 'Library request failed.');
    this.name = 'LibraryClientError';
    this.status = error?.response?.status ?? 0;
    this.cause = error;
  }
}

const seg = (value) => encodeURIComponent(String(value));
const unwrap = (response) => response?.data?.data;

async function call(fn) {
  try {
    return unwrap(await fn());
  } catch (error) {
    throw new LibraryClientError(error);
  }
}

/** Transport for the BI library routes (design_store/library_routes.py). */
export class LibraryClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  base(projectId) {
    return `${ROOT}/${seg(projectId)}/library`;
  }

  tree(projectId) {
    return call(() => this.api.get(`${this.base(projectId)}/collections?tree=1`));
  }

  collections(projectId, {includeTrashed = false} = {}) {
    return call(() => this.api.get(
      `${this.base(projectId)}/collections${includeTrashed ? '?include_trashed=1' : ''}`));
  }

  duplicate(projectId, designId) {
    return this.itemAction(projectId, designId, 'duplicate');
  }

  bookmark(projectId, designId, on = true) {
    return this.itemAction(projectId, designId, 'bookmark', {on});
  }

  createCollection(projectId, {name, parentId = null, description = '', kind = 'shared'}) {
    return call(() => this.api.post(`${this.base(projectId)}/collections`,
      {name, parent_id: parentId, description, kind}));
  }

  updateCollection(projectId, collectionId, changes) {
    return call(() => this.api.patch(
      `${this.base(projectId)}/collections/${seg(collectionId)}`, changes));
  }

  trashCollection(projectId, collectionId) {
    return call(() => this.api.post(
      `${this.base(projectId)}/collections/${seg(collectionId)}/trash`, {}));
  }

  restoreCollection(projectId, collectionId) {
    return call(() => this.api.post(
      `${this.base(projectId)}/collections/${seg(collectionId)}/restore`, {}));
  }

  deleteCollection(projectId, collectionId, confirmName) {
    return call(() => this.api.delete(
      `${this.base(projectId)}/collections/${seg(collectionId)}`,
      {data: {confirm_name: confirmName}}));
  }

  items(projectId, {collection, kinds = [], tag = null, trashed = false} = {}) {
    const params = new URLSearchParams();
    if(collection !== undefined) params.set('collection', collection ?? '');
    if(kinds.length) params.set('kind', kinds.join(','));
    if(tag) params.set('tag', tag);
    if(trashed) params.set('trashed', '1');
    const query = params.toString();
    return call(() => this.api.get(`${this.base(projectId)}/items${query ? `?${query}` : ''}`));
  }

  itemAction(projectId, designId, action, payload = {}) {
    return call(() => this.api.post(
      `${this.base(projectId)}/items/${seg(designId)}/${seg(action)}`, payload));
  }

  place(projectId, designId, collectionId) {
    return this.itemAction(projectId, designId, 'place', {collection_id: collectionId ?? null});
  }

  pin(projectId, designId, pinned = true) {
    return this.itemAction(projectId, designId, 'pin', {pinned});
  }

  trash(projectId, designId) {
    return this.itemAction(projectId, designId, 'trash');
  }

  restore(projectId, designId) {
    return this.itemAction(projectId, designId, 'restore');
  }

  tag(projectId, designId, tag) {
    return this.itemAction(projectId, designId, 'tag', {tag});
  }

  untag(projectId, designId, tag) {
    return this.itemAction(projectId, designId, 'untag', {tag});
  }

  deleteItem(projectId, designId, confirmTitle) {
    return call(() => this.api.delete(
      `${this.base(projectId)}/items/${seg(designId)}`, {data: {confirm_title: confirmTitle}}));
  }

  trashUsage(projectId, {all = false} = {}) {
    return call(() => this.api.get(`${this.base(projectId)}/trash${all ? '?all=1' : ''}`));
  }

  emptyTrash(projectId, {userId = null} = {}) {
    return call(() => this.api.post(`${this.base(projectId)}/trash/empty`,
      {confirm: 'EMPTY', ...(userId === null ? {} : {user_id: userId})}));
  }

  setTrashLimit(projectId, {userId = null, limitBytes = null}) {
    return call(() => this.api.put(`${this.base(projectId)}/trash/limit`,
      {user_id: userId, limit_bytes: limitBytes}));
  }

  tags(projectId) {
    return call(() => this.api.get(`${this.base(projectId)}/tags`));
  }

  renameTag(projectId, name, newName) {
    return call(() => this.api.patch(`${this.base(projectId)}/tags/${seg(name)}`, {name: newName}));
  }

  deleteTag(projectId, name) {
    return call(() => this.api.delete(`${this.base(projectId)}/tags/${seg(name)}`));
  }
}
