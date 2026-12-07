/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * BI Jobs (docs/ANALYTICS_JOB_MODEL.md, approved 2026-12-01): the user's jobs grouped by type, a job's connections and
 * datasources, and a view of a datasource's rows. The Tabbed Icon Bar (jobsTib.js) is registered with the shell. The
 * connection picker and datasource dialog replace typing schema, table and endpoint names by hand. All state is in the
 * configuration store and the local BI database; this surface only calls the job routes.
 */

import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Banner} from '../../feedback/Indicators';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {ExplorerTreeEntryRow} from '../../projects/ProjectExplorer';
import {useProjectInstanceScope, useProjectShell} from '../../shell/ProjectShell';
import {Dialog} from '../../overlays/Dialog';
import {EmptyState} from '../../feedback/EmptyState';
import {BIJobsClient} from './jobsClient';
import {ConnectionsDialog} from './ConnectionsDialog';
import {DatasourceDialog} from './DatasourceDialog';
import {JobStatusDialog} from './JobStatusDialog';
import {CollectionDialog, MoveDialog, TagsDialog, TrashLimitDialog, TypedConfirmDialog} from './LibraryDialogs';
import {ShareDialog} from './ShareDialog';
import {MonitorDialog} from './MonitorDialog';
import {SettingsDialog} from './SettingsDialog';
import {DeliveryDialog, NotificationsDialog} from './DeliveryDialog';
import {EmbedDialog} from './EmbedDialog';
import {PublicationDialog} from './PublicationDialog';
import {AiDraftDialog} from './AiDraftDialog';
import {aiAvailable} from './aiModel';
import {CompareDialog, UsageDialog} from './InspectDialogs';
import {DisplayDialog} from './DisplayDialog';
import {DisplayView} from './DisplayView';
import {DashboardDialog} from './DashboardDialog';
import {DashboardView} from './DashboardView';
import {ImportDialog} from './ImportDialog';
import {ExportDialog} from './ExportDialog';
import {ConvertDialog} from './ConvertDialog';
import {JoinDialog} from './JoinDialog';
import {DrillDialog} from './DrillDialog';
import {GitHistoryDialog, GitSettingsDialog, ProjectGitDialog} from './GitDialogs';
import {ProjectDialog} from './ProjectDialog';
import {ProjectAssetClient} from '../../projects/ProjectAssetClient';
import {NO_INTERACTION, approvalText, downloadBundle, joinInputs, projectChoices, drillFilters, gitProblem, syncNote, attachableProjects, projectText} from './jobModel';
import {filterChoices} from './jobModel';
import {JOB_TYPES, buildNavigatorTree, cacheSummary, statusTone} from './jobModel';
import {buildJobsTiB, buildAnalyticsMenus} from './jobsTib';
import {QUERY_INTENT_EVENT, connectionFor, presetDatasource, takePendingIntent} from './queryIntent';

const cell = {padding: '4px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const TONE = {neutral: 'var(--sr-text-muted)', warning: 'var(--sr-warning)', success: 'var(--sr-success)'};

function StatusPill({status}) {
  return (
    <Box component="span" sx={{px: 1, py: '1px', borderRadius: 999, fontSize: '0.75rem', fontWeight: 600,
      border: `1px solid ${TONE[statusTone(status)]}`, color: TONE[statusTone(status)]}}>{status}</Box>
  );
}
StatusPill.propTypes = {status: PropTypes.string.isRequired};

export function BIJobsSurface({client: supplied}) {
  const shell = useProjectShell();
  const shellRef = useRef(shell);
  shellRef.current = shell;
  const instId = useProjectInstanceScope()?.instanceId || '';
  const client = useMemo(() => supplied ?? new BIJobsClient(), [supplied]);

  const [jobs, setJobs] = useState([]);
  const [library, setLibrary] = useState({collections: [], tags: [], recents: [], trash: {count: 0}, trashed: []});
  const [selectedNodeId, setSelectedNodeId] = useState('');
  const [selectedCollection, setSelectedCollection] = useState('');
  const [selectedId, setSelectedId] = useState('');
  const [job, setJob] = useState(null);
  const [cacheRows, setCacheRows] = useState({});
  const [selectedDs, setSelectedDs] = useState('');
  const [data, setData] = useState(null);
  const [selectedDisplay, setSelectedDisplay] = useState('');
  const [viewKey, setViewKey] = useState(0);
  const [selectedDashboard, setSelectedDashboard] = useState('');
  const [typedFilters, setTypedFilters] = useState({});
  const [filterOptions, setFilterOptions] = useState({});
  const [projects, setProjects] = useState([]);
  const [inter, setInter] = useState(NO_INTERACTION);
  const [drill, setDrill] = useState(null);
  const [gitInfo, setGitInfo] = useState(null);
  const [projectGitInfo, setProjectGitInfo] = useState(null);
  const [gitLog, setGitLog] = useState(null);
  const [gitNote, setGitNote] = useState('');
  const [gitCreds, setGitCreds] = useState([]);
  const [allProjects, setAllProjects] = useState([]);
  const [gitSettingsNote, setGitSettingsNote] = useState('');
  const [error, setError] = useState('');
  const [dialog, setDialog] = useState(null);
  const [aiCatalog, setAiCatalog] = useState(null);   // which AI providers may be used on this server (AN-AI-01); the control is hidden when none
  const [unread, setUnread] = useState(0);              // unread in-app notifications of the signed-in user (AN-DLV-07)
  const [dialogError, setDialogError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState(() => new Set(['my-jobs', 'type:private_local']));

  const loadJobs = useCallback(async () => {
    try {
      const [items, overview, trashed] = await Promise.all([client.libraryItems(), client.libraryOverview(), client.trashList()]);
      setJobs(items || []);
      setLibrary({...overview, trashed: trashed || []});
    } catch (e) {
      setError(e.message);
    }
  }, [client]);

  const loadJob = useCallback(async (id) => {
    if (!id) { setJob(null); return; }
    setLoading(true);
    try {
      const next = await client.get(id);
      setJob(next);
      if (next.level && client.opened) client.opened(id).catch(() => {});      // Recents (AN-LIB-17); organisation, never a revision
      const states = {};
      await Promise.all(next.datasources.filter((d) => d.mode !== 'live').map(async (d) => {
        try { states[d.name] = {mode: d.mode, ...(await client.cacheStatus(id, d.name))}; } catch { states[d.name] = {mode: d.mode, state: 'unknown'}; }
      }));
      setCacheRows(states);
    } catch (e) {
      setError(e.message);
      setJob(null);
    } finally {
      setLoading(false);
    }
  }, [client]);

  useEffect(() => { loadJobs(); }, [loadJobs]);
  useEffect(() => {
    (async () => {
      try { setAiCatalog(await client.aiProviders()); } catch { setAiCatalog(null); }      // AI is optional: a failed lookup only hides its control
    })();
  }, [client]);
  const loadUnread = useCallback(async () => {
    try {
      const r = await client.notifications(true);
      setUnread(r?.unread || 0);
    } catch {
      // the badge is a convenience: a failed poll leaves the last count and never breaks the surface
    }
  }, [client]);
  useEffect(() => {
    loadUnread();
    const timer = setInterval(loadUnread, 60000);
    return () => clearInterval(timer);
  }, [loadUnread]);

  // "New query datasource" from the table menu or the SQL Editor: ask which job takes it, then open the datasource dialog.
  const [intent, setIntent] = useState(() => takePendingIntent());
  useEffect(() => {
    const onIntent = (event) => { setIntent(event?.detail || null); takePendingIntent(); };
    window.addEventListener(QUERY_INTENT_EVENT, onIntent);
    return () => window.removeEventListener(QUERY_INTENT_EVENT, onIntent);
  }, []);
  useEffect(() => { loadJob(selectedId); setSelectedDs(''); setData(null); setSelectedDisplay(''); setSelectedDashboard(''); setTypedFilters({}); setInter(NO_INTERACTION); }, [selectedId, loadJob]);

  const run = async (fn, {close = true} = {}) => {
    setBusy(true);
    setDialogError('');
    try {
      await fn();
      setError('');                                        // the next successful action clears the last error (QA defect U5)
      if (close) setDialog(null);
      return true;
    } catch (e) {
      setDialogError(e.message);
      if (!close) setError(e.message);
      return false;
    } finally {
      setBusy(false);
    }
  };

  // Drill-through: the rows under a card under the whole active filter context.
  const openDrill = ({display: shown, category}) => {
    setDrill({display: shown, result: null, error: ''});
    client.displayDetail(job.job_id, shown.name, drillFilters(shown, filterChoices(typedFilters), inter, category))
      .then((result) => setDrill((cur) => (cur ? {...cur, result} : cur)))
      .catch((e) => setDrill((cur) => (cur ? {...cur, error: e.message} : cur)));
  };

  const updated = (next) => { setJob(next); loadJobs(); loadJob(next.job_id); };
  const datasource = job?.datasources.find((d) => d.name === selectedDs) || null;
  const display = job?.displays.find((d) => d.name === selectedDisplay) || null;
  const dashboard = job?.dashboards?.find((d) => d.name === selectedDashboard) || null;
  useEffect(() => {
    setFilterOptions({});
    if (!job || !dashboard || !dashboard.filters.length) return undefined;
    let live = true;
    client.filterValues(job.job_id, dashboard.name).then((r) => { if (live) setFilterOptions(r.values || {}); }).catch(() => {});
    return () => { live = false; };
  }, [client, job?.job_id, dashboard?.name, viewKey]);

  const showRows = useCallback(async (name = selectedDs) => {
    if (!job || !name) return;
    setError('');
    try {
      setData({name, ...(await client.rows(job.job_id, name, 50))});
    } catch (e) {
      setData(null);
      setError(e.message);
    }
  }, [client, job, selectedDs]);

  const refreshData = async () => {
    if (!job || !datasource) return;
    setBusy(true);
    setError('');
    try {
      const result = await client.refresh(job.job_id, datasource.name);
      if (result.outcome === 'failed') setError(`${datasource.name}: ${result.error}`);
      await loadJob(job.job_id);
      await showRows(datasource.name);
      setViewKey((k) => k + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const selectedCollectionRow = library.collections.find((x) => x.collection_id === selectedCollection);
  const handlers = {
    newJob: () => setDialog({type: 'new_job', name: '', description: ''}),
    refreshJobs: () => loadJobs(),
    deleteJob: () => job && setDialog({type: 'delete_job'}),
    newCollection: () => setDialog({type: 'collection', collection: null}),
    editCollection: () => { const c = library.collections.find((x) => x.collection_id === selectedCollection); if (c) setDialog({type: 'collection', collection: c}); },
    moveJob: () => job && setDialog({type: 'move', job: jobs.find((j) => j.job_id === job.job_id) || job}),
    renameJob: () => job && setDialog({type: 'rename', name: job.name}),
    editTags: () => setDialog({type: 'tags'}),
    togglePin: () => job && run(async () => { await client.setFlag(job.job_id, 'pinned', !listed?.pinned); await loadJobs(); }, {close: false}),
    toggleBookmark: () => job && run(async () => { await client.setFlag(job.job_id, 'bookmarked', !listed?.bookmarked); await loadJobs(); }, {close: false}),
    duplicateJob: () => job && run(async () => { const copy = await client.duplicateJob(job.job_id); await loadJobs(); setSelectedId(copy.job_id); }, {close: false}),
    trashJob: () => job && setDialog({type: 'delete_job'}),
    restoreJob: () => job && run(async () => { await client.restoreJob(job.job_id); await loadJobs(); }, {close: false}),
    deletePermanently: () => job && setDialog({type: 'delete_permanently'}),
    emptyTrash: () => setDialog({type: 'empty_trash'}),
    trashLimits: () => setDialog({type: 'trash_limits'}),
    showMonitor: () => setDialog({type: 'monitor', start: 'refresh'}),
    showAllowance: () => setDialog({type: 'monitor', start: 'allowance'}),
    showSettings: () => setDialog({type: 'settings'}),
    showUsage: () => {
      const target = display ? ['display', display.name] : dashboard ? ['dashboard', dashboard.name] : datasource ? ['datasource', datasource.name] : null;
      if (target) run(async () => setDialog({type: 'usage', usage: await client.usage(job.job_id, ...target)}), {close: false});
    },
    compareRevision: () => job && run(async () => setDialog({type: 'compare', diff: await client.compare(job.job_id)}), {close: false}),
    shareJob: () => (selectedCollectionRow ? setDialog({type: 'share', kind: 'collection', resource: {collection_id: selectedCollectionRow.collection_id, name: selectedCollectionRow.name}})
      : job && setDialog({type: 'share', kind: 'job', resource: job})),
    manageDeliveries: () => job && setDialog({type: 'delivery', start: 'list'}),
    newAlert: () => job && setDialog({type: 'delivery', start: 'new_alert'}),
    newSubscription: () => job && setDialog({type: 'delivery', start: 'new_subscription'}),
    showNotifications: () => setDialog({type: 'notifications'}),
    manageEmbeds: () => job && setDialog({type: 'embeds'}),
    managePublications: () => job && setDialog({type: 'publications'}),
    draftWithAi: () => job && setDialog({type: 'ai'}),
    status: () => job && setDialog({type: 'status'}),
    chooseConnections: () => setDialog({type: 'connections'}),
    newDatasource: () => setDialog({type: 'datasource', datasource: null}),
    editDatasource: () => datasource && setDialog({type: datasource.mode === 'joined' ? 'join' : 'datasource', datasource}),
    newJoin: () => setDialog({type: 'join', datasource: null}),
    removeDatasource: () => datasource && setDialog({type: 'remove_datasource'}),
    refreshData,
    showRows: () => showRows(),
    newDisplay: () => setDialog({type: 'display', display: null}),
    editDisplay: () => display && setDialog({type: 'display', display}),
    removeDisplay: () => display && setDialog({type: 'remove_display'}),
    importBundle: () => setDialog({type: 'import'}),
    openEarlier: () => shellRef.current?.openApplication?.('bi-designer'),
    attachProject: () => {
      setDialog({type: 'project'});
      new ProjectAssetClient().listProjects().then((list) => setAllProjects(Array.isArray(list) ? list : (list?.projects || list?.data || []))).catch(() => setAllProjects([]));
    },
    gitSettings: () => {
      setDialog({type: 'git_settings'}); setGitInfo(null); setGitSettingsNote('');
      client.gitSettings().then(setGitInfo).catch((e) => setDialogError(e.message));
      client.gitCredentials().then(setGitCreds).catch(() => setGitCreds([]));
    },
    projectGit: () => {
      if (!job?.project_ref) return;
      setDialog({type: 'project_git'}); setProjectGitInfo(null);
      client.projectGit(job.project_ref).then(setProjectGitInfo).catch((e) => setDialogError(e.message));
    },
    gitHistory: () => {
      setDialog({type: 'git_history'}); setGitLog(null); setGitNote('');
      client.gitHistory(job.job_id).then(setGitLog).catch((e) => setDialogError(e.message));
    },
    exportBundle: () => setDialog({type: 'export'}),
    convertLegacy: () => {
      setDialog({type: 'convert'});
      new ProjectAssetClient().listProjects().then((list) => setProjects(projectChoices(list))).catch(() => setProjects([]));
    },
    newDashboard: () => setDialog({type: 'dashboard', dashboard: null}),
    editDashboard: () => dashboard && setDialog({type: 'dashboard', dashboard}),
    removeDashboard: () => dashboard && setDialog({type: 'remove_dashboard'}),
  };
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;

  const listed = job ? jobs.find((j) => j.job_id === job.job_id) || (library.trashed || []).find((j) => j.job_id === job.job_id) : null;
  const tibState = {
    hasEarlier: !!job?.revision_of, level: job?.level, pinned: !!listed?.pinned, bookmarked: !!listed?.bookmarked, trashed: !!job && !jobs.some((j) => j.job_id === job.job_id),
    trashCount: library.trash?.count || 0, hasCollection: !!selectedCollectionRow, collectionLevel: selectedCollectionRow?.level, hasLibrary: true,
    hasJob: !!job, hasProject: !!job?.project_ref, frozen: !!job?.frozen, hasConnection: !!job?.connections.length, hasDatasource: !!datasource, joinable: joinInputs(job).length >= 2,
    cached: datasource?.mode === 'cached', hasDatasourceAny: !!job?.datasources.length, hasDisplay: !!display, hasDisplayAny: !!job?.displays.length, hasDashboard: !!dashboard, unread, aiAvailable: aiAvailable(aiCatalog),
  };
  const statusText = job ? [job.name, job.status, `v${job.revision}`, `${job.connections.length} ${gettext('connections')}`,
    `${job.datasources.length} ${gettext('datasources')}`, projectText(job, projectChoices(allProjects)), approvalText(job)].filter(Boolean).join('  |  ') : gettext('Analytics');
  const tibKey = JSON.stringify(tibState);
  useEffect(() => {
    const current = shellRef.current;
    if (!current?.updateInstance || !instId) return;
    const proxy = Object.fromEntries(Object.keys(handlersRef.current).map((name) => [name, (...args) => handlersRef.current[name](...args)]));
    const {actions, ribbonTabs} = buildJobsTiB({pfx: `analytics.${instId}`, state: tibState, handlers: proxy});
    current.updateInstance(instId, {actions, ribbonTabs, menus: buildAnalyticsMenus(`analytics.${instId}`), ribbonMode: 'ms-grouped', useUnderTabs: true,
      renderStatus: () => <span aria-label="Status">{statusText}</span>});
  // tibKey stands for tibState, which is rebuilt on every render.
  }, [instId, tibKey, statusText]);

  const nav = useMemo(() => buildNavigatorTree(jobs, expanded, library), [jobs, expanded, library]);
  const activeNode = nav.rows.find((r) => r.id === selectedNodeId) || nav.rows.find((r) => r.id === selectedId) || null;
  const selectNode = (n) => {
    setError('');
    setSelectedNodeId(n.id);
    if (n.job) { setSelectedCollection(''); setSelectedId(n.jobId || n.id); return; }
    setSelectedCollection(n.collectionId || '');
    if (n.inode) toggleNode(n);
  };
  const toggleNode = (node) => setExpanded((cur) => {
    const next = new Set(cur);
    if (next.has(node.id)) next.delete(node.id); else next.add(node.id);
    return next;
  });

  // Which job takes the incoming query datasource: a WIP job (an approved job is frozen). The choice opens the datasource dialog.
  const wipJobs = jobs.filter((j) => j.status === 'WIP');
  const [intentJobId, setIntentJobId] = useState('');
  useEffect(() => {
    if (intent && !intentJobId && wipJobs.length === 1) setIntentJobId(wipJobs[0].job_id);
  }, [intent, intentJobId, wipJobs.length]);
  const chooseIntentJob = (id) => { setIntentJobId(id); setSelectedId(id); };
  useEffect(() => {
    if (!intent || !intentJobId || job?.job_id !== intentJobId) return undefined;
    let live = true;
    (async () => {
      let parsed = null;
      if (intent.kind === 'sql' && connectionFor(job, intent)) {
        try { parsed = await client.remoteBuilder(intent.serverId, {operation: 'parse', sql: intent.sql}); } catch { parsed = null; }
      }
      if (!live) return;
      if (!connectionFor(job, intent)) {
        setError(gettext('This job does not use the connection the query came from. Choose it under Connections, then pick the connection in the dialog.'));
      }
      setDialog({type: 'datasource', datasource: presetDatasource(intent, job, parsed)});
      setIntent(null);
      setIntentJobId('');
    })();
    return () => { live = false; };
  }, [intent, intentJobId, job, client]);

  const submitNewJob = () => run(async () => {
    const created = await client.create({name: dialog.name, description: dialog.description});
    await loadJobs();
    setSelectedId(created.job_id);
  });

  return (
    <Box component="section" aria-label={gettext('Analytics')} sx={{height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column'}}>
      {error && <Box sx={{p: 1}}><Banner status="error" onClose={() => setError('')}>{error}</Banner></Box>}
      <Box sx={{display: 'flex', flex: 1, minHeight: 0}}>
        <Box sx={{width: 260, flexShrink: 0, display: 'flex', flexDirection: 'column', borderRight: '1px solid var(--sr-border-subtle)'}}>
          <Box sx={{px: 1.5, py: 1, fontWeight: 700, borderBottom: '1px solid var(--sr-border-subtle)'}}>{gettext('Job Navigator')}</Box>
          {/* The rows sit in a <section>, as in the Project Navigator: the global rule `.file-tree > div` makes every direct div child of a
              .file-tree an absolutely positioned full-height box, which stacked all the rows on top of each other. */}
          <Box className="file-tree" role="tree" aria-label={gettext('Jobs')} sx={{flex: 1, overflow: 'auto', position: 'relative', minHeight: 120, display: 'flex', flexDirection: 'column'}}>
            <section role="presentation" style={{display: 'flex', flexDirection: 'column', width: '100%'}}>
              {nav.rows.map((node) => (
                <ExplorerTreeEntryRow key={node.id} node={node} activeNode={activeNode}
                  onToggle={toggleNode}
                  onSelect={selectNode}
                  onActivate={(n) => n.job && selectNode(n)} />
              ))}
            </section>
          </Box>
        </Box>

        <Box sx={{flex: 1, overflow: 'auto', p: 1.5}}>
          {!job && !loading && (
            <EmptyState message={jobs.length ? gettext('Select a job in the list, or create a new one.') : gettext('No jobs yet. Create a job to bring data from your connections together.')}
              action={<Button intent="primary" onClick={handlers.newJob}>{gettext('New job')}</Button>} />
          )}
          {job && (
            <Stack gap="standard">
              <Box sx={{display: 'flex', alignItems: 'center', gap: 1}}>
                <Box component="h2" sx={{m: 0, fontSize: '1.1rem'}}>{job.name}</Box>
                <StatusPill status={job.status} />
                <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>
                  {`v${job.revision} · ${JOB_TYPES.find((t) => t.id === job.type)?.label || job.type}${job.project_ref ? ` · ${gettext('project')} ${job.project_ref}` : ''}`}
                  {job.frozen ? ` · ${gettext('frozen: make a new revision to change it')}` : ''}
                </Box>
              </Box>
              {job.description && <Box sx={{fontSize: '0.8125rem'}}>{job.description}</Box>}

              <Box sx={{display: 'flex', alignItems: 'center', justifyContent: 'space-between'}}>
                <Box sx={{fontWeight: 600}}>{gettext('Connections')}</Box>
                <Button disabled={job.frozen} onClick={handlers.chooseConnections}>{gettext('Choose connections…')}</Button>
              </Box>
              {!job.connections.length && <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>{gettext('No connection yet. Open a connection in the Data Navigator, then choose it here.')}</Box>}
              {job.connections.length > 0 && (
                <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
                  <thead><tr>{[gettext('Connection'), gettext('Engine'), gettext('Account'), gettext('Database')].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
                  <tbody>{job.connections.map((c) => (
                    <tr key={c.connection_ref}><td style={cell}><b>{c.label}</b></td><td style={cell}>{c.engine}</td><td style={cell}>{c.account_name}</td><td style={cell}>{c.database_name}</td></tr>
                  ))}</tbody>
                </Box>
              )}

              <Box sx={{display: 'flex', alignItems: 'center', justifyContent: 'space-between', mt: 1}}>
                <Box sx={{fontWeight: 600}}>{gettext('DataSources')}</Box>
                <Button disabled={job.frozen || !job.connections.length} onClick={handlers.newDatasource}>{gettext('New datasource…')}</Button>
              </Box>
              {!job.datasources.length && <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>{gettext('No datasource yet.')}</Box>}
              {job.datasources.length > 0 && (
                <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
                  <thead><tr>{[gettext('Name'), gettext('Mode'), gettext('Connection'), gettext('Object'), gettext('State')].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
                  <tbody>{job.datasources.map((d) => (
                    <tr key={d.name} onClick={() => { setSelectedDs(d.name); showRows(d.name); }} aria-selected={selectedDs === d.name}
                      style={{cursor: 'pointer', background: selectedDs === d.name ? 'var(--sr-selection, #dbeafe)' : 'transparent'}}>
                      <td style={cell}><b>{d.name}</b></td><td style={cell}>{d.mode}</td>
                      <td style={cell}>{job.connections.find((c) => c.connection_ref === d.connection_ref)?.label || (d.mode === 'local' || d.mode === 'joined' ? '—' : d.connection_ref)}</td>
                      <td style={cell}>{d.object ? d.object.name : (d.derived ? `${gettext('join of')} ${d.derived.inputs.join(' + ')}` : gettext('local table'))}</td>
                      <td style={cell}>{cacheSummary(cacheRows[d.name] || {mode: d.mode})}</td>
                    </tr>
                  ))}</tbody>
                </Box>
              )}

              <Box sx={{display: 'flex', alignItems: 'center', justifyContent: 'space-between', mt: 1}}>
                <Box sx={{fontWeight: 600}}>{gettext('Displays')}</Box>
                <Button disabled={job.frozen || !job.datasources.length} onClick={handlers.newDisplay}>{gettext('New display…')}</Button>
              </Box>
              {!job.displays.length && <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>{gettext('No display yet. A display draws a datasource as a table, chart or KPI.')}</Box>}
              {job.displays.length > 0 && (
                <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
                  <thead><tr>{[gettext('Name'), gettext('Display as'), gettext('Datasource')].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
                  <tbody>{job.displays.map((d) => (
                    <tr key={d.name} onClick={() => setSelectedDisplay(d.name)} aria-selected={selectedDisplay === d.name}
                      style={{cursor: 'pointer', background: selectedDisplay === d.name ? 'var(--sr-selection, #dbeafe)' : 'transparent'}}>
                      <td style={cell}><b>{d.name}</b></td><td style={cell}>{d.chart_type}</td><td style={cell}>{(d.datasources || []).join(', ')}</td>
                    </tr>
                  ))}</tbody>
                </Box>
              )}
              {display && <DisplayView client={client} jobId={job.job_id} display={display} refreshKey={viewKey} />}

              <Box sx={{display: 'flex', alignItems: 'center', justifyContent: 'space-between', mt: 1}}>
                <Box sx={{fontWeight: 600}}>{gettext('Dashboards')}</Box>
                <Button disabled={job.frozen || !job.displays.length} onClick={handlers.newDashboard}>{gettext('New dashboard…')}</Button>
              </Box>
              {!(job.dashboards || []).length && <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>{gettext('No dashboard yet. A dashboard shows several displays together, with filters.')}</Box>}
              {(job.dashboards || []).length > 0 && (
                <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
                  <thead><tr>{[gettext('Name'), gettext('Displays'), gettext('Filters')].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
                  <tbody>{job.dashboards.map((b) => (
                    <tr key={b.name} onClick={() => { setSelectedDashboard(b.name); setTypedFilters({}); setInter(NO_INTERACTION); }} aria-selected={selectedDashboard === b.name}
                      style={{cursor: 'pointer', background: selectedDashboard === b.name ? 'var(--sr-selection, #dbeafe)' : 'transparent'}}>
                      <td style={cell}><b>{b.name}</b></td><td style={cell}>{b.displays.join(', ')}</td><td style={cell}>{b.filters.map((f) => f.label).join(', ')}</td>
                    </tr>
                  ))}</tbody>
                </Box>
              )}
              {dashboard && (
                <DashboardView client={client} job={job} dashboard={dashboard} viewKey={viewKey} typedFilters={typedFilters} setTypedFilters={setTypedFilters}
                  filterOptions={filterOptions} inter={inter} setInter={setInter} onDrill={openDrill} />
              )}

              {data && (
                <>
                  <Box sx={{fontWeight: 600, mt: 1}}>{`${gettext('Rows')}: ${data.name}`}</Box>
                  {(data.warnings || []).map((w, i) => <Banner key={i} status="warning">{w.message}</Banner>)}
                  <Box sx={{overflow: 'auto', maxHeight: 280, border: '1px solid var(--sr-border-subtle)'}}>
                    <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
                      <thead><tr>{data.columns.filter((c) => c !== '_locally_edited').map((c) => <th key={c} style={cell}>{c}</th>)}</tr></thead>
                      <tbody>{data.rows.map((r, i) => (
                        <tr key={i} style={data.columns.includes('_locally_edited') && r[r.length - 1] ? {background: 'rgba(217, 119, 6, 0.12)'} : undefined}>
                          {r.slice(0, data.columns.filter((c) => c !== '_locally_edited').length).map((v, j) => <td key={j} style={cell}>{v === null || v === undefined ? '' : String(v)}</td>)}
                        </tr>
                      ))}</tbody>
                    </Box>
                  </Box>
                </>
              )}
            </Stack>
          )}
        </Box>
      </Box>

      <ConnectionsDialog open={dialog?.type === 'connections'} saved={job?.connections || []} busy={busy}
        onClose={() => setDialog(null)}
        onSave={(rows) => run(async () => updated(await client.setConnections(job.job_id, rows, job.version)))} />
      <DatasourceDialog open={dialog?.type === 'datasource'} job={job} datasource={dialog?.datasource} client={client} busy={busy}
        error={dialog?.type === 'datasource' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(ds) => run(async () => { updated(await client.saveDatasource(job.job_id, ds, job.version)); setSelectedDs(ds.name); })} />
      <JobStatusDialog open={dialog?.type === 'status'} job={job} client={client} onClose={() => setDialog(null)}
        onMoved={(next) => { updated(next); setDialog(null); setError(gitProblem(next)); }}
        onNewRevision={(next) => { loadJobs(); setSelectedId(next.job_id); setDialog(null); }} />

      <DisplayDialog open={dialog?.type === 'display'} job={job} display={dialog?.display} draft={!!dialog?.draft} busy={busy}
        error={dialog?.type === 'display' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(d) => run(async () => { updated(await client.saveDisplay(job.job_id, d, job.version)); setSelectedDisplay(d.name); })} />

      <ExportDialog open={dialog?.type === 'export'} busy={busy} error={dialog?.type === 'export' ? dialogError : ''} onClose={() => setDialog(null)}
        onPrepare={async (target) => { let r = null; await run(async () => { r = await client.exportBundle(job.job_id, target); }, {close: false}); return r; }}
        onDownload={(result) => downloadBundle(result)} />

      <ProjectDialog open={dialog?.type === 'project'} job={job} projects={attachableProjects(allProjects)} busy={busy} error={dialog?.type === 'project' ? dialogError : ''}
        onClose={() => setDialog(null)} onSave={(ref) => run(async () => { updated(await client.attachProject(job.job_id, ref)); })} />

      <ProjectGitDialog open={dialog?.type === 'project_git'} info={projectGitInfo} busy={busy} error={dialog?.type === 'project_git' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(scope, settings) => run(async () => { setProjectGitInfo(await client.saveProjectGit(job.project_ref, scope, settings)); }, {close: false})} />

      <GitSettingsDialog open={dialog?.type === 'git_settings'} info={gitInfo} credentials={gitCreds} note={gitSettingsNote} busy={busy}
        error={dialog?.type === 'git_settings' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(settings) => run(async () => { await client.saveGitSettings(settings); })}
        onSaveCredential={({host, username, secret, kind}) => run(async () => {
          const saved = await client.saveGitCredential(host, username, secret, kind);
          setGitCreds(await client.gitCredentials());
          setGitSettingsNote(`${gettext('Credential saved for')} ${saved.host}`);
        }, {close: false})}
        onDeleteCredential={(host) => run(async () => { await client.deleteGitCredential(host); setGitCreds(await client.gitCredentials()); }, {close: false})}
        onClone={async ({url, folder, branch}) => run(async () => {
          const cloned = await client.gitClone(url, folder, branch);
          setGitSettingsNote(`${gettext('Cloned into')} ${cloned.repository}. ${gettext('Press Save to use it for the history of jobs.')}`);
        }, {close: false})} />

      <GitHistoryDialog open={dialog?.type === 'git_history'} job={job} history={gitLog} busy={busy} note={gitNote} error={dialog?.type === 'git_history' ? dialogError : ''}
        onClose={() => setDialog(null)}
        onRestore={(commit) => run(async () => {
          const restored = await client.gitRestore(job.job_id, commit);
          await loadJobs();
          setSelectedId(restored.job.job_id);
          setDialog(null);
        })}
        onSync={(kind) => run(async () => {
          const result = kind === 'pull' ? await client.gitPull(job.job_id) : await client.gitPush(job.job_id);
          setGitNote(syncNote(kind, result));
          setGitLog(await client.gitHistory(job.job_id));
        }, {close: false})}
        onCommit={(message) => run(async () => {
          const result = await client.gitCommit(job.job_id, message);
          setGitNote(result.state === 'unchanged' ? gettext('Nothing changed since the last commit.') : `${gettext('Committed')} ${String(result.commit).slice(0, 8)}`);
          setGitLog(await client.gitHistory(job.job_id));
        }, {close: false})} />

      <DrillDialog open={!!drill} display={drill?.display} result={drill?.result} error={drill?.error || ''} onClose={() => setDrill(null)} />

      <JoinDialog open={dialog?.type === 'join'} job={job} datasource={dialog?.datasource} busy={busy} error={dialog?.type === 'join' ? dialogError : ''}
        onClose={() => setDialog(null)} onPreview={(def) => client.joinSql(job.job_id, def)}
        onSave={(def) => run(async () => { updated(await client.saveDatasource(job.job_id, def, job.version)); setSelectedDs(def.name); })} />

      <ConvertDialog open={dialog?.type === 'convert'} job={job} projects={projects} busy={busy} error={dialog?.type === 'convert' ? dialogError : ''}
        onClose={() => setDialog(null)}
        onCheck={async (project, ref) => { let r = null; await run(async () => { r = await client.convertLegacy(job.job_id, project, ref, false); }, {close: false}); return r; }}
        onConvert={(project, ref) => run(async () => { const r = await client.convertLegacy(job.job_id, project, ref, true); updated(r.job); })} />

      <ImportDialog open={dialog?.type === 'import'} job={job} busy={busy} error={dialog?.type === 'import' ? dialogError : ''}
        onClose={() => setDialog(null)}
        onCheck={async (source, file, ref) => { let r = null; await run(async () => { r = await client.importBundle(job.job_id, source, file, ref, false); }, {close: false}); return r; }}
        onImport={(source, file, ref) => run(async () => { const r = await client.importBundle(job.job_id, source, file, ref, true); updated(r.job); })} />

      <DashboardDialog open={dialog?.type === 'dashboard'} job={job} dashboard={dialog?.dashboard} busy={busy}
        error={dialog?.type === 'dashboard' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(d) => run(async () => { updated(await client.saveDashboard(job.job_id, d, job.version)); setSelectedDashboard(d.name); })} />

      <Dialog open={Boolean(intent) && !intentJobId} title={gettext('Add a query datasource')} size="small"
        onClose={() => { setIntent(null); }}
        actions={(<><Button onClick={() => setIntent(null)}>{gettext('Cancel')}</Button>
          <Button onClick={() => { setIntent(null); setDialog({type: 'new_job', name: '', description: ''}); }}>{gettext('New job...')}</Button></>)}>
        <Stack gap="standard">
          <Box>{intent?.kind === 'table' ?
            gettext('The query datasource reads the table %s.').replace('%s', (intent?.relation || []).join('.')) :
            gettext('The query datasource takes the SQL you wrote in the SQL Editor.')}</Box>
          <Select label={gettext('Add it to the job')} value={intentJobId} onChange={chooseIntentJob}
            options={wipJobs.map((j) => ({value: j.job_id, label: j.name}))}
            helperText={wipJobs.length ? gettext('Only a job that is still WIP can take a new datasource.') : gettext('There is no WIP job yet: create one first.')} />
        </Stack>
      </Dialog>

      <CollectionDialog open={dialog?.type === 'collection'} collection={dialog?.collection} collections={library.collections} busy={busy}
        error={dialog?.type === 'collection' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(v) => run(async () => {
          if (dialog.collection) {
            const id = dialog.collection.collection_id;
            if (v.name !== dialog.collection.name) await client.updateCollection(id, {name: v.name});
            if ((v.parent_id || null) !== (dialog.collection.parent_id || null)) await client.updateCollection(id, {parent_id: v.parent_id});
          } else {
            await client.createCollection(v.name, v.parent_id);
          }
          await loadJobs();
        })} />

      <MoveDialog open={dialog?.type === 'move'} job={dialog?.job} collections={library.collections} busy={busy}
        error={dialog?.type === 'move' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(collectionId) => run(async () => { await client.moveJob(dialog.job.job_id, collectionId); await loadJobs(); })} />

      <TagsDialog open={dialog?.type === 'tags'} job={listed ? {...listed, tags: job?.tags || listed.tags} : job} tags={library.tags || []}
        canEdit={job ? job.level !== 'view' : false} busy={busy} error={dialog?.type === 'tags' ? dialogError : ''} onClose={() => setDialog(null)}
        onAdd={(t) => run(async () => { await client.addTag(job.job_id, t); await loadJob(job.job_id); await loadJobs(); }, {close: false})}
        onRemove={(t) => run(async () => { await client.removeTag(job.job_id, t); await loadJob(job.job_id); await loadJobs(); }, {close: false})}
        onRename={(a, b) => run(async () => { await client.renameTag(a, b); if (job) await loadJob(job.job_id); await loadJobs(); }, {close: false})}
        onDelete={(t) => run(async () => { await client.deleteTag(t); if (job) await loadJob(job.job_id); await loadJobs(); }, {close: false})} />

      <UsageDialog open={dialog?.type === 'usage'} usage={dialog?.usage} onClose={() => setDialog(null)} />
      <CompareDialog open={dialog?.type === 'compare'} diff={dialog?.diff} onClose={() => setDialog(null)} />

      <ShareDialog open={dialog?.type === 'share'} kind={dialog?.kind || 'job'} resource={dialog?.resource} client={client} onClose={() => setDialog(null)}
        onChanged={() => { loadJobs(); if (job) loadJob(job.job_id); }} />

      <DeliveryDialog open={dialog?.type === 'delivery'} job={job} client={client} start={dialog?.start} onClose={() => setDialog(null)} onChanged={loadUnread} />
      <AiDraftDialog open={dialog?.type === 'ai'} job={job} client={client} onClose={() => setDialog(null)} onProvidersChanged={setAiCatalog}
        onOpenDraft={(d) => setDialog({type: 'display', display: d, draft: true})} />
      <PublicationDialog open={dialog?.type === 'publications'} job={job} client={client} onClose={() => setDialog(null)} />
      <EmbedDialog open={dialog?.type === 'embeds'} job={job} client={client} onClose={() => setDialog(null)} />
      <NotificationsDialog open={dialog?.type === 'notifications'} client={client} onClose={() => setDialog(null)} onChanged={loadUnread} />

      <TypedConfirmDialog open={dialog?.type === 'delete_permanently'} title={gettext('Delete permanently')} word={job?.name || ''}
        message={gettext('This deletes the job, its private caches and its sharing for good. It cannot be undone.')} actionLabel={gettext('Delete permanently')}
        busy={busy} error={dialog?.type === 'delete_permanently' ? dialogError : ''} onClose={() => setDialog(null)}
        onConfirm={(typed) => run(async () => { await client.deletePermanently(job.job_id, typed); setSelectedId(''); await loadJobs(); })} />

      <MonitorDialog open={dialog?.type === 'monitor'} start={dialog?.start || 'refresh'} client={client} onClose={() => { setDialog(null); loadJobs(); }} />
      <SettingsDialog open={dialog?.type === 'settings'} client={client} onClose={() => setDialog(null)} />

      <TrashLimitDialog open={dialog?.type === 'trash_limits'} used={library.trash?.used || 0} limit={library.trash?.limit ?? 0}
        busy={busy} error={dialog?.type === 'trash_limits' ? dialogError : ''} onClose={() => setDialog(null)}
        onSave={(bytes) => run(async () => { await client.setTrashLimit(bytes); await loadJobs(); })} />

      <TypedConfirmDialog open={dialog?.type === 'empty_trash'} title={gettext('Empty trash')} word="EMPTY"
        message={`${library.trash?.count || 0} ${gettext('job(s) in the trash are deleted for good. This cannot be undone.')}`} actionLabel={gettext('Empty trash')}
        busy={busy} error={dialog?.type === 'empty_trash' ? dialogError : ''} onClose={() => setDialog(null)}
        onConfirm={(typed) => run(async () => { await client.emptyTrash(typed); setSelectedId(''); await loadJobs(); })} />

      <Dialog open={dialog?.type === 'rename'} title={gettext('Rename job')} size="small" busy={busy} validationError={dialog?.type === 'rename' ? dialogError : ''}
        onClose={() => setDialog(null)}
        actions={(<><Button disabled={busy} onClick={() => setDialog(null)}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!dialog?.name?.trim()}
            onClick={() => run(async () => { await client.renameJob(job.job_id, dialog.name.trim()); await loadJob(job.job_id); await loadJobs(); })}>{gettext('Rename')}</Button></>)}>
        {dialog?.type === 'rename' && (
          <Stack gap="standard">
            <TextField autoFocus required label={gettext('Name')} value={dialog.name} onChange={(e) => setDialog({...dialog, name: e.target.value})} />
            <Box sx={{fontSize: '0.75rem', color: 'var(--sr-text-muted)'}}>{gettext('The job keeps its identity and its place in Git. An approved job is renamed by a new revision.')}</Box>
          </Stack>
        )}
      </Dialog>

      <Dialog open={dialog?.type === 'new_job'} title={gettext('New job')} size="small" busy={busy} validationError={dialogError}
        onClose={() => setDialog(null)} defaultAction={submitNewJob}
        actions={(<><Button disabled={busy} onClick={() => setDialog(null)}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!dialog?.name?.trim()} onClick={submitNewJob}>{gettext('Create')}</Button></>)}>
        {dialog?.type === 'new_job' && (
          <Stack gap="standard">
            <TextField autoFocus required label={gettext('Name')} value={dialog.name} onChange={(e) => setDialog({...dialog, name: e.target.value})} />
            <TextField label={gettext('Description')} value={dialog.description} onChange={(e) => setDialog({...dialog, description: e.target.value})} />
            <Box sx={{fontSize: '0.75rem', color: 'var(--sr-text-muted)'}}>{gettext('A new job is private and local, and starts as WIP.')}</Box>
          </Stack>
        )}
      </Dialog>

      <Dialog open={dialog?.type === 'delete_job' || dialog?.type === 'remove_datasource' || dialog?.type === 'remove_display' || dialog?.type === 'remove_dashboard'} size="small" busy={busy} validationError={dialogError}
        title={dialog?.type === 'delete_job' ? gettext('Move to trash') : (dialog?.type === 'remove_display' ? gettext('Remove display') : (dialog?.type === 'remove_dashboard' ? gettext('Remove dashboard') : gettext('Remove datasource')))} onClose={() => setDialog(null)}
        actions={(<><Button disabled={busy} onClick={() => setDialog(null)}>{gettext('Cancel')}</Button>
          <Button intent="danger" loading={busy} onClick={() => run(async () => {
            if (dialog.type === 'delete_job') { await client.trashJob(job.job_id); setSelectedId(''); await loadJobs(); } else if (dialog.type === 'remove_dashboard') {
              updated(await client.removeDashboard(job.job_id, dashboard.name, job.version)); setSelectedDashboard('');
            } else if (dialog.type === 'remove_display') {
              updated(await client.removeDisplay(job.job_id, display.name, job.version)); setSelectedDisplay('');
            } else {
              updated(await client.removeDatasource(job.job_id, datasource.name, job.version)); setSelectedDs(''); setData(null);
            }
          })}>{dialog?.type === 'delete_job' ? gettext('Move to trash') : gettext('Delete')}</Button></>)}>
        <Box>{dialog?.type === 'delete_job'
          ? `${gettext('Move')} “${job?.name}” ${gettext('to the trash? You can restore it until you delete it permanently or empty the trash. An approved job is archived through its deprecation instead.')}`
          : (dialog?.type === 'remove_display' ? `${gettext('Remove')} “${display?.name}”?` : dialog?.type === 'remove_dashboard' ? `${gettext('Remove')} “${dashboard?.name}”?` : `${gettext('Remove')} “${datasource?.name}”? ${gettext('Its local cache is removed.')}`)}</Box>
      </Dialog>
    </Box>
  );
}

BIJobsSurface.propTypes = {client: PropTypes.object};
