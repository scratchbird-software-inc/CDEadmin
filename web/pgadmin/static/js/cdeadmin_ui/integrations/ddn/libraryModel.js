/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Pure helpers for the BI Library surface: tree flattening, breadcrumbs, move
 * targets, and the filter/sort applied to the item list. No React, no network.
 */

export const ITEM_KINDS = Object.freeze(['question', 'dashboard', 'cube', 'erd', 'screen_mesh', 'monitoring']);
export const COLUMNS = Object.freeze([
  {id: 'title', label: 'Title', locked: true},
  {id: 'kind', label: 'Type'},
  {id: 'tags', label: 'Tags'},
  {id: 'version', label: 'Version'},
  {id: 'updated', label: 'Last edited'},
  {id: 'size', label: 'Size'},
]);
export const DEFAULT_COLUMNS = Object.freeze(['title', 'kind', 'tags', 'version', 'updated', 'size']);
export const SORTS = Object.freeze(['edited', 'title', 'kind']);

/** Depth-first rows [{id, name, parentId, depth, path, node}]. */
export function flattenTree(tree, depth = 0, parentPath = []) {
  const rows = [];
  for(const node of tree || []) {
    const path = [...parentPath, node.name];
    rows.push({id: node.id, name: node.name, parentId: node.parent_id ?? null, depth, path, node});
    rows.push(...flattenTree(node.children, depth + 1, path));
  }
  return rows;
}

export function findNode(tree, id) {
  for(const node of tree || []) {
    if(node.id === id) return node;
    const inner = findNode(node.children, id);
    if(inner) return inner;
  }
  return null;
}

/** Names from the root to a collection; empty for the root. */
export function breadcrumb(tree, id) {
  const row = flattenTree(tree).find((r) => r.id === id);
  return row ? row.path : [];
}

/** Collections a collection may move under: not itself, not a descendant. */
export function moveTargets(tree, id) {
  const node = findNode(tree, id);
  const blocked = new Set(node ? flattenTree([node]).map((r) => r.id) : []);
  return flattenTree(tree).filter((r) => !blocked.has(r.id));
}

/** Filter by search text (title/key/tag), kinds, tag and bookmark; pinned first; then sort. */
export function visibleItems(items, {search = '', kinds = [], tag = '', bookmarked = false, sort = 'edited'} = {}) {
  const words = String(search).toLowerCase().split(/\s+/).filter(Boolean);
  const wanted = new Set(kinds);
  const rows = (items || []).filter((item) => {
    if(wanted.size && !wanted.has(item.kind)) return false;
    if(tag && !(item.tags || []).includes(tag)) return false;
    if(bookmarked && !item.bookmarked) return false;
    const hay = `${item.title || ''} ${item.key || ''} ${(item.tags || []).join(' ')}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  });
  const order = {
    edited: (a, b) => String(b.updated_at || '').localeCompare(String(a.updated_at || '')),
    title: (a, b) => String(a.title || '').localeCompare(String(b.title || '')),
    kind: (a, b) => String(a.kind).localeCompare(String(b.kind)) ||
      String(a.title || '').localeCompare(String(b.title || '')),
  }[sort] || (() => 0);
  return rows.sort((a, b) => (Number(!!b.pinned) - Number(!!a.pinned)) || order(a, b));
}

/** 1536 -> "1.5 KB". */
export function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if(n < 1024) return `${n} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let value = n / 1024;
  let i = 0;
  while(value >= 1024 && i < units.length - 1) { value /= 1024; i += 1; }
  return `${value >= 10 ? Math.round(value) : Math.round(value * 10) / 10} ${units[i]}`;
}

/** The status-line pills of the spec (6.1). */
export function statusPills({path, count, selected, sort, kinds, trashed, trashUsage = null}) {
  const pills = [`BI Library · ${path.length ? path.join(' / ') : 'All items'}`,
    `${count} items · ${selected} selected`, `Sort: ${sort}`];
  if(kinds.length) pills.push(`Filter: ${kinds.join(', ')}`);
  if(trashed) {
    pills.push(trashUsage ?
      `Trash: ${formatBytes(trashUsage.used_bytes)} of ${formatBytes(trashUsage.limit_bytes)}` : 'Trash');
  }
  return pills;
}
