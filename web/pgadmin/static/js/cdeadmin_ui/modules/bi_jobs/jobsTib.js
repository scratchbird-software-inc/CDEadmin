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
  const editable = s.hasJob && !s.frozen;

  const newJob = reg('job.new', 'tib.new', gettext('New job'), () => h.newJob(),
    {hint: gettext('Create a private local job')});
  const refreshList = reg('job.refresh', 'tib.refresh', gettext('Refresh the job list'), () => h.refreshJobs());
  const remove = reg('job.remove', 'tib.record_delete', gettext('Delete job'), () => h.deleteJob(),
    {enabled: editable, hint: gettext('Delete the job and its private caches')});
  const status = reg('job.status', 'action.properties', gettext('Job status'), () => h.status(),
    {enabled: s.hasJob, hint: gettext('Move the job between WIP, DRAFT, PENDING and APPROVED, or make a new revision')});

  const chooseConnections = reg('data.connections', 'tib.connection_details', gettext('Choose connections'), () => h.chooseConnections(),
    {enabled: editable, hint: gettext('Choose among the connections open in the Data Navigator')});

  const newDatasource = reg('data.new_datasource', 'tib.new', gettext('New datasource'), () => h.newDatasource(),
    {enabled: editable && s.hasConnection, hint: gettext('A table, view or selectable procedure of a connection, or a local table')});
  const editDatasource = reg('data.edit_datasource', 'action.edit', gettext('Edit datasource'), () => h.editDatasource(),
    {enabled: editable && s.hasDatasource});
  const removeDatasource = reg('data.remove_datasource', 'tib.record_delete', gettext('Remove datasource'), () => h.removeDatasource(),
    {enabled: editable && s.hasDatasource});
  const refreshData = reg('data.refresh_now', 'tib.refresh', gettext('Refresh now'), () => h.refreshData(),
    {enabled: s.hasJob && s.cached, hint: gettext('Copy the remote rows into the local BI database now')});
  const showRows = reg('data.preview', 'tib.data', gettext('Show rows'), () => h.showRows(),
    {enabled: s.hasDatasource, hint: gettext('Show the first rows of the selected datasource')});

  const newDisplay = reg('display.new', 'tib.new', gettext('New display'), () => h.newDisplay(),
    {enabled: editable && s.hasDatasourceAny, hint: gettext('Draw a datasource as a table, chart or KPI')});
  const editDisplay = reg('display.edit', 'action.edit', gettext('Edit display'), () => h.editDisplay(), {enabled: editable && s.hasDisplay});
  const removeDisplay = reg('display.remove', 'tib.record_delete', gettext('Remove display'), () => h.removeDisplay(), {enabled: editable && s.hasDisplay});

  const newDashboard = reg('dashboard.new', 'tib.new', gettext('New dashboard'), () => h.newDashboard(),
    {enabled: editable && s.hasDisplayAny, hint: gettext('Show several displays together with filters')});
  const editDashboard = reg('dashboard.edit', 'action.edit', gettext('Edit dashboard'), () => h.editDashboard(), {enabled: editable && s.hasDashboard});
  const removeDashboard = reg('dashboard.remove', 'tib.record_delete', gettext('Remove dashboard'), () => h.removeDashboard(), {enabled: editable && s.hasDashboard});

  const importBundle = reg('job.import', 'tib.import_data', gettext('Import dashboards'), () => h.importBundle(),
    {enabled: editable && s.hasConnection, hint: gettext('Bring in the questions, charts and dashboards of a Superset or Metabase export')});

  const exportBundle = reg('job.export', 'tib.export_data', gettext('Export dashboards'), () => h.exportBundle(),
    {enabled: s.hasJob && s.hasDisplayAny, hint: gettext('Save the job as a Superset or Metabase export file')});

  const convertLegacy = reg('job.convert', 'tib.import_data', gettext('Convert earlier BI designs'), () => h.convertLegacy(),
    {enabled: editable && s.hasConnection, hint: gettext('Copy the questions and dashboards of the earlier BI module into this job')});

  const newJoin = reg('data.join_builder', 'tib.new', gettext('Join builder'), () => h.newJoin(),
    {enabled: editable && s.joinable, hint: gettext('Join cached datasources on the local cache')});

  const gitSettings = reg('job.git_settings', 'action.properties', gettext('Git settings'), () => h.gitSettings(),
    {hint: gettext('Where the history of jobs is kept in Git (application default)')});
  const projectGit = reg('job.project_git', 'action.properties', gettext('Project Git settings'), () => h.projectGit(),
    {enabled: s.hasJob && s.hasProject, hint: gettext('The Git settings of the job\'s project, and which of them follow the application default')});
  const gitHistory = reg('job.git_history', 'tib.history', gettext('Git history'), () => h.gitHistory(),
    {enabled: s.hasJob, hint: gettext('The commits of this job, and a commit on request')});

  const attachProject = reg('job.attach_project', 'tib.connection_details', gettext('Project'), () => h.attachProject(),
    {enabled: s.hasJob, hint: gettext('Attach this job to a project, or detach it')});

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
        {id: 'create', label: gettext('Create'), controls: [{id: libNew, actionId: libNew, size: 'large'}]},
        {id: 'exchange', label: gettext('Exchange'), controls: [{id: libImport, actionId: libImport, size: 'large'}, libExport, openEarlier]},
      ],
    },
    {
      id: `${pfx}.tab.job`,
      label: gettext('Job'),
      groups: [
        {id: 'job', label: gettext('Job'), controls: [{id: newJob, actionId: newJob, size: 'large'}, refreshList, remove]},
        {id: 'state', label: gettext('State'), controls: [{id: status, actionId: status, size: 'large'}]},
        {id: 'exchange', label: gettext('Exchange'), controls: [{id: importBundle, actionId: importBundle, size: 'large'}, exportBundle, convertLegacy]},
        {id: 'project', label: gettext('Project'), controls: [{id: attachProject, actionId: attachProject, size: 'large'}]},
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
      groups: [{id: 'display', label: gettext('Display'), controls: [{id: newDisplay, actionId: newDisplay, size: 'large'}, editDisplay, removeDisplay]},
        {id: 'dashboard', label: gettext('Dashboard'), controls: [{id: newDashboard, actionId: newDashboard, size: 'large'}, editDashboard, removeDashboard]}],
    },
  ];
  return {actions, ribbonTabs};
}
