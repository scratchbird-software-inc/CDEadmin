/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * BI Library surface (analytics_ui_specification.rst 6.1): collections on the left,
 * the items of the selected collection (or the trash) on the right, with the
 * "Library" and "View" tabs of the shared Tabbed Icon Bar, which this surface
 * registers with the shell (libraryTib.js). All state lives in the design
 * store; this surface only calls the library routes. When no project is given
 * it offers a project picker.
 */

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Box, Stack} from '../../primitives/Layout';
import {Banner} from '../../feedback/Indicators';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox, Select} from '../../primitives/Choice';
import {TreeRow} from '../../navigation/AdvancedNavigation';
import {useProjectInstanceScope, useProjectShell} from '../../shell/ProjectShell';
import {Dialog} from '../../overlays/Dialog';
import {EmptyState} from '../../feedback/EmptyState';
import {ProgressOverlay} from '../../feedback/ProgressOverlay';
import {Icon} from '../../icons';
import {ProjectAssetClient} from '../../projects/ProjectAssetClient';
import {LibraryClient} from './libraryClient';
import {DesignStoreClient} from './sharedDesignLibrary';
import {
  COLUMNS, DEFAULT_COLUMNS, breadcrumb, findNode, flattenTree, formatBytes, moveTargets,
  statusPills, visibleItems,
} from './libraryModel';
import {openBIDesign, requestBIDesignCreate} from './BIDesignsNavigator';
import {buildLibraryTiB} from './libraryTib';

const WRITABLE = new Set(['owner', 'manager', 'editor']);
const MANAGE = new Set(['owner', 'manager']);
const ROOT = '';
const ALL = '\u0000all';
function download(name, text) {
  const url = URL.createObjectURL(new Blob([text], {type: 'text/plain'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

export function BILibrarySurface({
  projectId: suppliedProject = '', access: suppliedAccess = null, client: supplied, designClient: suppliedDesign,
  projectClient: suppliedProjects, onOpenDesign = openBIDesign, onCreateDesign = requestBIDesignCreate,
  onImport = requestBIDesignCreate,
}) {
  const shell = useProjectShell();
  const shellRef = useRef(shell);
  shellRef.current = shell;
  const instId = useProjectInstanceScope()?.instanceId || '';
  const client = useMemo(() => supplied ?? new LibraryClient(), [supplied]);
  const designClient = useMemo(() => suppliedDesign ?? new DesignStoreClient(), [suppliedDesign]);
  const projectClient = useMemo(() => suppliedProjects ?? new ProjectAssetClient(), [suppliedProjects]);

  const [projects, setProjects] = useState([]);
  const [chosenProject, setChosenProject] = useState(suppliedProject);
  const projectId = suppliedProject || chosenProject;
  const access = suppliedAccess ?? projects.find((p) => p.project_id === projectId)?.access ?? 'viewer';
  const canEdit = WRITABLE.has(access);
  const canDelete = MANAGE.has(access);

  const [searchOpen, setSearchOpen] = useState(false);
  const [presentation, setPresentation] = useState('table');
  const [columns, setColumns] = useState([...DEFAULT_COLUMNS]);
  const [tree, setTree] = useState([]);
  const [items, setItems] = useState([]);
  const [trashedCollections, setTrashedCollections] = useState([]);
  const [trashUsage, setTrashUsage] = useState(null);
  const [selectedCollection, setSelectedCollection] = useState(ALL);
  const [selectedItems, setSelectedItems] = useState([]);
  const [selectedTrashed, setSelectedTrashed] = useState('');
  const [trashView, setTrashView] = useState(false);
  const [search, setSearch] = useState('');
  const [kind, setKind] = useState('');
  const [tagFilter, setTagFilter] = useState('');
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [sort, setSort] = useState('edited');
  const [showProperties, setShowProperties] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [dialog, setDialog] = useState(null);
  const [dialogError, setDialogError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if(suppliedProject) return;
    projectClient.listProjects().then((list) => {
      setProjects(list || []);
      setChosenProject((cur) => cur || (list || [])[0]?.project_id || '');
    }).catch((err) => setError(err.message));
  }, [projectClient, suppliedProject]);

  const refresh = useCallback(async () => {
    if(!projectId) return;
    setLoading(true);
    setError('');
    try {
      const query = {trashed: trashView};
      if(selectedCollection !== ALL) query.collection = selectedCollection || null;
      const [nextTree, nextItems, all, usage] = await Promise.all([
        client.tree(projectId), client.items(projectId, query),
        trashView ? client.collections(projectId, {includeTrashed: true}) : Promise.resolve([]),
        client.trashUsage(projectId)]);
      setTrashUsage(usage?.mine ?? null);
      setTree(nextTree || []);
      setItems(nextItems || []);
      setTrashedCollections((all || []).filter((c) => c.trashed_at));
      setSelectedItems([]);
      setSelectedTrashed('');
    } catch(err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [client, projectId, selectedCollection, trashView]);

  useEffect(() => { refresh(); }, [refresh]);

  const rows = useMemo(() => flattenTree(tree), [tree]);
  const allTags = useMemo(() => [...new Set(items.flatMap((i) => i.tags || []))].sort(), [items]);
  const shown = useMemo(
    () => visibleItems(items, {search, kinds: kind ? [kind] : [], tag: tagFilter, bookmarked: bookmarkedOnly, sort}),
    [items, search, kind, tagFilter, bookmarkedOnly, sort]);
  const path = selectedCollection === ALL || selectedCollection === ROOT ? [] : breadcrumb(tree, selectedCollection);
  const chosen = items.filter((item) => selectedItems.includes(item.id));
  const collection = selectedCollection === ALL || selectedCollection === ROOT ?
    null : findNode(tree, selectedCollection);
  const trashedCollection = trashedCollections.find((c) => c.id === selectedTrashed);
  const filtersActive = !!(search || kind || tagFilter || bookmarkedOnly);

  const run = async (action, close = true) => {
    setBusy(true);
    setDialogError('');
    try {
      await action();
      if(close) setDialog(null);
      await refresh();
    } catch(err) {
      if(dialog) setDialogError(err.message); else setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const eachChosen = (fn) => run(async () => { for(const item of chosen) await fn(item); }, false);
  const toggle = (id) => setSelectedItems((cur) => cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]);
  const field = (key, value) => setDialog((cur) => ({...cur, [key]: value}));
  const clearFilters = () => { setSearch(''); setKind(''); setTagFilter(''); setBookmarkedOnly(false); };

  const exportChosen = () => run(async () => {
    for(const item of chosen) {
      const out = await designClient.exportDDN(projectId, item.id);
      download(`${item.key || item.id}.sbnd`, typeof out === 'string' ? out : (out?.ddn_text ?? JSON.stringify(out)));
    }
  }, false);

  const submit = () => {
    const d = dialog;
    if(d.type === 'create') {
      return run(() => client.createCollection(projectId, {
        name: d.name, parentId: collection?.id ?? null, description: d.description || ''}));
    }
    if(d.type === 'rename') return run(() => client.updateCollection(projectId, collection.id, {name: d.name}));
    if(d.type === 'move') {
      return run(() => d.target === 'collection' ?
        client.updateCollection(projectId, collection.id, {parent_id: d.destination || null}) :
        Promise.all(chosen.map((item) => client.place(projectId, item.id, d.destination || null))));
    }
    if(d.type === 'tag') return run(() => Promise.all(chosen.map((item) => client.tag(projectId, item.id, d.tag))));
    if(d.type === 'empty') return run(() => client.emptyTrash(projectId));
    if(d.type === 'delete-item') return run(() => client.deleteItem(projectId, chosen[0].id, d.confirm));
    if(d.type === 'delete-collection') {
      return run(() => client.deleteCollection(projectId, trashedCollection.id, d.confirm));
    }
    return undefined;
  };

  const confirmTarget = dialog?.type === 'delete-item' ? chosen[0]?.title :
    dialog?.type === 'delete-collection' ? trashedCollection?.name : dialog?.type === 'empty' ? 'EMPTY' : '';
  const typedDelete = ['delete-item', 'delete-collection', 'empty'].includes(dialog?.type);
  const moveOptions = dialog?.type === 'move' ? [
    {value: ROOT, label: 'Library root'},
    ...(dialog.target === 'collection' ? moveTargets(tree, collection.id) : rows)
      .map((r) => ({value: r.id, label: `${'  '.repeat(r.depth)}${r.name}`})),
  ] : [];

  const MIB = 1024 * 1024;
  const loadLimits = async (reset = false) => {
    const data = await client.trashUsage(projectId, {all: true});
    setDialog((cur) => ({
      type: 'limits', defaultMb: '', userMb: {}, ...(!reset && cur?.type === 'limits' ? cur : {}),
      users: data.users || [], armed: '',
    }));
  };
  const openLimits = async () => {
    setDialogError('');
    try { await loadLimits(true); } catch(err) { setError(err.message); }
  };
  const limitAction = async (fn) => {
    setBusy(true);
    setDialogError('');
    try { await fn(); await loadLimits(); await refresh(); } catch(err) { setDialogError(err.message); } finally { setBusy(false); }
  };
  const mbToBytes = (mb) => Math.round(Number(mb) * MIB);

  const onNew = (value) => {
    if(value === 'collection') setDialog({type: 'create', name: '', description: ''});
    else onCreateDesign(value);
  };
  const applyFilter = (id) => {
    if(id === 'bookmarked') setBookmarkedOnly((cur) => !cur);
    else if(id.startsWith('kind:')) setKind((cur) => cur === id.slice(5) ? '' : id.slice(5));
    else if(id.startsWith('tag:')) setTagFilter((cur) => cur === id.slice(4) ? '' : id.slice(4));
  };
  const pills = statusPills({path, count: shown.length, selected: selectedItems.length, sort,
    kinds: kind ? [kind] : [], trashed: trashView, trashUsage});

  // The Library and View tabs: rebuilt from current state and registered with the shell.
  const handlersRef = useRef({});
  handlersRef.current = {
    create: onNew,
    open: () => onOpenDesign(projectId, chosen[0]),
    rename: () => setDialog({type: 'rename', name: collection.name}),
    moveTo: () => setDialog({type: 'move', destination: ROOT, target: chosen.length ? 'items' : 'collection'}),
    duplicate: () => eachChosen((item) => client.duplicate(projectId, item.id)),
    pin: () => eachChosen((item) => client.pin(projectId, item.id, !item.pinned)),
    bookmark: () => eachChosen((item) => client.bookmark(projectId, item.id, !item.bookmarked)),
    tags: () => setDialog({type: 'tag', tag: ''}),
    trash: () => (chosen.length ?
      eachChosen((item) => client.trash(projectId, item.id)) :
      run(() => client.trashCollection(projectId, collection.id), false)),
    restore: () => (chosen.length ?
      eachChosen((item) => client.restore(projectId, item.id)) :
      run(() => client.restoreCollection(projectId, trashedCollection.id), false)),
    emptyTrash: () => setDialog({type: 'empty', confirm: ''}),
    trashLimits: () => openLimits(),
    deletePermanently: () => setDialog({type: chosen.length ? 'delete-item' : 'delete-collection', confirm: ''}),
    importBundle: () => onImport(),
    exportChosen,
    setPresentation, toggleSearch: () => setSearchOpen((cur) => !cur), applyFilter, clearFilters, setSort,
    toggleProperties: () => setShowProperties((cur) => !cur), toggleTrash: () => setTrashView((cur) => !cur),
    columns: () => setDialog({type: 'columns'}),
  };
  const statusText = pills.join('  |  ');
  const tibState = {
    canEdit, canDelete, trashView, presentation, searchOpen, showProperties, sort, kind, tag: tagFilter,
    bookmarkedOnly, allTags, filtersActive, hasCollection: !!collection,
    hasTrashedCollection: !!trashedCollection, chosenCount: chosen.length,
    hasOwnTrash: !!(trashUsage && (trashUsage.items || trashUsage.collections)),
  };
  const tibKey = JSON.stringify(tibState);
  useEffect(() => {
    const current = shellRef.current;
    if(!current?.updateInstance || !instId) return;
    const proxy = Object.fromEntries(Object.keys(handlersRef.current).map(
      (name) => [name, (...args) => handlersRef.current[name](...args)]));
    const {actions, ribbonTabs} = buildLibraryTiB({pfx: `bi-library.${instId}`, state: tibState, handlers: proxy});
    current.updateInstance(instId, {
      actions, ribbonTabs, ribbonMode: 'ms-grouped', useUnderTabs: true,
      renderStatus: () => <span aria-label="Status">{statusText}</span>,
    });
  // tibKey stands for tibState, which is rebuilt on every render.
  }, [instId, tibKey, statusText]);

  const cell = (item, id) => ({
    title: `${item.pinned ? '★ ' : ''}${item.bookmarked ? '⚐ ' : ''}${item.title}`,
    kind: item.kind, tags: (item.tags || []).join(', '), version: `v${item.head_version}`,
    updated: String(item.updated_at || '').slice(0, 10),
    size: item.bytes === undefined ? '' : formatBytes(item.bytes),
  })[id];

  return (
    <Box component="section" aria-label="BI Library"
      sx={{height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column'}}>
      {(!suppliedProject || searchOpen) && (
        <Box sx={{display: 'flex', gap: 1, p: 1, alignItems: 'flex-end', flexShrink: 0,
          borderBottom: '1px solid var(--sr-border-subtle)'}}>
          {!suppliedProject && (
            <Box sx={{minWidth: 200}}>
              <Select label="Project" value={chosenProject} onChange={setChosenProject}
                options={projects.map((p) => ({value: p.project_id, label: p.name}))} />
            </Box>
          )}
          {searchOpen && (
            <TextField autoFocus label="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
          )}
        </Box>
      )}

      {error && <Box sx={{p: 1}}><Banner status="error" onClose={() => setError('')}>{error}</Banner></Box>}

      <Box sx={{display: 'flex', flex: 1, minHeight: 0}}>
        <Box role="tree" aria-label="Collections"
          sx={{width: 240, flexShrink: 0, overflow: 'auto', borderRight: '1px solid var(--sr-border-subtle)'}}>
          <TreeRow level={1} label="All items" selected={selectedCollection === ALL}
            icon={<Icon iconKey="tool.data-explorer" decorative />} onSelect={() => setSelectedCollection(ALL)} />
          <TreeRow level={1} label="Library root" selected={selectedCollection === ROOT}
            icon={<Icon iconKey="object.schema" decorative />} onSelect={() => setSelectedCollection(ROOT)} />
          {rows.map((row) => (
            <TreeRow key={row.id} level={row.depth + 2} label={row.name} selected={selectedCollection === row.id}
              trailing={String(row.node.item_count ?? 0)} icon={<Icon iconKey="object.schema" decorative />}
              onSelect={() => setSelectedCollection(row.id)} />
          ))}
        </Box>

        <Box sx={{position: 'relative', flex: 1, overflow: 'auto'}}>
          {trashView && trashedCollections.length > 0 && (
            <Box role="list" aria-label="Trashed collections">
              {trashedCollections.map((c) => (
                <TreeRow key={c.id} level={1} label={`${c.name} (collection)`} selected={selectedTrashed === c.id}
                  icon={<Icon iconKey="object.schema" decorative />}
                  onSelect={() => { setSelectedTrashed((cur) => cur === c.id ? '' : c.id); setSelectedItems([]); }} />
              ))}
            </Box>
          )}
          {!loading && !shown.length && !trashedCollections.length && !error && (
            <EmptyState message={trashView ? 'The trash is empty.' : filtersActive ?
              'No items match the filters.' :
              'No items here. Create a question or dashboard, or file existing ones into a collection.'} />
          )}
          {presentation === 'table' ? (
            <table aria-label="Items" style={{width: '100%', borderCollapse: 'collapse', fontSize: '0.8125rem'}}>
              <thead>
                <tr>{COLUMNS.filter((c) => columns.includes(c.id)).map((c) => (
                  <th key={c.id} style={{textAlign: 'left', padding: '4px 8px'}}>{c.label}</th>))}</tr>
              </thead>
              <tbody>
                {shown.map((item) => (
                  <tr key={item.id} aria-selected={selectedItems.includes(item.id)}
                    onClick={() => { toggle(item.id); setSelectedTrashed(''); }}
                    onDoubleClick={() => !trashView && onOpenDesign(projectId, item)}
                    style={{cursor: 'pointer', background: selectedItems.includes(item.id) ?
                      'var(--sr-surface-selected, rgba(35,139,232,0.15))' : undefined}}>
                    {COLUMNS.filter((c) => columns.includes(c.id)).map((c) => (
                      <td key={c.id} style={{padding: '4px 8px'}}>{cell(item, c.id)}</td>))}
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <Box role="list" aria-label="Item cards"
              sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 1, p: 1}}>
              {shown.map((item) => (
                <Box key={item.id} role="listitem" aria-selected={selectedItems.includes(item.id)}
                  onClick={() => toggle(item.id)}
                  onDoubleClick={() => !trashView && onOpenDesign(projectId, item)}
                  sx={{p: 1, border: '1px solid var(--sr-border-default)', borderRadius: 1, cursor: 'pointer',
                    background: selectedItems.includes(item.id) ? 'var(--sr-surface-selected, rgba(35,139,232,0.15))' :
                      'var(--sr-surface-card)'}}>
                  <strong>{cell(item, 'title')}</strong>
                  <div>{item.kind} · {cell(item, 'version')}</div>
                  <div>{cell(item, 'tags')}</div>
                  <div>{cell(item, 'updated')}</div>
                </Box>
              ))}
            </Box>
          )}
          <ProgressOverlay message={loading ? 'Loading library' : ''} />
        </Box>

        {showProperties && (
          <Box role="complementary" aria-label="Properties"
            sx={{width: 240, flexShrink: 0, overflow: 'auto', p: 1, borderLeft: '1px solid var(--sr-border-subtle)'}}>
            {chosen.length === 1 ? (
              <Stack gap="compact">
                <strong>{chosen[0].title}</strong>
                <span>Type: {chosen[0].kind}</span>
                <span>Key: {chosen[0].key}</span>
                <span>Head version: v{chosen[0].head_version}</span>
                <span>Active version: {chosen[0].active_version ? `v${chosen[0].active_version}` : 'none'}</span>
                <span>Tags: {(chosen[0].tags || []).join(', ') || 'none'}</span>
                <span>Edited: {String(chosen[0].updated_at || '')}</span>
              </Stack>
            ) : <span>Select one item to see its properties.</span>}
          </Box>
        )}
      </Box>

      <Dialog open={!!dialog}
        title={{create: 'New collection', rename: 'Rename collection', move: 'Move to', tag: 'Tags',
          columns: 'Visible columns', 'delete-item': 'Delete permanently',
          'delete-collection': 'Delete permanently', empty: 'Empty trash', limits: 'Trash limits'}[dialog?.type] || ''}
        size={dialog?.type === 'limits' ? 'medium' : 'small'} busy={busy} validationError={dialogError}
        onClose={() => !busy && setDialog(null)} defaultAction={['columns', 'limits'].includes(dialog?.type) ? () => setDialog(null) : submit}
        actions={['columns', 'limits'].includes(dialog?.type) ? (
          <Button intent="primary" onClick={() => setDialog(null)}>Close</Button>
        ) : (
          <>
            <Button disabled={busy} onClick={() => setDialog(null)}>Cancel</Button>
            <Button intent={typedDelete ? 'danger' : 'primary'} loading={busy}
              disabled={typedDelete && dialog.confirm !== confirmTarget}
              onClick={submit}>{dialog?.type === 'empty' ? 'Empty trash' : typedDelete ? 'Delete permanently' : 'OK'}</Button>
          </>
        )}>
        {dialog && (
          <Stack gap="standard">
            {(dialog.type === 'create' || dialog.type === 'rename') && (
              <TextField autoFocus required label="Name" value={dialog.name}
                onChange={(e) => field('name', e.target.value)} />
            )}
            {dialog.type === 'create' && (
              <TextField label="Description" value={dialog.description}
                onChange={(e) => field('description', e.target.value)} />
            )}
            {dialog.type === 'move' && (
              <Select label="Destination" value={dialog.destination} options={moveOptions}
                onChange={(value) => field('destination', value)} />
            )}
            {dialog.type === 'tag' && (
              <TextField autoFocus required label="Tag" value={dialog.tag}
                onChange={(e) => field('tag', e.target.value)} />
            )}
            {dialog.type === 'columns' && COLUMNS.map((c) => (
              <Checkbox key={c.id} label={c.label} checked={columns.includes(c.id)} disabled={c.locked}
                onChange={(on) => setColumns((cur) => on ? [...cur, c.id] : cur.filter((x) => x !== c.id))} />
            ))}
            {dialog.type === 'limits' && (
              <Stack gap="standard">
                <span>Allowance is the size of the saved designs a user has in the trash. Over the limit, trashing is refused; nothing is deleted automatically.</span>
                {access === 'owner' && (
                  <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
                    <TextField label="Project default (MB)" value={dialog.defaultMb}
                      onChange={(e) => field('defaultMb', e.target.value)} />
                    <Button disabled={busy || !(Number(dialog.defaultMb) >= 0) || dialog.defaultMb === ''}
                      onClick={() => limitAction(() => client.setTrashLimit(projectId,
                        {limitBytes: mbToBytes(dialog.defaultMb)}))}>Set default</Button>
                    <Button disabled={busy} onClick={() => limitAction(() => client.setTrashLimit(projectId, {}))}>
                      Reset default</Button>
                  </Box>
                )}
                {!dialog.users.length && <span>Nobody has anything in the trash.</span>}
                {dialog.users.map((u) => (
                  <Box key={u.user_id} role="group" aria-label={`User ${u.user_id}`}
                    sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
                    <span style={{minWidth: 220}}>User {u.user_id}: {formatBytes(u.used_bytes)} of {formatBytes(u.limit_bytes)}
                      {' '}({u.items} item(s), {u.collections} collection(s))</span>
                    {access === 'owner' && (
                      <>
                        <TextField label="Limit (MB)" value={dialog.userMb[u.user_id] ?? ''}
                          onChange={(e) => field('userMb', {...dialog.userMb, [u.user_id]: e.target.value})} />
                        <Button disabled={busy || (dialog.userMb[u.user_id] ?? '') === '' ||
                          !(Number(dialog.userMb[u.user_id]) >= 0)}
                        onClick={() => limitAction(() => client.setTrashLimit(projectId,
                          {userId: u.user_id, limitBytes: mbToBytes(dialog.userMb[u.user_id])}))}>
                          Set limit</Button>
                      </>
                    )}
                    <Button intent={dialog.armed === u.user_id ? 'danger' : undefined}
                      disabled={busy || !(u.items || u.collections)}
                      onClick={() => (dialog.armed === u.user_id ?
                        limitAction(() => client.emptyTrash(projectId, {userId: u.user_id})) :
                        field('armed', u.user_id))}>
                      {dialog.armed === u.user_id ? 'Confirm empty' : 'Empty'}</Button>
                  </Box>
                ))}
              </Stack>
            )}
            {typedDelete && (
              <>
                <Banner status="warning">
                  {dialog.type === 'delete-item' ?
                    'This removes the design and all of its versions. It cannot be undone.' :
                    dialog.type === 'empty' ?
                      `This permanently deletes the ${trashUsage?.items ?? 0} item(s) and ${trashUsage?.collections ?? 0} collection(s) you trashed, freeing ${formatBytes(trashUsage?.used_bytes)}. It cannot be undone.` :
                      'This removes the collection and what was trashed with it. It cannot be undone.'}
                </Banner>
                <TextField autoFocus label={`Type "${confirmTarget}" to confirm`} value={dialog.confirm}
                  onChange={(e) => field('confirm', e.target.value)} />
              </>
            )}
          </Stack>
        )}
      </Dialog>
    </Box>
  );
}

BILibrarySurface.propTypes = {
  projectId: PropTypes.string,
  access: PropTypes.string,
  client: PropTypes.object,
  designClient: PropTypes.object,
  projectClient: PropTypes.object,
  onOpenDesign: PropTypes.func,
  onCreateDesign: PropTypes.func,
  onImport: PropTypes.func,
};
