/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Descriptor-driven extras of the SQL Editor surface (data_navigator_surfaces.rst,
// SRF rules). The profile's `surface` declaration (language_profiles.json) names the
// commands, capabilities and plan format; this module turns them into menu items,
// dialogs and the plan view. The surface itself holds no engine tests.
import React, {useCallback, useMemo, useState} from 'react';
import gettext from 'sources/gettext';
import {Button} from '../primitives/Button';
import {sqlSurfaceDeclaration} from '../editors/sqlLanguageProfiles';
import SqlPlanGraph from './SqlPlanGraph';
import {
  SqlFirebirdSessionToolsDialog,
  SqlProfilerConsentDialog,
} from './SqlFirebirdDiagnostics';
import {
  SqlMySQLAnalyzeConsentDialog,
  SqlMySQLPlanGraphView,
  SqlMySQLQueryAttributesDialog,
} from './SqlMySQLDiagnostics';
import {
  SqlMariaDBAnalyzeConsentDialog,
  SqlMariaDBSessionDialog,
} from './SqlMariaDBDiagnostics';
import {
  SqlPostgresAnalyzeConsentDialog,
  SqlPostgresSessionDialog,
} from './SqlPostgresDiagnostics';
import {
  SqlSqliteExplainDialog,
  SqlSqliteSessionDialog,
} from './SqlSqliteDiagnostics';
import {
  SqlDuckdbExplainDialog,
  SqlDuckdbSessionDialog,
} from './SqlDuckdbDiagnostics';

// Commands that execute the statement and so wait for a running one.
const BUSY_BLOCKED = new Set(['analyze_plan', 'profile_statement']);

const NO_SURFACE = Object.freeze({commands: [], capabilities: []});

export function useSqlSurfaceExtension(languageProfile, engineId, initialSessionToolsTab) {
  const surface = useMemo(
    () => sqlSurfaceDeclaration(languageProfile, engineId) || NO_SURFACE,
    [languageProfile, engineId]
  );
  const [open, setOpen] = useState(initialSessionToolsTab ? {session_tools: true} : {});
  const [collectStatistics, setCollectStatistics] = useState(false);
  const [queryAttributes, setQueryAttributes] = useState({});
  const [sessionToolsTab, setSessionToolsTab] = useState(initialSessionToolsTab || 'eds_pool');
  React.useEffect(() => {
    if (initialSessionToolsTab) {
      setSessionToolsTab(initialSessionToolsTab);
      setOpen((current) => ({...current, session_tools: true}));
    }
  }, [initialSessionToolsTab]);

  const has = useCallback(
    (capability) => (surface.capabilities || []).includes(capability),
    [surface]
  );
  const hasCommand = useCallback(
    (id) => surface.commands.some((command) => command.id === id),
    [surface]
  );
  const setCommandOpen = useCallback(
    (id, value = true) => setOpen((current) => ({...current, [id]: value})),
    []
  );
  const openSessionTools = useCallback((tab) => {
    setSessionToolsTab(tab);
    setCommandOpen('session_tools');
  }, [setCommandOpen]);

  // Query-menu entries declared by the profile; the labels name the action only.
  const menuItems = useCallback((pfx, executing) => surface.commands.map((command) => ({
    id: `${pfx}.m.ext_${command.id}`,
    label: gettext(command.label),
    index: command.index,
    ...(command.toggle ? {checked: collectStatistics} : {}),
    ...(BUSY_BLOCKED.has(command.id) ? {disabled: executing} : {}),
    callback: command.toggle
      ? () => setCollectStatistics((value) => !value)
      : () => (command.id === 'session_tools' ? openSessionTools('eds_pool') : setCommandOpen(command.id)),
  })), [surface, collectStatistics, openSessionTools, setCommandOpen]);

  return {
    surface, has, hasCommand, open, setCommandOpen, menuItems,
    planFormat: surface.plan_format || null,
    saveTag: surface.save_tag || '',
    collectStatistics, setCollectStatistics,
    queryAttributes, setQueryAttributes,
    sessionToolsTab, openSessionTools,
  };
}

// Plan view for the declared plan format (PLN-01): one shared graph for every engine.
export function SqlSurfacePlanView({format, graph, planText, diagnostics}) {
  if (format === 'json-graph') return <SqlPlanGraph graph={graph} />;
  if (format === 'text-tree') {
    return <SqlMySQLPlanGraphView planText={planText} mysqlDiagnostics={diagnostics} />;
  }
  return null;
}

// Extra controls of the fetch-limits dialog for profiles that declare them.
export function SqlSurfaceLimitsExtras({
  ext, surfaceId, clientSqlDialect, setClientSqlDialect, closeLimits,
}) {
  if (!ext.has('client_sql_dialect')) return null;
  return (
    <>
      <div className="sr-field">
        <label className="sr-field-label" htmlFor={`${surfaceId}-sql-dialect`}>
          {gettext('Client SQL Dialect')}
        </label>
        <select
          id={`${surfaceId}-sql-dialect`}
          className="sr-input"
          value={clientSqlDialect}
          onChange={(e) => setClientSqlDialect(Number(e.target.value) || 3)}
        >
          <option value={3}>{gettext('Dialect 3 — Modern SQL')}</option>
          <option value={1}>{gettext('Dialect 1 — Legacy')}</option>
        </select>
      </div>
      <label style={{display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.82rem'}}>
        <input
          type="checkbox"
          checked={ext.collectStatistics}
          onChange={(e) => ext.setCollectStatistics(e.target.checked)}
        />
        {gettext('Capture attachment query statistics on single-statement runs')}
      </label>
      <div style={{display: 'flex', gap: 8, flexWrap: 'wrap'}}>
        {ext.hasCommand('profile_statement') && (
          <Button
            size="small"
            onClick={() => {
              closeLimits();
              ext.setCommandOpen('profile_statement');
            }}
          >
            {gettext('Run Profiled Statement…')}
          </Button>
        )}
        {ext.hasCommand('session_tools') && (
          <Button
            size="small"
            onClick={() => {
              closeLimits();
              ext.openSessionTools('eds_pool');
            }}
          >
            {gettext('EDS Pool / Traps / Stream Reader…')}
          </Button>
        )}
      </div>
    </>
  );
}

// PLN-04: the Explain dialog opens with the person's remembered settings and saves them on run.
function RememberedPostgresAnalyze({c}) {
  const [settings, setSettings] = useState(null);
  const open = Boolean(c.ext.open.analyze_plan);
  const {callHost} = c;
  React.useEffect(() => {
    if (!open) return undefined;
    let live = true;
    Promise.resolve(callHost('explain_settings_read', {explain_surface: c.ext.surface.id}))
      .then((response) => { if (live && response?.explain_settings) setSettings({...response.explain_settings}); })
      .catch(() => {});                                   // unreadable settings leave the defaults
    return () => { live = false; };
  }, [open, callHost, c.ext.surface.id]);
  return (
    <SqlPostgresAnalyzeConsentDialog
      open={open}
      initialSettings={settings}
      onRemember={(remembered) => {
        Promise.resolve(callHost('explain_settings_save', {explain_surface: c.ext.surface.id, settings: remembered}))
          .catch(() => {});
      }}
      onClose={() => c.ext.setCommandOpen('analyze_plan', false)}
      onConfirmAnalyze={(pgExplainOptions) => {
        c.ext.setCommandOpen('analyze_plan', false);
        c.runSql('statement', false, {analyzeMode: true, pgExplainOptions});
      }}
    />
  );
}

// Dialogs of the declared commands. Keys are the `surfaces` entries of the descriptor.
const DIALOGS = {
  firebird: (c) => (
    <>
      <SqlProfilerConsentDialog
        open={Boolean(c.ext.open.profile_statement)}
        busy={c.executing}
        onClose={() => c.ext.setCommandOpen('profile_statement', false)}
        onConfirm={() => {
          c.ext.setCommandOpen('profile_statement', false);
          c.runSql('statement', false, {profileMode: true});
        }}
      />
      <SqlFirebirdSessionToolsDialog
        open={Boolean(c.ext.open.session_tools)}
        onClose={() => c.ext.setCommandOpen('session_tools', false)}
        post={c.post}
        databaseTargetId={c.databaseTargetId}
        sessionId={c.hostData?.session_id || null}
        ensureSession={c.ensureSurfaceSession}
        sqlSource={c.sqlText}
        clientSqlDialect={c.clientSqlDialect}
        initialTab={c.ext.sessionToolsTab}
        onExecuteTrapSql={(trapSql) => {
          c.setSqlText(trapSql);
          c.editorRef.current?.setValue?.(trapSql);
          c.dispatchExecution({
            mode: 'statement',
            sqlSource: trapSql,
            selectionText: trapSql,
            cursorOffset: 0,
          });
        }}
      />
    </>
  ),
  mysql: (c) => (
    <>
      <SqlMySQLQueryAttributesDialog
        open={Boolean(c.ext.open.query_attributes)}
        attributesObject={c.ext.queryAttributes}
        transaction={c.hostData?.transaction || null}
        onSaveAttributes={c.ext.setQueryAttributes}
        onClose={() => c.ext.setCommandOpen('query_attributes', false)}
      />
      <SqlMySQLAnalyzeConsentDialog
        open={Boolean(c.ext.open.analyze_plan)}
        busy={c.executing}
        onClose={() => c.ext.setCommandOpen('analyze_plan', false)}
        onConfirm={() => {
          c.ext.setCommandOpen('analyze_plan', false);
          c.runSql('statement', false, {analyzeMode: true});
        }}
      />
    </>
  ),
  mariadb: (c) => (
    <>
      <SqlMariaDBSessionDialog
        open={Boolean(c.ext.open.session_diagnostics)}
        transaction={c.hostData?.transaction || null}
        callHost={c.callHost}
        onClose={() => c.ext.setCommandOpen('session_diagnostics', false)}
      />
      <SqlMariaDBAnalyzeConsentDialog
        open={Boolean(c.ext.open.analyze_plan)}
        busy={c.executing}
        onClose={() => c.ext.setCommandOpen('analyze_plan', false)}
        onConfirm={() => {
          c.ext.setCommandOpen('analyze_plan', false);
          c.runSql('statement', false, {analyzeMode: true});
        }}
      />
    </>
  ),
  postgresql: (c) => (
    <>
      <SqlPostgresSessionDialog
        open={Boolean(c.ext.open.session_diagnostics)}
        transaction={c.hostData?.transaction || null}
        editorSource={c.sqlText}
        callHost={c.callHost}
        onClose={() => c.ext.setCommandOpen('session_diagnostics', false)}
      />
      <RememberedPostgresAnalyze c={c} />
    </>
  ),
  sqlite: (c) => embeddedDialogs(c, SqlSqliteSessionDialog, SqlSqliteExplainDialog),
  duckdb: (c) => embeddedDialogs(c, SqlDuckdbSessionDialog, SqlDuckdbExplainDialog),
};

function embeddedDialogs(c, SessionDialog, ExplainDialog) {
  return (
    <>
      <SessionDialog
        open={Boolean(c.ext.open.session_diagnostics)}
        transaction={c.hostData?.transaction || null}
        editorSource={c.sqlText}
        sessionId={c.hostData?.session_id || null}
        databaseTargetId={c.databaseTargetId}
        ensureSession={c.ensureSurfaceSession}
        callHost={c.callHost}
        post={c.post}
        onInsertSql={(snippet) => {
          c.setSqlText((prev) => (prev ? `${prev}\n${snippet}` : snippet));
          c.ext.setCommandOpen('session_diagnostics', false);
        }}
        onClose={() => c.ext.setCommandOpen('session_diagnostics', false)}
      />
      <ExplainDialog
        open={Boolean(c.ext.open.analyze_plan)}
        editorSource={c.sqlText}
        onClose={() => c.ext.setCommandOpen('analyze_plan', false)}
        onRunExplain={(explainSql) => {
          c.ext.setCommandOpen('analyze_plan', false);
          c.setSqlText(explainSql);
          c.runSql('statement', false);
        }}
      />
    </>
  );
}

export function SqlSurfaceExtensionDialogs(context) {
  const render = DIALOGS[context.ext.surface.id];
  return render ? render(context) : null;
}
