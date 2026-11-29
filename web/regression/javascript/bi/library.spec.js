/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {LibraryClient} from 'sources/cdeadmin_ui/integrations/ddn/libraryClient';
import {breadcrumb, flattenTree, moveTargets, statusPills, visibleItems} from 'sources/cdeadmin_ui/integrations/ddn/libraryModel';

const tree = [
  {id: 'a', name: 'Sales', parent_id: null, children: [
    {id: 'b', name: 'EMEA', parent_id: 'a', children: [{id: 'c', name: 'Q4', parent_id: 'b', children: []}]}]},
  {id: 'd', name: 'Ops', parent_id: null, children: []},
];

describe('library model', () => {
  it('flattens, builds breadcrumbs and excludes descendants as move targets', () => {
    expect(flattenTree(tree).map((r) => r.depth)).toEqual([0, 1, 2, 0]);
    expect(breadcrumb(tree, 'c')).toEqual(['Sales', 'EMEA', 'Q4']);
    expect(breadcrumb(tree, 'missing')).toEqual([]);
    expect(moveTargets(tree, 'a').map((r) => r.id)).toEqual(['d']);
  });

  it('filters, sorts and keeps pinned items first', () => {
    const items = [
      {id: 1, kind: 'question', title: 'Revenue', key: 'rev', updated_at: '2026-01-01'},
      {id: 2, kind: 'dashboard', title: 'Board', key: 'brd', updated_at: '2026-03-01'},
      {id: 3, kind: 'question', title: 'Churn', key: 'chn', updated_at: '2026-02-01', pinned: 1},
    ];
    expect(visibleItems(items).map((i) => i.id)).toEqual([3, 2, 1]);
    expect(visibleItems(items, {sort: 'title'}).map((i) => i.id)).toEqual([3, 2, 1]);
    expect(visibleItems(items, {kinds: ['question'], search: 'rev'}).map((i) => i.id)).toEqual([1]);
  });

  it('formats the status pills', () => {
    expect(statusPills({path: ['Sales'], count: 4, selected: 1, sort: 'edited', kinds: ['dashboard'], trashed: true}))
      .toEqual(['BI Library · Sales', '4 items · 1 selected', 'Sort: edited', 'Filter: dashboard', 'Trash']);
  });
});

describe('library client', () => {
  const api = () => ({get: jest.fn(async () => ({data: {data: 'ok'}})), post: jest.fn(async () => ({data: {data: 'ok'}})),
    patch: jest.fn(async () => ({data: {data: 'ok'}})), delete: jest.fn(async () => ({data: {data: 'ok'}}))});

  it('calls the library routes with project-scoped paths', async () => {
    const a = api();
    const c = new LibraryClient(a);
    await c.tree('p 1');
    expect(a.get).toHaveBeenCalledWith('/cdeadmin/api/projects/p%201/library/collections?tree=1');
    await c.items('p', {collection: null, kinds: ['question'], trashed: true});
    expect(a.get).toHaveBeenCalledWith('/cdeadmin/api/projects/p/library/items?collection=&kind=question&trashed=1');
    await c.pin('p', 'd1');
    expect(a.post).toHaveBeenCalledWith('/cdeadmin/api/projects/p/library/items/d1/pin', {pinned: true});
    await c.deleteItem('p', 'd1', 'Title');
    expect(a.delete).toHaveBeenCalledWith('/cdeadmin/api/projects/p/library/items/d1', {data: {confirm_title: 'Title'}});
  });

  it('wraps server errors', async () => {
    const a = {get: jest.fn(async () => { throw {response: {status: 409, data: {errormsg: 'duplicate'}}}; })};
    await expect(new LibraryClient(a).tree('p')).rejects.toMatchObject({message: 'duplicate', status: 409});
  });
});
