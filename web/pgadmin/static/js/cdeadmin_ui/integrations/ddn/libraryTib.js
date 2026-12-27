/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The BI Library's actions and Tabbed Icon Bar ("Library" and "View" tabs,
 * analytics_ui_specification.rst 6.1) for the shared shell. Pure: the surface passes
 * its current state and handlers, and hands the result to
 * shell.updateInstance(). No React and no network here.
 */

import gettext from 'sources/gettext';
import {T_ACTION_STATUS, T_ACTION_TARGET_KIND} from '../../actions/t_actions';
import {ITEM_KINDS, SORTS} from './libraryModel';

export const LIBRARY_APPLICATION = 'bi-library';

const NEW_ITEMS = [
  {id: 'question', label: gettext('Question'), icon: 'tib.new'},
  {id: 'sql', label: gettext('SQL query'), icon: 'tib.open_sql'},
  {id: 'dashboard', label: gettext('Dashboard'), icon: 'tib.new'},
  {id: 'collection', label: gettext('Collection'), icon: 'tib.cat_create_object'},
];

export function buildLibraryTiB({pfx, state: s, handlers: h}) {
  const actions = [];
  const reg = (suffix, icon, text, invoke, {enabled = true, checked, value, hint} = {}) => {
    const id = `${pfx}.${suffix}`;
    actions.push({
      id, icon, application: LIBRARY_APPLICATION, defaultText: text, defaultHint: hint || text, focusScoped: true,
      status: enabled ? T_ACTION_STATUS.ENABLED : T_ACTION_STATUS.DISABLED,
      ...(typeof checked === 'boolean' ? {checked} : {}),
      ...(value !== undefined ? {value} : {}),
      target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke},
    });
    return id;
  };
  const live = !s.trashView;
  const some = s.chosenCount > 0;
  const one = s.chosenCount === 1;

  const newId = reg('new', 'tib.new', gettext('New'), (d) => h.create(d?.item || 'question'),
    {enabled: s.canEdit && live, hint: gettext('Create a question, SQL query, dashboard or collection')});
  const newCollection = reg('new_collection', 'tib.cat_create_object', gettext('New collection'),
    () => h.create('collection'), {enabled: s.canEdit && live});
  const open = reg('open', 'tib.open_sql', gettext('Open'), () => h.open(),
    {enabled: one && live, hint: gettext('Open the item in its surface')});
  const rename = reg('rename', 'tib.metadata', gettext('Rename'), () => h.rename(),
    {enabled: s.canEdit && live && s.hasCollection, hint: gettext('Rename the selected collection')});
  const moveTo = reg('move_to', 'tib.move_collection', gettext('Move to...'), () => h.moveTo(),
    {enabled: s.canEdit && live && (some || s.hasCollection)});
  const duplicate = reg('duplicate', 'tib.record_duplicate', gettext('Duplicate'), () => h.duplicate(),
    {enabled: s.canEdit && live && one});
  const pin = reg('pin', 'tib.pin', gettext('Pin'), () => h.pin(), {enabled: s.canEdit && live && some});
  const bookmark = reg('bookmark', 'tib.bookmark', gettext('Bookmark'), () => h.bookmark(),
    {enabled: live && some, hint: gettext('Bookmark for yourself')});
  const tags = reg('tags', 'tib.tag', gettext('Tags...'), () => h.tags(), {enabled: s.canEdit && live && some});
  const trash = reg('trash', 'tib.record_delete', gettext('Move to trash'), () => h.trash(),
    {enabled: s.canEdit && live && (some || s.hasCollection)});
  const restore = reg('restore', 'tib.record_revert', gettext('Restore'), () => h.restore(),
    {enabled: s.canEdit && s.trashView && (some || s.hasTrashedCollection)});
  const del = reg('delete', 'tib.cat_drop_object', gettext('Delete permanently'), () => h.deletePermanently(),
    {enabled: s.canDelete && s.trashView && (one || (!some && s.hasTrashedCollection)),
      hint: gettext('Remove for good; you must type its name')});
  const empty = reg('empty', 'tib.cat_drop_object', gettext('Empty trash'), () => h.emptyTrash(),
    {enabled: s.canEdit && s.trashView && s.hasOwnTrash,
      hint: gettext('Permanently delete everything you have in the trash')});
  const limits = reg('trash_limits', 'tib.trash_limits', gettext('Trash limits...'), () => h.trashLimits(),
    {enabled: s.canDelete, hint: gettext('See who is using the trash, empty it, and set allowances')});
  const importId = reg('import', 'tib.bi_import_bundle', gettext('Import...'), () => h.importBundle(),
    {enabled: s.canEdit, hint: gettext('Import DDN, a Superset ZIP or a Metabase export')});
  const exportId = reg('export', 'tib.ddn_export', gettext('Export...'), () => h.exportChosen(),
    {enabled: some && live});

  const presentation = reg('presentation', 'tib.grid', gettext('Presentation'), (d) => d?.item && h.setPresentation(d.item),
    {value: s.presentation});
  const search = reg('search', 'tib.quick_find', gettext('Search'), () => h.toggleSearch(),
    {checked: s.searchOpen, hint: gettext('Search titles, keys and tags')});
  const filters = reg('filters', 'tib.filter_builder', gettext('Filters'), (d) => d?.item && h.applyFilter(d.item),
    {hint: gettext('Filter by type, tag or bookmark')});
  const clear = reg('clear_filters', 'tib.clear_filters', gettext('Clear filters'), () => h.clearFilters(),
    {enabled: s.filtersActive});
  const sort = reg('sort', 'tib.sort_local', gettext('Sort'), (d) => d?.item && h.setSort(d.item), {value: s.sort});
  const properties = reg('properties', 'tib.information', gettext('Properties'), () => h.toggleProperties(),
    {checked: s.showProperties});
  const trashToggle = reg('trash_view', 'tib.record_delete', gettext('Trash'), () => h.toggleTrash(),
    {checked: s.trashView, hint: gettext('Show items and collections in the trash')});
  const columns = reg('columns', 'tib.visible_columns', gettext('Visible columns'), () => h.columns());

  const filterItems = [
    ...ITEM_KINDS.map((k) => ({id: `kind:${k}`, label: k, checked: s.kind === k})),
    ...s.allTags.map((t) => ({id: `tag:${t}`, label: `${gettext('Tag')}: ${t}`, checked: s.tag === t})),
    {id: 'bookmarked', label: gettext('Bookmarked'), checked: s.bookmarkedOnly},
  ];
  const sortItems = SORTS.map((k) => ({id: k, label: k, checked: s.sort === k}));

  const ribbonTabs = [
    {
      id: `${pfx}.tab.library`,
      label: gettext('Library'),
      groups: [
        {id: 'create', label: gettext('Create'), controls: [
          {id: newId, actionId: newId, type: 'menu', size: 'large', items: NEW_ITEMS},
          newCollection]},
        {id: 'open', label: gettext('Open'), controls: [{id: open, actionId: open, size: 'large'}]},
        {id: 'organise', label: gettext('Organise'), controls: [rename, moveTo, duplicate, pin, bookmark, tags]},
        {id: 'trash', label: gettext('Trash'), controls: [
          {id: trash, actionId: trash, size: 'large'}, restore, del, empty, limits]},
        {id: 'exchange', label: gettext('Exchange'), controls: [
          {id: importId, actionId: importId, size: 'large'}, exportId]},
      ],
    },
    {
      id: `${pfx}.tab.view`,
      label: gettext('View'),
      groups: [
        {id: 'presentation', label: gettext('Presentation'), controls: [{
          id: presentation, actionId: presentation, type: 'segmented', value: s.presentation,
          items: [
            {id: 'table', label: gettext('Table'), icon: 'tib.grid', checked: s.presentation === 'table'},
            {id: 'cards', label: gettext('Cards'), icon: 'tib.mini_forms', checked: s.presentation === 'cards'},
          ]}]},
        {id: 'find', label: gettext('Find & Filter'), controls: [
          {id: search, actionId: search, size: 'large'},
          {id: filters, actionId: filters, type: 'menu', items: filterItems},
          clear,
          {id: sort, actionId: sort, type: 'menu', items: sortItems}]},
        {id: 'show', label: gettext('Show'), controls: [properties, trashToggle, columns]},
      ],
    },
  ];
  return {actions, ribbonTabs};
}
