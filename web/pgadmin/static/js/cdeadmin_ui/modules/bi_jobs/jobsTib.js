/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The BI Jobs actions and Tabbed Icon Bar (docs/ANALYTICS_MODULE.md section 9.2: tabs Library, Job, Data, Display; mockups 15 to 31) for the shared shell. Pure: the surface passes its state and handlers and hands the result to
 * shell.updateInstance(). Buttons are icon-only; their text is the localised hover text.
 */

import gettext from 'sources/gettext';
import {T_ACTION_STATUS, T_ACTION_TARGET_KIND} from '../../actions/t_actions';

export const JOBS_APPLICATION = 'analytics';

/** Every handler the bar calls. The surface must define each of them (tested), so no control is without a handler. */
export const TIB_HANDLERS = Object.freeze([
  'newJob', 'refreshJobs', 'deleteJob', 'status', 'importBundle', 'exportBundle', 'convertLegacy', 'openEarlier',
  'attachProject', 'gitHistory', 'gitSettings', 'projectGit', 'chooseConnections', 'newDatasource', 'newJoin',
  'editDatasource', 'removeDatasource', 'showRows', 'refreshData', 'newDisplay', 'editDisplay', 'removeDisplay',
  'newDashboard', 'editDashboard', 'removeDashboard',
  'newCollection', 'editCollection', 'moveJob', 'renameJob', 'editTags', 'togglePin', 'toggleBookmark', 'duplicateJob', 'trashJob',
  'restoreJob', 'deletePermanently', 'emptyTrash', 'trashLimits', 'shareJob', 'showUsage', 'compareRevision',
  'manageDeliveries', 'newAlert', 'newSubscription', 'showNotifications', 'manageEmbeds', 'managePublications', 'draftWithAi',
  'showMonitor', 'showAllowance', 'showSettings',
]);

export function buildJobsTiB({pfx, state: s, handlers: h}) {
  const actions = [];
  const reg = (suffix, icon, text, invoke, {enabled = true, hint} = {}) => {
    const id = `${pfx}.${suffix}`;
    actions.push({
      id, icon, application: JOBS_APPLICATION, defaultText: text, defaultHint: hint || text, focusScoped: true,
      status: enabled ? T_ACTION_STATUS.ENABLED : T_ACTION_STATUS.DISABLED,
      target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke},
    });
    return id;
  };
  // What the person's level allows (docs/ANALYTICS_MODULE.md AD-3): the server decides again; here a control is only disabled.
  const canEdit = s.hasJob && !s.trashed && s.level !== 'view';
  const canManage = s.hasJob && !s.trashed && (s.level === undefined || s.level === 'manage');
  const editable = canEdit && !s.frozen;

  const newJob = reg('job.new', 'tib.new', gettext('New job'), () => h.newJob(),
    {hint: gettext('Create a private local job')});
  const refreshList = reg('job.refresh', 'tib.refresh', gettext('Refresh the job list'), () => h.refreshJobs());
  const remove = reg('job.remove', 'tib.move_to_trash', gettext('Move to trash'), () => h.deleteJob(),
    {enabled: canManage && !s.frozen, hint: gettext('Move the job to the trash; an approved job is archived through its deprecation instead')});
  const status = reg('job.status', 'tib.job_status', gettext('Job status'), () => h.status(),
    {enabled: s.hasJob, hint: gettext('Move the job between WIP, DRAFT, PENDING and APPROVED, or make a new revision')});

  const chooseConnections = reg('data.connections', 'tib.connection_details', gettext('Choose connections'), () => h.chooseConnections(),
    {enabled: editable, hint: gettext('Choose among the connections open in the Data Navigator')});

  const newDatasource = reg('data.new_datasource', 'tib.new_datasource', gettext('New datasource'), () => h.newDatasource(),
    {enabled: editable && s.hasConnection, hint: gettext('A table, view or selectable procedure of a connection, or a local table')});
  const editDatasource = reg('data.edit_datasource', 'tib.edit_item', gettext('Edit datasource'), () => h.editDatasource(),
    {enabled: editable && s.hasDatasource});
  const removeDatasource = reg('data.remove_datasource', 'tib.remove_item', gettext('Remove datasource'), () => h.removeDatasource(),
    {enabled: editable && s.hasDatasource});
  const refreshData = reg('data.refresh_now', 'tib.refresh', gettext('Refresh now'), () => h.refreshData(),
    {enabled: s.hasJob && s.cached, hint: gettext('Copy the remote rows into the local BI database now')});
  const showRows = reg('data.preview', 'tib.show_rows', gettext('Show rows'), () => h.showRows(),
    {enabled: s.hasDatasource, hint: gettext('Show the first rows of the selected datasource')});

  const newDisplay = reg('display.new', 'tib.new_display', gettext('New display'), () => h.newDisplay(),
    {enabled: editable && s.hasDatasourceAny, hint: gettext('Draw a datasource as a table, chart or KPI')});
  const editDisplay = reg('display.edit', 'tib.edit_item', gettext('Edit display'), () => h.editDisplay(), {enabled: editable && s.hasDisplay});
  const removeDisplay = reg('display.remove', 'tib.remove_item', gettext('Remove display'), () => h.removeDisplay(), {enabled: editable && s.hasDisplay});

  const aiDraft = reg('display.ai_draft', 'tib.ai_draft', gettext('Draft with AI'), () => h.draftWithAi(),
    {enabled: canEdit && !s.frozen && s.hasDatasourceAny && !!s.aiAvailable,
      // A greyed-out item says why, not just what it would do.
      hint: !s.aiAvailable ? gettext('AI drafting is switched off on this server. Ask your administrator to turn it on.') :
        !s.hasDatasourceAny ? gettext('Add a data source first; the AI drafts a display from one.') :
          gettext('Ask an AI provider to draft a display; you review it before anything is saved. Only column names and your request are sent.')});
  const newDashboard = reg('dashboard.new', 'tib.new_dashboard', gettext('New dashboard'), () => h.newDashboard(),
    {enabled: editable && s.hasDisplayAny, hint: gettext('Show several displays together with filters')});
  const editDashboard = reg('dashboard.edit', 'tib.edit_item', gettext('Edit dashboard'), () => h.editDashboard(), {enabled: editable && s.hasDashboard});
  const removeDashboard = reg('dashboard.remove', 'tib.remove_item', gettext('Remove dashboard'), () => h.removeDashboard(), {enabled: editable && s.hasDashboard});

  const importBundle = reg('job.import', 'tib.import_data', gettext('Import dashboards'), () => h.importBundle(),
    {enabled: editable && s.hasConnection, hint: gettext('Bring in the questions, charts and dashboards of a Superset or Metabase export')});

  const exportBundle = reg('job.export', 'tib.export_data', gettext('Export dashboards'), () => h.exportBundle(),
    {enabled: s.hasJob && s.hasDisplayAny, hint: gettext('Save the job as a Superset or Metabase export file')});

  const convertLegacy = reg('job.convert', 'tib.convert_designs', gettext('Convert earlier BI designs'), () => h.convertLegacy(),
    {enabled: editable && s.hasConnection, hint: gettext('Copy the questions and dashboards of the earlier BI module into this job')});

  const newJoin = reg('data.join_builder', 'tib.join_builder', gettext('Join builder'), () => h.newJoin(),
    {enabled: editable && s.joinable, hint: gettext('Join cached datasources on the local cache')});

  const gitSettings = reg('job.git_settings', 'tib.git_settings', gettext('Git settings'), () => h.gitSettings(),
    {hint: gettext('Where the history of jobs is kept in Git (application default)')});
  const projectGit = reg('job.project_git', 'tib.git_settings', gettext('Project Git settings'), () => h.projectGit(),
    {enabled: s.hasJob && s.hasProject, hint: gettext('The Git settings of the job\'s project, and which of them follow the application default')});
  const gitHistory = reg('job.git_history', 'tib.git_history', gettext('Git history'), () => h.gitHistory(),
    {enabled: s.hasJob, hint: gettext('The commits of this job, and a commit on request')});

  const attachProject = reg('job.attach_project', 'tib.attach_project', gettext('Project'), () => h.attachProject(),
    {enabled: s.hasJob, hint: gettext('Attach this job to a project, or detach it')});

  const newCollection = reg('library.new_collection', 'tib.cat_create_object', gettext('New collection'), () => h.newCollection(),
    {hint: gettext('A folder for jobs; collections nest up to 16 deep')});
  const editCollection = reg('library.edit_collection', 'tib.metadata', gettext('Rename or move collection'), () => h.editCollection(),
    {enabled: s.hasCollection && s.collectionLevel !== 'view'});
  const moveJob = reg('library.move', 'tib.move_collection', gettext('Move to a collection'), () => h.moveJob(),
    {enabled: canEdit, hint: gettext('File the job in a collection; filing never changes its revision')});
  const renameJob = reg('library.rename', 'tib.metadata', gettext('Rename job'), () => h.renameJob(),
    {enabled: canEdit && !s.frozen, hint: gettext('An approved job is renamed by a new revision')});
  const editTags = reg('library.tags', 'tib.tag', gettext('Tags'), () => h.editTags(),
    {enabled: s.hasJob || s.hasLibrary, hint: gettext('Add or remove tags of the job; rename or delete a tag across the library')});
  const togglePin = reg('library.pin', 'tib.pin', s.pinned ? gettext('Unpin') : gettext('Pin'), () => h.togglePin(),
    {enabled: s.hasJob && !s.trashed, hint: gettext('A pinned job stays at the top of its list (your own setting)')});
  const toggleBookmark = reg('library.bookmark', 'tib.bookmark', s.bookmarked ? gettext('Remove bookmark') : gettext('Bookmark'), () => h.toggleBookmark(),
    {enabled: s.hasJob && !s.trashed, hint: gettext('Add the job to your Favourites; a viewer may bookmark')});
  const duplicateJob = reg('library.duplicate', 'tib.record_duplicate', gettext('Duplicate job'), () => h.duplicateJob(),
    {enabled: canEdit, hint: gettext('A copy you own: new id, status WIP, no approval, empty caches')});
  const restoreJob = reg('library.restore', 'tib.autorefresh', gettext('Restore from trash'), () => h.restoreJob(),
    {enabled: s.hasJob && s.trashed, hint: gettext('Put the job back in the library')});
  const deletePermanently = reg('library.delete_permanently', 'tib.cat_drop_object', gettext('Delete permanently'), () => h.deletePermanently(),
    {enabled: s.hasJob && s.trashed, hint: gettext('Delete the trashed job for good; type its name to confirm')});
  const emptyTrash = reg('library.empty_trash', 'tib.empty_trash', gettext('Empty trash'), () => h.emptyTrash(),
    {enabled: s.trashCount > 0, hint: gettext('Delete every job in the trash for good; type EMPTY to confirm')});
  const trashLimits = reg('library.trash_limits', 'tib.trash_limits', gettext('Trash allowance'), () => h.trashLimits(),
    {enabled: s.hasLibrary === true, hint: gettext('How much trashed jobs may take; trashing a job is refused over it')});
  const shareJob = reg('job.share', 'tib.share', gettext('Share'), () => h.shareJob(),
    {enabled: (s.hasJob && !s.trashed) || s.hasCollection, hint: gettext('Who may view, edit or manage this job or collection, and its owner')});

  const manageDeliveries = reg('job.deliveries', 'tib.bi_alerts', gettext('Alerts and subscriptions'), () => h.manageDeliveries(),
    {enabled: s.hasJob && !s.trashed, hint: gettext('Alerts and scheduled subscriptions of this job; each is off until a manager switches it on')});
  const newAlert = reg('job.new_alert', 'tib.new_alert', gettext('New alert'), () => h.newAlert(),
    {enabled: canEdit && s.hasDisplayAny, hint: gettext('Send a message when a display crosses a threshold')});
  const newSubscription = reg('job.new_subscription', 'tib.new_subscription', gettext('New subscription'), () => h.newSubscription(),
    {enabled: canEdit && (s.hasDisplayAny || s.hasDashboard), hint: gettext('Send a display or dashboard on a schedule')});
  const manageEmbeds = reg('job.embeds', 'tib.embed', gettext('Embeds'), () => h.manageEmbeds(),
    {enabled: s.hasJob && !s.trashed, hint: gettext('Signed, short-lived embeds of a display or dashboard; each is off until a manager switches it on')});
  const managePublications = reg('job.publications', 'tib.dashboard_server', gettext('Dashboard server'), () => h.managePublications(),
    {enabled: s.hasJob && !s.trashed, hint: gettext('Show a dashboard on remote devices, display only; each publication is off until a manager switches it on')});
  const notifications = reg('job.notifications', 'tib.notifications', s.unread > 0 ? `${gettext('Notifications')} (${s.unread})` : gettext('Notifications'), () => h.showNotifications(),
    {hint: gettext('Messages from your alerts and subscriptions; the number is how many are unread')});

  const showUsage = reg('job.usage', 'tib.cmp_right_target', gettext('Where used'), () => h.showUsage(),
    {enabled: s.hasDatasource || s.hasDisplay || s.hasDashboard, hint: gettext('What depends on the selected datasource, display or dashboard')});
  const compareRevision = reg('job.compare', 'tib.checkpoint_diff', gettext('Compare with the earlier revision'), () => h.compareRevision(),
    {enabled: s.hasJob && s.hasEarlier, hint: gettext('Datasources, displays and dashboards added, removed or changed since the revision this one was made from')});

  const showMonitor = reg('monitor.open', 'tib.monitor', gettext('Monitor'), () => h.showMonitor(),
    {hint: gettext('Refresh state, what runs next, delivery failures and the allowances of your jobs')});
  const showAllowance = reg('monitor.allowance', 'tib.allowance', gettext('Allowances'), () => h.showAllowance(),
    {hint: gettext('How much of your trash and result-set allowance is used')});
  const showSettings = reg('admin.settings', 'tib.settings', gettext('Analytics Settings'), () => h.showSettings(),
    {hint: gettext('The administrator\'s configuration keys for Analytics and what each is now; read only')});

  const libNew = reg('library.new_job', 'tib.new', gettext('New job'), () => h.newJob(),
    {hint: gettext('Create a private local job')});
  const libImport = reg('library.import', 'tib.import_data', gettext('Import dashboards'), () => h.importBundle(),
    {enabled: editable && s.hasConnection, hint: gettext('Bring in the questions, charts and dashboards of a Superset or Metabase export')});
  const libExport = reg('library.export', 'tib.export_data', gettext('Export dashboards'), () => h.exportBundle(),
    {enabled: s.hasJob && s.hasDisplayAny, hint: gettext('Save the job as a Superset or Metabase export file')});
  const openEarlier = reg('library.open_earlier', 'tib.history', gettext('Open earlier designs'), () => h.openEarlier(),
    {hint: gettext('Open the earlier BI Questions & Dashboards and BI Library, which stay until their content is converted')});

  const ribbonTabs = [
    {
      id: `${pfx}.tab.library`,
      label: gettext('Library'),
      groups: [
        {id: 'create', label: gettext('Create'), controls: [{id: libNew, actionId: libNew, size: 'large'}, newCollection, duplicateJob]},
        {id: 'organise', label: gettext('Organise'), controls: [{id: moveJob, actionId: moveJob, size: 'large'}, renameJob, editCollection, editTags, togglePin, toggleBookmark]},
        {id: 'trash', label: gettext('Trash'), controls: [{id: restoreJob, actionId: restoreJob, size: 'large'}, deletePermanently, emptyTrash, trashLimits]},
        {id: 'exchange', label: gettext('Exchange'), controls: [{id: libImport, actionId: libImport, size: 'large'}, libExport, openEarlier]},
      ],
    },
    {
      id: `${pfx}.tab.job`,
      label: gettext('Job'),
      groups: [
        {id: 'job', label: gettext('Job'), controls: [{id: newJob, actionId: newJob, size: 'large'}, refreshList, remove]},
        {id: 'state', label: gettext('State'), controls: [{id: status, actionId: status, size: 'large'}, {id: shareJob, actionId: shareJob}]},
        {id: 'exchange', label: gettext('Exchange'), controls: [{id: importBundle, actionId: importBundle, size: 'large'}, exportBundle, convertLegacy]},
        {id: 'inspect', label: gettext('Inspect'), controls: [{id: showUsage, actionId: showUsage, size: 'large'}, compareRevision]},
        {id: 'project', label: gettext('Project'), controls: [{id: attachProject, actionId: attachProject, size: 'large'}]},
        {id: 'deliver', label: gettext('Deliver'), controls: [{id: newAlert, actionId: newAlert, size: 'large'}, newSubscription, manageDeliveries, manageEmbeds, managePublications, notifications]},
        {id: 'git', label: gettext('Git'), controls: [{id: gitHistory, actionId: gitHistory, size: 'large'}, gitSettings, projectGit]},
      ],
    },
    {
      id: `${pfx}.tab.data`,
      label: gettext('Data'),
      groups: [
        {id: 'connections', label: gettext('Connections'), controls: [{id: chooseConnections, actionId: chooseConnections, size: 'large'}]},
        {id: 'datasource', label: gettext('DataSources'), controls: [
          {id: newDatasource, actionId: newDatasource, size: 'large'}, editDatasource, showRows, removeDatasource]},
        {id: 'cache', label: gettext('Cache'), controls: [{id: refreshData, actionId: refreshData, size: 'large'}]},
        {id: 'combine', label: gettext('Combine'), controls: [{id: newJoin, actionId: newJoin, size: 'large'}]},
      ],
    },
    {
      id: `${pfx}.tab.display`,
      label: gettext('Display'),
      groups: [{id: 'display', label: gettext('Display'), controls: [{id: newDisplay, actionId: newDisplay, size: 'large'}, editDisplay, removeDisplay, ...(s.aiAvailable ? [aiDraft] : [])]},
        {id: 'dashboard', label: gettext('Dashboard'), controls: [{id: newDashboard, actionId: newDashboard, size: 'large'}, editDashboard, removeDashboard]}],
    },
    {
      id: `${pfx}.tab.monitor`,
      label: gettext('Monitor'),
      groups: [
        {id: 'monitor', label: gettext('Monitor'), controls: [{id: showMonitor, actionId: showMonitor, size: 'large'}]},
        {id: 'allowance', label: gettext('Allowance'), controls: [{id: showAllowance, actionId: showAllowance, size: 'large'}]},
        {id: 'settings', label: gettext('Settings'), controls: [{id: showSettings, actionId: showSettings, size: 'large'}]},
      ],
    },
  ];
  return {actions, ribbonTabs};
}

/**
 * The application's menus (docs/ANALYTICS_MODULE.md 9.1): Library (10), Edit (20), View (30), Dashboard (45) and Share & Deliver (50).
 * The Query menu (40) belongs to the display editor and the query builder and arrives with them (phases 3 and 5); Share and
 * Deliver items arrive with phases 4 and 6. Every item names a registered action, so each has a handler.
 */
export function buildAnalyticsMenus(pfx) {
  const item = (suffix, label, iconKey, index) => ({id: `${pfx}.${suffix}`, actionId: `${pfx}.${suffix}`, label, iconKey, index});
  return [
    {name: 'analytics-library', label: gettext('Library'), index: 10, items: [
      item('library.new_job', gettext('New job'), 'tib.new', 10),
      item('job.refresh', gettext('Refresh the job list'), 'tib.refresh', 20),
      item('job.status', gettext('Job status'), 'tib.job_status', 30),
      item('job.attach_project', gettext('Project'), 'tib.attach_project', 40),
      item('job.git_history', gettext('Git history'), 'tib.git_history', 50),
      item('job.git_settings', gettext('Git settings'), 'tib.git_settings', 60),
      item('job.project_git', gettext('Project Git settings'), 'tib.git_settings', 70),
      item('library.open_earlier', gettext('Open earlier designs'), 'tib.history', 80),
      item('library.new_collection', gettext('New collection'), 'tib.cat_create_object', 12),
      item('library.duplicate', gettext('Duplicate job'), 'tib.record_duplicate', 14),
      item('library.move', gettext('Move to a collection'), 'tib.move_collection', 16),
      item('library.rename', gettext('Rename job'), 'tib.metadata', 17),
      item('library.edit_collection', gettext('Rename or move collection'), 'tib.metadata', 18),
      item('library.tags', gettext('Tags'), 'tib.fields', 19),
      item('library.pin', gettext('Pin'), 'tib.freeze_column', 22),
      item('library.bookmark', gettext('Bookmark'), 'tib.bookmark', 24),
      item('job.remove', gettext('Move to trash'), 'tib.move_to_trash', 90),
      item('library.restore', gettext('Restore from trash'), 'tib.autorefresh', 92),
      item('library.delete_permanently', gettext('Delete permanently'), 'tib.cat_drop_object', 94),
      item('library.empty_trash', gettext('Empty trash'), 'tib.empty_trash', 96),
    ]},
    {name: 'analytics-edit', label: gettext('Edit'), index: 20, items: [
      item('data.connections', gettext('Choose connections'), 'tib.connection_details', 10),
      item('data.new_datasource', gettext('New datasource'), 'tib.new_datasource', 20),
      item('data.edit_datasource', gettext('Edit datasource'), 'tib.edit_item', 30),
      item('data.remove_datasource', gettext('Remove datasource'), 'tib.remove_item', 40),
      item('data.join_builder', gettext('Join builder'), 'tib.join_builder', 50),
      item('display.new', gettext('New display'), 'tib.new_display', 60),
      item('display.edit', gettext('Edit display'), 'tib.edit_item', 70),
      item('display.remove', gettext('Remove display'), 'tib.remove_item', 80),
      item('display.ai_draft', gettext('Draft with AI'), 'tib.ai_draft', 90),
    ]},
    {name: 'analytics-view', label: gettext('View'), index: 30, items: [
      item('job.usage', gettext('Where used'), 'tib.cmp_right_target', 5),
      item('job.compare', gettext('Compare with the earlier revision'), 'tib.checkpoint_diff', 6),
      item('data.preview', gettext('Show rows'), 'tib.show_rows', 10),
      item('data.refresh_now', gettext('Refresh now'), 'tib.refresh', 20),
      item('monitor.open', gettext('Monitor'), 'tib.monitor', 30),
      item('monitor.allowance', gettext('Allowances'), 'tib.allowance', 35),
      item('admin.settings', gettext('Analytics Settings'), 'tib.settings', 40),
    ]},
    {name: 'analytics-dashboard', label: gettext('Dashboard'), index: 45, items: [
      item('dashboard.new', gettext('New dashboard'), 'tib.new_dashboard', 10),
      item('dashboard.edit', gettext('Edit dashboard'), 'tib.edit_item', 20),
      item('dashboard.remove', gettext('Remove dashboard'), 'tib.remove_item', 30),
    ]},
    {name: 'analytics-share', label: gettext('Share & Deliver'), index: 50, items: [
      item('job.share', gettext('Share'), 'tib.share', 5),
      item('job.deliveries', gettext('Alerts and subscriptions'), 'tib.bi_alerts', 6),
      item('job.new_alert', gettext('New alert'), 'tib.new_alert', 7),
      item('job.new_subscription', gettext('New subscription'), 'tib.new_subscription', 8),
      item('job.embeds', gettext('Embeds'), 'tib.embed', 9),
      item('job.publications', gettext('Dashboard server'), 'tib.dashboard_server', 10),
      item('job.notifications', gettext('Notifications'), 'tib.notifications', 11),
      item('library.import', gettext('Import dashboards'), 'tib.import_data', 10),
      item('library.export', gettext('Export dashboards'), 'tib.export_data', 20),
      item('job.convert', gettext('Convert earlier designs'), 'tib.convert_designs', 30),
    ]},
  ];
}
