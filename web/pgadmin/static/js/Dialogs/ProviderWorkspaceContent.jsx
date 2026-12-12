import {requestedAdministrationResource} from '../cdeadmin_ui/navigation/postgresqlAdministration';
import {lazySurface} from '../cdeadmin_ui/foundations/lazySurface';
import {QueryToolFrame, QueryToolToolbar, QueryToolAction} from '../cdeadmin_ui/editors/QueryToolControls';
import {SQLConnectionSlot, takeSQLSourceRequest, useSQLSourceRequest} from '../cdeadmin_ui/editors/SQLConnections';
import {Dialog as InfoDialog} from '../cdeadmin_ui/overlays/Dialog';
import useNativeRowPages from '../cdeadmin_ui/data/useNativeRowPages';
/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import GridNavigation, {GridAction} from '../cdeadmin_ui/data/GridNavigation';
import SaveIcon from '@mui/icons-material/Save';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import UndoIcon from '@mui/icons-material/Undo';
import CheckIcon from '@mui/icons-material/Check';
import FirebirdFormLayout from './FirebirdFormLayout';
import MissingForm from '../cdeadmin_ui/navigation/MissingForm';
import LanguageSourceEditor from '../cdeadmin_ui/editors/LanguageSourceEditor';
import {labelSQLConnection} from '../cdeadmin_ui/editors/SQLConnections';
import FormReference from '../cdeadmin_ui/navigation/FormReference';
import {resolveSectionIconKey} from '../cdeadmin_ui/icons/registry';
import {useProjectInstanceScope, useProjectShell} from '../cdeadmin_ui/shell/ProjectShell';
import {T_ACTION_STATUS, T_ACTION_TARGET_KIND} from '../cdeadmin_ui/actions/t_actions';
import {administrationResourceLabel} from '../cdeadmin_ui/navigation/resourceLabels';
import {PostgresqlBinaryField} from './PostgresqlBinaryChunk';
import NativeNavigation from '../cdeadmin_ui/navigation/NativeNavigation';
import {
  Fragment, createContext, useContext, useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState,
} from 'react';
import PropTypes from 'prop-types';
import {useTheme} from '@mui/material/styles';
import gettext from 'sources/gettext';
import {
  Alert, Box, Button, Checkbox, CircularProgress, FormControlLabel, FormHelperText,
  IconButton, InputAdornment, MenuItem, Tab, Tabs, TextField,
} from '@mui/material';
import VisibilityRoundedIcon from '@mui/icons-material/VisibilityRounded';
import VisibilityOffRoundedIcon from '@mui/icons-material/VisibilityOffRounded';
import getApiInstance from '../api_instance';
import { ModalContent, ModalFooter } from '../components/ModalContent';
import PagedDataGrid from 'sources/cdeadmin_ui/data/PagedDataGrid';
import AdaptiveFieldPlacementGrid from '../cdeadmin_ui/objects/AdaptiveFieldPlacementGrid';
import ProviderTransactionObservation from './ProviderTransactionObservation';
import {FIREBIRD_ADMIN_TABS, renderFirebirdAdminWorkspace} from '../cdeadmin_ui/modules/firebird_admin';
import {MYSQL_ADMIN_TABS, renderMySQLAdminWorkspace} from '../cdeadmin_ui/modules/mysql_admin';
import {MARIADB_ADMIN_TABS, renderMariaDBAdminWorkspace} from '../cdeadmin_ui/modules/mariadb_admin';
import {POSTGRESQL_ADMIN_TABS, renderPostgresqlAdminWorkspace} from '../cdeadmin_ui/modules/postgresql_admin';
import {SQLITE_ADMIN_REQUEST_ACTIONS, SQLITE_ADMIN_TABS, renderSqliteAdminWorkspace} from '../cdeadmin_ui/modules/sqlite_admin';
import {
  DUCKDB_ADMIN_REQUEST_ACTIONS,
  DUCKDB_ADMIN_TABS,
  DUCKDB_ADMIN_TOP_LEVEL_ACTIONS,
  renderDuckdbAdminWorkspace,
} from '../cdeadmin_ui/modules/duckdb_admin';
import {isProviderRegistrationWorkspace} from 'sources/cdeadmin_ui/navigation/providerDatabaseTree';
import ProviderRowInput, {rowInputDraft, rowInputValue} from './ProviderRowInput';
import ProviderAdministrationResult from './ProviderAdministrationResult';
import {mysqlQueryAttributes} from '../cdeadmin_ui/editors/mysqlQueryAttributes';
import {useModalCloseGuard} from '../helpers/ModalCloseGuard';
import {notebookEngine} from '../cdeadmin_ui/projects/SQLNotebookModel';
import {promptAbandonUncommittedWork} from '../cdeadmin_ui/overlays/UncommittedWorkDialog';
import {providerConnectionFieldGridSx} from
  'sources/cdeadmin_ui/foundations/providerConnectionLayout';

const PostgresqlTestData = lazySurface(() => import('./PostgresqlTestData'), 'PostgresqlTestData');
const MySQLQueryOptions = lazySurface(() => import('../cdeadmin_ui/editors/MySQLQueryOptions'), 'MySQLQueryOptions');
const SQLNotebook = lazySurface(() => import('../cdeadmin_ui/projects/SQLNotebook'), 'SQLNotebook');
const BIModelsTool = lazySurface(() => import('../cdeadmin_ui/modules/bi/models/BIModelsTool'), 'BIModelsTool');
const FirebirdTemplates = lazySurface(() => import('./FirebirdTemplates'), 'FirebirdTemplates');
const FirebirdPrivilegeQueue = lazySurface(() => import('./FirebirdPrivilegeQueue'), 'FirebirdPrivilegeQueue');
const FirebirdParameters = lazySurface(() => import('./FirebirdParameters'), 'FirebirdParameters');
const FirebirdIsql = lazySurface(() => import('./FirebirdIsql'), 'FirebirdIsql');
const FirebirdEvents = lazySurface(() => import('./FirebirdEvents'), 'FirebirdEvents');
const FirebirdRowSql = lazySurface(() => import('./FirebirdRowSql'), 'FirebirdRowSql');
const FirebirdTestData = lazySurface(() => import('./FirebirdTestData'), 'FirebirdTestData');
const MetadataSearch = lazySurface(() => import('./MetadataSearch'), 'MetadataSearch');
const FirebirdServerCatalog = lazySurface(() => import('./FirebirdServerCatalog'), 'FirebirdServerCatalog');
const FirebirdExport = lazySurface(() => import('./FirebirdExport'), 'FirebirdExport');
const PostgresqlCatalog = lazySurface(() => import('./PostgresqlCatalog'), 'PostgresqlCatalog');
const MySQLCatalog = lazySurface(() => import('./MySQLCatalog'), 'MySQLCatalog');
const MySQLQueryPlan = lazySurface(() => import('./MySQLQueryPlan'), 'MySQLQueryPlan');
const MariaDBCatalog = lazySurface(() => import('./MariaDBCatalog'), 'MariaDBCatalog');
const DuckDBCatalog = lazySurface(() => import('./DuckDBCatalog'), 'DuckDBCatalog');
const SQLiteCatalog = lazySurface(() => import('./SQLiteCatalog'), 'SQLiteCatalog');
const SQLiteExtensions = lazySurface(() => import('./SQLiteExtensions'), 'SQLiteExtensions');
const SQLiteNativeSessions = lazySurface(() => import('./SQLiteNativeSessions'), 'SQLiteNativeSessions');
const SQLiteNativeArrays = lazySurface(() => import('./SQLiteNativeArrays'), 'SQLiteNativeArrays');
const SQLitePreupdate = lazySurface(() => import('./SQLitePreupdate'), 'SQLitePreupdate');
const SQLiteSessionFTS = lazySurface(() => import('./SQLiteSessionFTS'), 'SQLiteSessionFTS');
const SQLiteRetainedSchema = lazySurface(() => import('./SQLiteRetainedSchema'), 'SQLiteRetainedSchema');
const DuckDBServerCatalog = lazySurface(() => import('./DuckDBServerCatalog'), 'DuckDBServerCatalog');
const DuckDBTestData = lazySurface(() => import('./DuckDBTestData'), 'DuckDBTestData');
const DuckDBCopy = lazySurface(() => import('./DuckDBCopy'), 'DuckDBCopy');
const DuckDBAttachment = lazySurface(() => import('./DuckDBAttachment'), 'DuckDBAttachment');
const DuckDBDatabaseCopy = lazySurface(() => import('./DuckDBDatabaseCopy'), 'DuckDBDatabaseCopy');
const DuckDBOperationReceipts = lazySurface(() => import('./DuckDBOperationReceipts'), 'DuckDBOperationReceipts');
const MariaDBBackupStages = lazySurface(() => import('./MariaDBBackupStages'), 'MariaDBBackupStages');
const FirebirdEDSPool = lazySurface(() => import('./FirebirdEDSPool'), 'FirebirdEDSPool');
const DuckDBExtensions = lazySurface(() => import('./DuckDBExtensions'), 'DuckDBExtensions');
const DuckDBSessionSecrets = lazySurface(() => import('./DuckDBSessionSecrets'), 'DuckDBSessionSecrets');
const MySQLServerCatalog = lazySurface(() => import('./MySQLServerCatalog'), 'MySQLServerCatalog');
const MySQLTestData = lazySurface(() => import('./MySQLTestData'), 'MySQLTestData');
const PostgresqlServerCatalog = lazySurface(() => import('./PostgresqlServerCatalog'), 'PostgresqlServerCatalog');
const PostgresqlContinuity = lazySurface(() => import('./PostgresqlContinuity'), 'PostgresqlContinuity');
const PostgresqlLargeObjectFiles = lazySurface(() => import('./PostgresqlLargeObjectFiles'), 'PostgresqlLargeObjectFiles');
const FirebirdQueryHistory = lazySurface(() => import('./FirebirdQueryHistory'), 'FirebirdQueryHistory');
const FirebirdProfiler = lazySurface(() => import('./FirebirdProfiler'), 'FirebirdProfiler');
const FirebirdSessionTraps = lazySurface(() => import('./FirebirdSessionTraps'), 'FirebirdSessionTraps');
const FirebirdScript = lazySurface(() => import('./FirebirdScript'), 'FirebirdScript');
const FirebirdQueryPlan = lazySurface(() => import('./FirebirdQueryPlan'), 'FirebirdQueryPlan');
const FirebirdResultStream = lazySurface(() => import('./FirebirdResultStream'), 'FirebirdResultStream');
const FirebirdRecoveryGroup = lazySurface(() => import('./FirebirdRecoveryGroup'), 'FirebirdRecoveryGroup');
import {serverIdFromEndpointUrl} from '../cdeadmin_ui/modules/bi_jobs/queryIntent';
import {StructuredField} from 'sources/cdeadmin_ui/primitives/StructuredField';
const SqlBuilderDialog = lazySurface(() => import('../cdeadmin_ui/editors/SqlBuilderDialog'), 'SqlBuilderDialog');
const DataEditSurface = lazySurface(() => import('../cdeadmin_ui/surfaces/DataEditSurface'), 'DataEditSurface');
const SqlEditorSurface = lazySurface(() => import('../cdeadmin_ui/surfaces/SqlEditorSurface'), 'SqlEditorSurface');

const DATABASE_SCOPED_TOP_LEVEL_ACTIONS = new Set([
  'mariadb_backup_stages',
  'mariadb_session_flagsets',
  'mariadb_session_variables',
  'mariadb_editor_context',
  'sqlite_connection_settings', 'sqlite_connection_limits', 'sqlite_connection_pragmas', 'sqlite_connection_config', 'sqlite_connection_maintenance', 'sqlite_editor_operation',
  ...DUCKDB_ADMIN_TOP_LEVEL_ACTIONS,
]);

const DATABASE_SCOPED_REQUEST_ACTIONS = new Set([
  'data_surface_action',
  'sql_surface_action',
  'postgresql_large_object_create','postgresql_large_object_upload','postgresql_large_object_seal','postgresql_large_object_start',
  'postgresql_large_object_status','postgresql_large_object_cancel','postgresql_large_object_list','postgresql_large_object_reconcile','postgresql_large_object_remove_artifact',
  'mariadb_catalog_export', 'mariadb_catalog_compare', 'mariadb_data_capture',
  'mariadb_native_metadata', 'mariadb_test_data', 'mariadb_recipe_read', 'mariadb_recipe_save',
  'mariadb_data_plan', 'mariadb_data_review', 'mariadb_data_apply', 'mariadb_data_receipt', 'mariadb_data_receipts',
  'mariadb_design_read', 'mariadb_design_save', 'mariadb_relational_review',
  'mariadb_schema_plan', 'mariadb_schema_validate', 'mariadb_schema_review', 'mariadb_schema_apply', 'mariadb_schema_receipt',
  'duckdb_catalog_compare', 'duckdb_data_capture', 'duckdb_data_plan', 'duckdb_data_review', 'duckdb_data_apply', 'duckdb_data_receipt', 'duckdb_data_receipts', 'duckdb_test_data', 'duckdb_recipe_read', 'duckdb_recipe_save', 'duckdb_copy_plan', 'duckdb_attachment_plan', 'duckdb_design_read', 'duckdb_design_save', 'duckdb_relational_review', 'duckdb_schema_plan', 'duckdb_schema_review', 'duckdb_schema_apply', 'duckdb_schema_receipt', ...DUCKDB_ADMIN_REQUEST_ACTIONS,
  'sqlite_catalog_export', 'sqlite_catalog_compare', 'sqlite_data_capture', 'sqlite_data_script', 'sqlite_data_plan', 'sqlite_data_review', 'sqlite_data_apply', 'sqlite_data_receipt', 'sqlite_data_receipts', 'sqlite_test_data', 'sqlite_recipe_read', 'sqlite_recipe_save', 'sqlite_fts_configuration_design', 'sqlite_schema_column_design', 'sqlite_schema_object_design', 'sqlite_schema_rename_design', 'sqlite_relational_review', 'sqlite_schema_plan', 'sqlite_schema_review', 'sqlite_schema_apply', 'sqlite_schema_receipt', 'sqlite_design_read', 'sqlite_design_save', ...SQLITE_ADMIN_REQUEST_ACTIONS,
  'mysql_catalog_export', 'mysql_catalog_compare', 'mysql_sql_export', 'mysql_design_read', 'mysql_design_save', 'mysql_data_capture',
  'mysql_test_data', 'mysql_recipe_read', 'mysql_recipe_save',
  'mysql_data_plan', 'mysql_data_review', 'mysql_data_apply', 'mysql_data_receipt', 'mysql_data_receipts',
  'mysql_schema_plan', 'mysql_schema_validate', 'mysql_schema_review', 'mysql_schema_apply', 'mysql_schema_receipt',
  'mysql_relational_review',
  'firebird_design_read', 'firebird_design_save',
  'firebird_relational_review',
  'firebird_recipe_read', 'firebird_recipe_save',
  'firebird_sql_export', 'firebird_data_export', 'firebird_data_import_plan',
  'firebird_schema_review', 'firebird_schema_apply', 'firebird_schema_receipt',
  'firebird_trace', 'firebird_lock_print', 'firebird_events',
  'firebird_object_templates', 'firebird_isql_context',
  'firebird_eds_pool', 'firebird_eds_pool_receipts',
  'resource_page', 'resource_refresh', 'postgresql_catalog_export', 'postgresql_catalog_compare', 'postgresql_schema_plan', 'postgresql_relational_review', 'postgresql_schema_review', 'postgresql_schema_apply', 'postgresql_schema_receipt', 'postgresql_test_data',
  'postgresql_data_capture', 'postgresql_data_plan', 'postgresql_data_review', 'postgresql_data_apply', 'postgresql_data_receipt', 'postgresql_data_receipts',
  'postgresql_recipe_read', 'postgresql_recipe_save',
  'postgresql_temporary_slots_databases', 'postgresql_temporary_slots_review', 'postgresql_temporary_slots_start', 'postgresql_temporary_slots_status', 'postgresql_temporary_slots_list', 'postgresql_temporary_slots_release', 'postgresql_temporary_slots_reconcile', 'postgresql_temporary_slots_inventory', 'postgresql_temporary_slots_command_review', 'postgresql_temporary_slots_command_start', 'postgresql_temporary_slots_command_status', 'postgresql_temporary_slots_command_list', 'postgresql_temporary_slots_change_preview', 'postgresql_temporary_slots_change_reconcile', 'postgresql_temporary_slots_change_remove', 'postgresql_temporary_slots_command_cancel',
  'postgresql_ops_activity_locks', 'postgresql_ops_session_signal_review', 'postgresql_ops_session_signal_start', 'postgresql_ops_stat_statements', 'postgresql_ops_stats_reset_review', 'postgresql_ops_stats_reset_start', 'postgresql_ops_pubsub_subscribe', 'postgresql_ops_pubsub_poll', 'postgresql_ops_pubsub_unsubscribe', 'postgresql_ops_pubsub_notify', 'postgresql_ops_catalog_search', 'postgresql_ops_copy_export', 'postgresql_ops_copy_import_review', 'postgresql_ops_copy_import_start', 'postgresql_ops_bulk_grant_review', 'postgresql_ops_bulk_grant_start', 'postgresql_ops_logical_backup_catalog', 'postgresql_ops_logical_backup_review', 'postgresql_ops_logical_backup_start',
  'firebird_catalog_export', 'firebird_catalog_compare', 'firebird_schema_plan', 'resource_inspect',
  'visual_admin_validate', 'visual_admin_plan', 'visual_admin_apply',
  'visual_admin_bulk_plan', 'visual_admin_bulk_apply',
  'visual_admin_operation_list', 'visual_admin_operation_get',
  'visual_admin_operation_refresh', 'visual_admin_operation_cancel',
  'visual_admin_operation_post_state',
  'sql_builder',
]);

function errorMessage(error) {
  return error?.response?.data?.errormsg || error?.message ||
    gettext('The provider workspace request failed.');
}

function GridActivationStatus({contract}) {
  if (!contract) return null;
  const blocked = (contract.activation_gates || []).filter(
    (gate) => gate.state !== 'passed'
  );
  const runtimeReady = contract.runtime_gate?.state === 'passed';
  if (!blocked.length && runtimeReady) return null;
  const detail = blocked.length ? blocked.map((gate) => gate.gate_id).join(', ') :
    gettext('live provider verification');
  return <Alert severity="warning" sx={{m: 1}}
    aria-label={gettext('Provider grid activation status')}>
    {gettext('Provider grid')}: {detail}
  </Alert>;
}

GridActivationStatus.propTypes = {contract: PropTypes.object, hidePassed: PropTypes.bool};

function EngineContractStatus({contract}) {
  if (!contract || contract.state === 'passed') return null;
  const blocked = ['dialect', 'metrics'].filter((name) =>
    contract[name]?.state !== 'passed');
  return <Alert severity="warning" sx={{m: 1}}
    aria-label={gettext('Exact engine contract status')}>
    {gettext('Exact engine activation is blocked: %s. ScratchRobin will not substitute another engine family or invent defaults.',
      blocked.join(', '))}
  </Alert>;
}

EngineContractStatus.propTypes = {contract: PropTypes.object};

function defaultSource(language) {
  // Query text is provider dialect, never a UI default. An engine that has
  // not supplied an evidence-bound starter opens an empty editor.
  return typeof language?.starter_source === 'string' ?
    language.starter_source : '';
}

function defaultParameterSource(language) {
  return language?.parameter_shape === 'array' ? '[]' : '{}';
}

function sourcePresets(language) {
  if (!Array.isArray(language?.source_presets)) return [];
  return language.source_presets.filter((item) =>
    item && typeof item.label === 'string' &&
    typeof item.source === 'string'
  ).map((item) => [item.label, item.source]);
}

function queryPlanTemplates(language) {
  if (!Array.isArray(language?.query_plan_templates)) return [];
  return language.query_plan_templates.filter((item) => item &&
    typeof item.label === 'string' &&
    typeof item.source_template === 'string' &&
    item.source_template.split('{source}').length === 2);
}

function downloadBase64(payload) {
  const bytes = Uint8Array.from(atob(payload.content_base64),
    (character) => character.charCodeAt(0));
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([bytes], {type: payload.media_type}));
  link.download = payload.filename;
  link.click();
  URL.revokeObjectURL(link.href);
}

function deliveryRequestId() {
  if (window.crypto?.randomUUID) return window.crypto.randomUUID();
  const values = new Uint8Array(16);
  window.crypto.getRandomValues(values);
  values[6] = (values[6] & 0x0f) | 0x40;
  values[8] = (values[8] & 0x3f) | 0x80;
  return [...values].map((value, index) =>
    `${index === 4 || index === 6 || index === 8 || index === 10 ? '-' : ''}${
      value.toString(16).padStart(2, '0')}`).join('');
}

/**
 * The Object Explorer tree is the navigator (unified design, phase 2): the
 * workspace no longer carries its own object list. This tab only points at the
 * tree and offers a catalog refresh.
 */
function TreeHandoff({page, onLoadMore, onRefresh, loadingMore}) {
  const count = page?.items?.length || 0;
  return (
    <Box sx={{p: 2}} role="region" aria-label={gettext('Object navigation')}
      data-cdeadmin-qa-key="workspace.resources.tree-handoff">
      <Alert severity="info">
        {gettext('Objects for this connection are listed in the Object Explorer tree. Expand the server node to browse them; edit, create and run operations from an object\'s context menu.')}
      </Alert>
      <Box sx={{display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap', mt: 1}}>
        <Box component="span" sx={{fontSize: '0.8125rem', color: 'text.secondary'}}>
          {count ? gettext('%s objects in the current catalog page.', count) : gettext('No catalog page loaded.')}
        </Box>
        {page?.next_cursor && <Button size="small" disabled={loadingMore}
          onClick={onLoadMore}>{gettext('Load more provider objects')}</Button>}
        <Button size="small" disabled={loadingMore || !page?.generation}
          onClick={onRefresh}>{gettext('Refresh provider objects')}</Button>
      </Box>
    </Box>
  );
}

TreeHandoff.propTypes = {
  page: PropTypes.object,
  onLoadMore: PropTypes.func.isRequired,
  onRefresh: PropTypes.func.isRequired,
  loadingMore: PropTypes.bool,
};

function initialFieldValue(field) {
  if (field.object_editor) return JSON.parse(JSON.stringify(field.default || {}));
  if (field.array_editor) return JSON.parse(JSON.stringify(field.default || []));
  if (field.default === undefined || field.default === null) {
    if (field.control === 'boolean') return false;
    if (field.control === 'multiselect') return [];
    return '';
  }
  if (field.control === 'json') return JSON.stringify(field.default, null, 2);
  return field.default;
}

export function submittedFieldValue(field, value) {
  const schema = field.object_editor || field.array_editor;
  if (!schema || schema.item_kind === 'string') return value;
  const fields = schema.fields || [];
  const record = (item) => {
    if (!item || typeof item !== 'object' || Array.isArray(item)) return item;
    return Object.fromEntries(Object.entries(item).flatMap(([key, entry]) => {
      const child = fields.find((candidate) => candidate.field_id === key);
      // Keep unknown data for provider validation rather than silently losing
      // it. Only known, presently hidden controls are omitted from a request;
      // the user's editable draft retains them when switching modes back.
      if (!child) return [[key, entry]];
      return fieldVisible(child, item) ? [[key, submittedFieldValue(child, entry)]] : [];
    }));
  };
  return field.object_editor ? record(value) :
    Array.isArray(value) ? value.map(record) : value;
}

function fieldVisible(field, draft) {
  const condition = field.visible_when;
  if (!condition) return true;
  if (Object.prototype.hasOwnProperty.call(condition, 'all')) {
    return Array.isArray(condition.all) && condition.all.length > 0 &&
      condition.all.every((child) => child &&
        fieldVisible({visible_when: child}, draft));
  }
  if (Object.prototype.hasOwnProperty.call(condition, 'equals')) {
    return draft[condition.field_id] === condition.equals;
  }
  if (Array.isArray(condition.in)) {
    return condition.in.includes(draft[condition.field_id]);
  }
  return false;
}

function nativeFieldValue(resource, path) {
  if (!Array.isArray(path) || !path.length) return undefined;
  return path.reduce((value, key) => value && typeof value === 'object' &&
    Object.hasOwn(value, key) ? value[key] : undefined, providerNative(resource));
}

export function visibleFieldOptions(field, draft, resource) {
  const values = nativeFieldValue(resource, field.option_values_path);
  return field.options ? {...field, options: field.options.filter(
    (option) => fieldVisible(option, draft) && (!field.option_values_path ||
      (Array.isArray(values) && values.includes(option.value))))} : field;
}

export function changedFieldDraft(fields, current, id, value, resource) {
  const next = {...current, [id]: value};
  for (const dependent of fields) {
    if (!fieldVisible(dependent, next) || !['select', 'multiselect'].includes(dependent.control) ||
        (!dependent.option_values_path &&
        !dependent.options?.some((option) => option.visible_when))) continue;
    const choices = visibleFieldOptions(dependent, next, resource).options || [];
    if (dependent.control === 'multiselect') {
      next[dependent.field_id] = (Array.isArray(next[dependent.field_id]) ?
        next[dependent.field_id] : []).filter((selected) =>
        choices.some((option) => option.value === selected));
      continue;
    }
    if (!choices.some((option) => option.value === next[dependent.field_id])) {
      next[dependent.field_id] = dependent.require_explicit_choice ? '' : choices.find((option) =>
        option.value === dependent.default)?.value ?? choices[0]?.value ?? '';
    }
  }
  return next;
}

function PasswordAdminField({field, value, onChange, disabled=false}) {
  const [visible, setVisible] = useState(false);
  return <TextField disabled={disabled} fullWidth label={field.label} value={value}
    required={field.required} type={visible ? 'text' : 'password'}
    helperText={field.help || ''} onChange={(event) =>
      onChange(event.target.value)}
    InputProps={{endAdornment: <InputAdornment position="end">
      <IconButton disabled={disabled} edge="end" onClick={() => setVisible(!visible)}
        aria-label={visible ? gettext('Hide password') :
          gettext('Show password')}>
        {visible ? <VisibilityOffRoundedIcon /> : <VisibilityRoundedIcon />}
      </IconButton>
    </InputAdornment>}} />;
}

PasswordAdminField.propTypes = {
  disabled: PropTypes.bool,
  field: PropTypes.object.isRequired,
  value: PropTypes.any,
  onChange: PropTypes.func.isRequired,
};

export function VisualAdminField({field, value, onChange, disabled=false}) {
  const helpId = useId();
  if (field.object_editor) {
    let record = value ?? initialFieldValue(field);
    if (typeof record === 'string') {
      try { record = JSON.parse(record); } catch { record = null; }
    }
    return <RecordListAdminField disabled={disabled} singleRecord field={{...field,
      array_editor: {item_kind: 'object', ...field.object_editor}}}
    value={[record]} onChange={(records) => onChange(records[0])} />;
  }
  const admittedValue = value ?? initialFieldValue(field);
  if (field.field_id === 'large_object_data_base64' && field.control === 'multiline') {
    return <PostgresqlBinaryField field={field} value={admittedValue}
      disabled={disabled} onChange={onChange} />;
  }
  if (field.array_editor) {
    return <RecordListAdminField disabled={disabled} field={field} value={admittedValue}
      onChange={onChange} />;
  }
  if (field.control === 'password') {
    return <PasswordAdminField disabled={disabled} field={field} value={admittedValue}
      onChange={onChange} />;
  }
  if (field.control === 'boolean') {
    const help = field.help || field.help_text;
    return <Box>
      <FormControlLabel disabled={disabled} control={<Checkbox checked={Boolean(admittedValue)}
        inputProps={{'aria-describedby': help ? helpId : undefined}}
        onChange={(event) => onChange(event.target.checked)} />}
      label={field.label} />
      {help && <FormHelperText id={helpId} disabled={disabled}>{help}</FormHelperText>}
    </Box>;
  }
  if (field.control === 'select') {
    const selectedValue = field.option_values_path && !field.options?.some(
      (option) => option.value === admittedValue) ? '' : admittedValue;
    return <TextField disabled={disabled || !field.options?.length} select fullWidth label={field.label} value={selectedValue}
      required={field.required} helperText={field.help || field.help_text || ''}
      onChange={(event) => onChange(event.target.value)}>
      {(field.options || []).map((option) => (
        <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>
      ))}
    </TextField>;
  }
  if (field.control === 'multiselect') {
    return <TextField disabled={disabled} select fullWidth label={field.label}
      helperText={field.help || field.help_text || ''}
      value={Array.isArray(admittedValue) ? admittedValue : []}
      required={field.required} SelectProps={{
        multiple: true,
        MenuProps: {
          PaperProps: {
            sx: {maxHeight: 'min(320px, calc(100vh - 96px))'},
          },
        },
      }}
      onChange={(event) => {
        const nextValue = event.target.value;
        onChange(typeof nextValue === 'string' ?
          nextValue.split(',').filter(Boolean) : nextValue);
      }}>
      {(field.options || []).map((option) => (
        <MenuItem key={option.value} value={option.value}>
          <Checkbox checked={Array.isArray(admittedValue) &&
            admittedValue.includes(option.value)} />
          {option.label}
        </MenuItem>
      ))}
    </TextField>;
  }
  const multiline = ['multiline', 'code', 'json'].includes(field.control);
  return <TextField disabled={disabled} fullWidth label={field.label} value={admittedValue}
    required={field.required} multiline={multiline}
    minRows={multiline ? 3 : undefined} maxRows={multiline ? 12 : undefined}
    type={field.control === 'number' ? 'number' : 'text'}
    inputProps={field.control === 'number' ? {
      min: field.minimum, max: field.maximum,
    } : undefined}
    helperText={field.help || ''}
    onChange={(event) => onChange(
      field.control === 'number' && event.target.value !== '' ?
        Number(event.target.value) : event.target.value
    )} />;
}

VisualAdminField.propTypes = {
  disabled: PropTypes.bool,
  field: PropTypes.object.isRequired,
  value: PropTypes.any,
  onChange: PropTypes.func.isRequired,
};

export function RecordListAdminField({field, value, onChange, singleRecord = false, disabled=false}) {
  const helpId = useId();
  let items = value;
  if (typeof items === 'string') {
    try { items = JSON.parse(items); } catch { items = null; }
  }
  if (!Array.isArray(items)) return <Alert severity="error">
    {gettext('This field cannot be loaded as a visual list. Its original value has not been changed.')}
  </Alert>;
  const schema = field.array_editor;
  const children = schema.fields || [];
  const known = new Set(children.map((child) => child.field_id));
  if (items.some((item) => schema.item_kind === 'string' ?
    typeof item !== 'string' : !item || typeof item !== 'object' ||
    Array.isArray(item) || Object.keys(item).some((key) => !known.has(key)))) {
    return <Alert severity="error">
      {gettext('This list contains unsupported values. Its original value has not been changed.')}
    </Alert>;
  }
  const setItem = (index, item) => onChange(items.map((existing, current) =>
    current === index ? item : existing));
  const move = (index, offset) => {
    const next = [...items];
    [next[index], next[index + offset]] = [next[index + offset], next[index]];
    onChange(next);
  };
  return <Box role="group" aria-label={field.label}
    aria-describedby={field.help ? helpId : undefined}
    sx={{border: 1, borderColor: 'divider', p: 1}}>
    <Box component="strong">{field.label}</Box>
    {field.help && <Box component="p" id={helpId} sx={{my: 1}}>{field.help}</Box>}
    {items.map((item, index) => <Box key={index} sx={{my: 1, p: 1,
      border: 1, borderColor: 'divider'}}>
      {!singleRecord && <Box sx={{display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1, mb: 1}}>
        <Box>{index + 1}</Box>
        <Button size="small" disabled={disabled || index === 0}
          aria-label={`${field.label} ${index + 1}: ${gettext('Move up')}`}
          onClick={() => move(index, -1)}>{gettext('Move up')}</Button>
        <Button size="small" disabled={disabled || index === items.length - 1}
          aria-label={`${field.label} ${index + 1}: ${gettext('Move down')}`}
          onClick={() => move(index, 1)}>{gettext('Move down')}</Button>
        {!schema.fixed_items && <Button size="small" color="warning" disabled={disabled}
          aria-label={`${field.label} ${index + 1}: ${gettext('Remove')}`}
          onClick={() => onChange(items.filter((_, current) => current !== index))}>
          {gettext('Remove')}</Button>}
      </Box>}
      {schema.item_kind === 'string' ? <TextField disabled={disabled || schema.fixed_items} fullWidth
        label={`${field.label} ${index + 1}`} value={item}
        onChange={(event) => setItem(index, event.target.value)} /> :
        <AdaptiveFieldPlacementGrid
          fields={children.filter((child) => fieldVisible(child, item))}
          draft={item || {}}
          qaKey={`record-list-admin.${field.field_id || 'list'}.${index}`}
          renderField={(child) => (
            <VisualAdminField disabled={disabled} key={child.field_id}
              field={visibleFieldOptions(child, item)}
              value={item?.[child.field_id] ?? initialFieldValue(child)}
              onChange={(next) => setItem(index,
                changedFieldDraft(children, item, child.field_id, next))} />
          )} />}
    </Box>)}
    {!singleRecord && !schema.fixed_items && <Button disabled={disabled} onClick={() => onChange([...items, schema.item_kind === 'string' ? '' :
      Object.fromEntries(children.map((child) =>
        [child.field_id, initialFieldValue(child)]))])}>
      {gettext('Add %s item', field.label)}</Button>}
  </Box>;
}

RecordListAdminField.propTypes = {
  disabled: PropTypes.bool,
  singleRecord: PropTypes.bool,
  field: PropTypes.object.isRequired,
  value: PropTypes.any,
  onChange: PropTypes.func.isRequired,
};

function providerNative(resource) {
  const extensions = resource?.extensions || {};
  return Object.values(extensions).find((item) =>
    item && typeof item === 'object' && item.native)?.native || {};
}

function sectionPayload(section, resource, descriptor) {
  const native = providerNative(resource);
  if (section === 'properties') {
    const {property_sections: _sections, ...providerProperties} = native;
    return {
      name: resource?.display_name, kind: resource?.resource_kind,
      display_path: resource?.display_path,
      authority_path: resource?.authority_path,
      generation: resource?.generation,
      provider_properties: providerProperties,
    };
  }
  if (section === 'definition') {
    return native.definition ?? native.metadata_source ?? native;
  }
  if (section === 'comments') return native.description ?? native.comments ?? null;
  if (section === 'calculations') return native.computed_source ?? native.computed_expression ?? null;
  if (section === 'grants') return native.privileges ?? native.grants ?? native.security ?? [];
  if (section === 'ddl') return native.ddl ?? null;
  if (section === 'dependencies') {
    return native.dependencies ?? [];
  }
  if (section === 'dependents') return native.dependents ?? [];
  if (section === 'privileges') return native.package_privileges ? {
    object_privileges: native.privileges ?? [],
    package_privileges: native.package_privileges,
  } : native.privileges ?? [];
  if (section === 'security') {
    return native.security ?? native.privileges ?? native.grants ?? [];
  }
  if (section === 'constraints') return native.constraints ?? [];
  if (section === 'indexes') return native.indexes ?? [];
  if (section === 'triggers') return native.triggers ?? [];
  if (section === 'columns') return native.columns ?? [];
  if (section === 'parameters') return native.parameters ?? [];
  if (section === 'files') return native.files ?? [];
  if (section === 'statistics') {
    return native.statistics ?? native.stats ?? native.metrics ?? {};
  }
  if (section === 'state') {
    return native.state ?? native.status ?? native.health ?? native;
  }
  if (section === 'data') {
    return {
      presentation: descriptor?.editor?.data_presentation || null,
      workspace: gettext('Use Open object data from the navigator.'),
    };
  }
  if (section === 'operations') {
    return (descriptor?.operations || []).map((item) => ({
      operation_id: item.operation_id, title: item.title,
      execution_available: item.execution_available,
      blockers: item.blockers || [],
    }));
  }
  return {};
}

const INSPECTOR_SECTION_MSGIDS = {
  comments: 'Comments',
  calculations: 'Calculations',
  grants: 'Grants',
  properties: 'Summary',
  definition: 'Native definition/source',
  ddl: 'Creation statement (DDL)',
  dependencies: 'Depends on',
  dependents: 'Depended on by',
  privileges: 'Privileges and grants',
  security: 'Security',
  constraints: 'Constraints',
  indexes: 'Indexes',
  triggers: 'Triggers',
  columns: 'Columns',
  parameters: 'Parameters',
  files: 'Storage files',
  statistics: 'Statistics',
  state: 'State',
  data: 'Data',
  operations: 'Operations',
};

function getInspectorSectionTitle(section) {
  const msgid = INSPECTOR_SECTION_MSGIDS[section];
  return msgid ? gettext(msgid) : gettext(String(section || '').replaceAll('-', ' '));
}

const INFERRED_PROPERTY_KEYS = {
  comments: ['description', 'comments'],
  calculations: ['computed_source', 'computed_expression'],
  grants: ['privileges', 'grants', 'security'],
  definition: ['definition', 'metadata_source'],
  ddl: ['ddl'],
  dependencies: ['dependencies'],
  dependents: ['dependents'],
  privileges: ['privileges'],
  security: ['security', 'grants', 'acls'],
  constraints: ['constraints'],
  indexes: ['indexes'],
  triggers: ['triggers'],
  columns: ['columns'],
  parameters: ['parameters'],
  files: ['files'],
  statistics: ['statistics', 'stats', 'metrics'],
  state: ['state'],
  data: ['data'],
};

export function inspectorSections(resource, descriptor) {
  const native = providerNative(resource);
  if (Array.isArray(native.property_sections)) {
    const aliases = Object.entries(INFERRED_PROPERTY_KEYS).filter(([section, keys]) =>
      ['comments', 'calculations', 'grants'].includes(section) && keys.some(key => Object.hasOwn(native, key))).map(([section]) => section);
    return [...native.property_sections, ...aliases].filter((section, index, values) =>
      Object.hasOwn(INSPECTOR_SECTION_MSGIDS, section) &&
      values.indexOf(section) === index
    );
  }
  const sections = ['properties'];
  Object.entries(INFERRED_PROPERTY_KEYS).forEach(([section, keys]) => {
    if (keys.some((key) => Object.hasOwn(native, key))) sections.push(section);
  });
  if (descriptor?.editor?.sections?.includes('data') &&
      descriptor?.editor?.data_presentation && !sections.includes('data')) {
    sections.push('data');
  }
  sections.push('operations');
  return sections;
}

function isScalarPropertyItem(val) {
  return val === null || val === undefined || typeof val !== 'object';
}

function isScalarArrayProperty(val) {
  return Array.isArray(val) && val.every(isScalarPropertyItem);
}

function NativePropertyValue({value, depth=0, compact=false}) {
  if (value === null || value === undefined) {
    return <Box component="span" sx={{color: 'text.secondary'}}>
      {gettext('Not set')}
    </Box>;
  }
  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <Box component="span" sx={{color: 'text.secondary'}}>
        {gettext('None')}
      </Box>;
    }
    if (isScalarArrayProperty(value)) {
      return <Box component="span" sx={{whiteSpace: 'pre-wrap', overflowWrap: 'anywhere'}}>
        {value.map((item) => (item === null || item === undefined ? gettext('Not set') :
          typeof item === 'boolean' ? (item ? gettext('Yes') : gettext('No')) : String(item))).join(' / ')}
      </Box>;
    }
    return <Box sx={{display: 'flex', flexDirection: 'column', gap: 1.5}}>
      {value.map((item, index) => <Box key={index} sx={
        item && typeof item === 'object' && !Array.isArray(item) && value.length > 1
          ? {p: 1.5, borderRadius: 1, border: '1px solid', borderColor: 'divider'}
          : undefined
      }>
        <NativePropertyValue value={item} depth={depth + 1} compact={compact} />
      </Box>)}
    </Box>;
  }
  if (typeof value === 'object') {
    const entries = Object.entries(value);
    if (entries.length === 0) {
      return <Box component="span" sx={{color: 'text.secondary'}}>
        {gettext('None')}
      </Box>;
    }
    const scalarEntries = entries.filter(([, item]) => isScalarPropertyItem(item) || isScalarArrayProperty(item));
    const nestedEntries = entries.filter(([, item]) => !(isScalarPropertyItem(item) || isScalarArrayProperty(item)));
    return <Box
      role="group"
      data-cdeadmin-qa-key="auto-placing-properties-grid"
      aria-label={gettext('Native provider properties')}
      sx={{display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0}}
    >
      {scalarEntries.length > 0 && <Box sx={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))',
        columnGap: 2,
        rowGap: 1.5,
        alignItems: 'start',
        minWidth: 0,
      }}>
        {scalarEntries.map(([name, item]) => {
          const rawLabel = name.replaceAll('_', ' ');
          const label = gettext(rawLabel);
          const isWideText = typeof item === 'string' && (item.length > 72 || item.includes('\n'));
          return <Box key={name} data-cdeadmin-qa-key={`property-field-${name}`}
            sx={{
              display: 'flex',
              flexDirection: 'column',
              gap: 0.4,
              minWidth: 0,
              gridColumn: isWideText ? '1 / -1' : undefined,
            }}>
            <Box sx={{
              fontSize: '0.75rem',
              fontWeight: 600,
              color: 'text.secondary',
              lineHeight: 1.25,
            }}>{label}</Box>
            <Box sx={{
              px: 1.25,
              py: 0.65,
              borderRadius: 1,
              border: '1px solid',
              borderColor: 'divider',
              bgcolor: 'background.paper',
              fontSize: '0.8125rem',
              minHeight: '2rem',
              display: 'flex',
              alignItems: 'center',
              overflowWrap: 'anywhere',
            }}>
              <NativePropertyValue value={item} depth={depth + 1} compact={compact} />
            </Box>
          </Box>;
        })}
      </Box>}
      {nestedEntries.map(([name, item]) => {
        const rawLabel = name.replaceAll('_', ' ');
        const label = gettext(rawLabel);
        return <Box key={name} component="section" aria-label={label} sx={{minWidth: 0}}>
          <Box component="h4" sx={{
            m: 0,
            mb: 1.25,
            pb: 0.5,
            fontSize: '0.73rem',
            fontWeight: 700,
            letterSpacing: '0.03em',
            textTransform: 'uppercase',
            color: 'text.secondary',
            borderBottom: '1px solid',
            borderColor: 'divider',
          }}>{label}</Box>
          <NativePropertyValue value={item} depth={depth + 1} compact={compact} />
        </Box>;
      })}
    </Box>;
  }
  return <Box component="span" sx={{whiteSpace: 'pre-wrap',
    overflowWrap: 'anywhere'}}>{typeof value === 'boolean' ?
      (value ? gettext('Yes') : gettext('No')) : String(value)}</Box>;
}

NativePropertyValue.propTypes = {
  value: PropTypes.any,
  depth: PropTypes.number,
  compact: PropTypes.bool,
};

function isRowList(value) {
  return Array.isArray(value) && value.length > 0 && value.every((row) =>
    row && typeof row === 'object' && !Array.isArray(row));
}

/* Several statistics rows (a pgAgent run log, per-index counters) read as
 * one table with the rows' keys as columns rather than as a numbered list
 * of property grids (M3 follow-up, 2026-11-11). Keys appear in the order
 * the provider sent them, union across rows. */
function RowsTable({rows, label}) {
  const columns = [];
  rows.forEach((row) => Object.keys(row).forEach((key) => {
    if (!columns.includes(key)) columns.push(key);
  }));
  const cell = {p: 0.75, overflowWrap: 'anywhere', borderRight: 1,
    borderBottom: 1, borderColor: 'divider', whiteSpace: 'nowrap'};
  return <Box sx={{overflowX: 'auto'}}>
    <Box role="table" aria-label={label}
      sx={{display: 'grid', minWidth: 'max-content',
        gridTemplateColumns: `repeat(${columns.length}, minmax(80px, auto))`,
        borderTop: 1, borderLeft: 1, borderColor: 'divider'}}>
      {columns.map((name) => <Box key={name} role="columnheader"
        sx={{...cell, fontWeight: 600}}>{name.replaceAll('_', ' ')}</Box>)}
      {rows.map((row, index) => columns.map((name) =>
        <Box key={`${index}:${name}`} role="cell" sx={cell}>
          <NativePropertyValue value={row[name]} depth={2} compact />
        </Box>))}
    </Box>
  </Box>;
}

RowsTable.propTypes = {
  rows: PropTypes.arrayOf(PropTypes.object).isRequired,
  label: PropTypes.string,
};

export function ObjectInspectorSection({resource, descriptor, loading,
  tabbed=false, containedScroll=true, onRefresh, onOperation, initialSection, selectedMember}) {
  const instanceScope = useProjectInstanceScope();
  const [localeRev, setLocaleRev] = useState(0);
  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const onLanguageChanged = () => setLocaleRev((n) => n + 1);
    window.addEventListener('scratchrobin:language-changed', onLanguageChanged);
    return () => window.removeEventListener('scratchrobin:language-changed', onLanguageChanged);
  }, []);

  const sections = inspectorSections(resource, descriptor);
  const coverage = providerNative(resource)?.catalog_coverage;
  const [section, setSection] = useState(initialSection || sections[0]);
  useEffect(() => {setSection(initialSection || sections[0]);}, [initialSection, resource?.resource_id]);
  useEffect(() => {
    if (!sections.includes(section)) setSection(sections[0]);
  }, [section, sections]);

  const hostedOnTabbedIconBar = Boolean(instanceScope && !containedScroll);
  const sectionsKey = sections.join('|');

  useEffect(() => {
    if (!hostedOnTabbedIconBar || !instanceScope || !resource) return undefined;
    const items = sections.map((sec) => {
      const label = getInspectorSectionTitle(sec);
      return {
        id: sec,
        label,
        hint: label,
        icon: resolveSectionIconKey(sec, label),
        checked: sec === section,
      };
    });
    instanceScope.setSubsections({
      items,
      onSelect: (nextSec) => {
        setSection(nextSec);
      },
    });
  }, [hostedOnTabbedIconBar, instanceScope, localeRev, resource, section, sections, sectionsKey]);

  useEffect(() => {
    if (!hostedOnTabbedIconBar || !instanceScope) return undefined;
    return () => {
      instanceScope.setSubsections(null);
    };
  }, [hostedOnTabbedIconBar, instanceScope]);

  if (!resource) return null;
  const kindTitle = descriptor?.title ? gettext(descriptor.title) : gettext(String(resource.resource_kind || ''));
  return <Box sx={hostedOnTabbedIconBar
    ? {height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column'}
    : {mb: 2, border: 1, borderColor: 'divider'}}>
    <Box sx={{
      px: hostedOnTabbedIconBar ? 3 : 1.5,
      py: 0.75,
      borderBottom: '1px solid',
      borderColor: 'divider',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      gap: 1.5,
      flexWrap: 'wrap',
    }}>
      <Box sx={{fontSize: '0.85rem', color: 'text.secondary', display: 'flex', alignItems: 'center', gap: 1}}>
        <Box component="strong" sx={{color: 'text.primary'}}>{resource.display_name}</Box>
        {kindTitle ? ` · ${kindTitle}` : ''}
        {loading && <CircularProgress size={16} sx={{ml: 0.5}} />}
        {onRefresh && <Button size="small" disabled={loading}
          onClick={onRefresh}>{gettext('Refresh object properties')}</Button>}
      </Box>
      <FormReference formKey="inspector" />
    </Box>
    {initialSection && !sections.includes(initialSection) && !loading && <MissingForm
      title={initialSection + ' section'} context={{resource_id: resource.resource_id, section: initialSection}} />}
    {selectedMember && <Alert severity="info">{selectedMember}</Alert>}
    {Array.isArray(providerNative(resource)?.catalog_warnings) &&
      providerNative(resource).catalog_warnings.filter((message) =>
        typeof message === 'string' && message.trim()).map((message, index) =>
        <Alert key={index} severity="warning">{message}</Alert>)}
    {coverage?.state === 'partial' && <Alert severity="warning">
      {gettext('Catalog visibility is incomplete. Missing objects may reflect denied access or failed catalog queries, not an empty database.')}
      <NativePropertyValue value={coverage} compact={!containedScroll} />
    </Alert>}
    {!hostedOnTabbedIconBar && (tabbed ? <Tabs value={section || false} variant="scrollable"
      scrollButtons="auto" aria-label={gettext('Object properties sections')}
      onChange={(_event, value) => setSection(value)}>
      {sections.map((item) => <Tab key={item} value={item}
        label={getInspectorSectionTitle(item)} />)}
    </Tabs> : <TextField select fullWidth size="small" value={section}
      label={gettext('Object properties task')}
      slotProps={{select: {SelectDisplayProps: {style: {
        whiteSpace: 'normal', overflowWrap: 'anywhere', textOverflow: 'clip',
      }}}}}
      onChange={(event) => setSection(event.target.value)}>
      {sections.map((item) => <MenuItem key={item} value={item}>
        {getInspectorSectionTitle(item)}
      </MenuItem>)}
    </TextField>)}
    <Box role="tabpanel" tabIndex={0}
      aria-label={`${section} ${gettext('object section')}`}
      sx={{m: 0, p: hostedOnTabbedIconBar ? 2.5 : 1,
        flex: hostedOnTabbedIconBar ? 1 : undefined,
        overflow: containedScroll ? 'auto' : (hostedOnTabbedIconBar ? 'auto' : 'visible'),
        maxHeight: containedScroll ? 320 : 'none',
        bgcolor: 'background.default'}}>
      {onOperation && ['privileges', 'security'].includes(section) &&
        <Box role="group" aria-label={gettext('Object permission tasks')}
          sx={{display: 'flex', flexWrap: 'wrap', gap: 1, mb: 1.5}}>
          {(descriptor?.operations || []).filter((item) =>
            ['grant', 'revoke'].includes(item.operation_id) &&
            item.native_supported !== false).map((item) =>
            <Button key={item.operation_id} disabled={loading ||
              item.execution_available !== true}
            title={(item.blockers || []).join(', ')}
            onClick={() => onOperation(item.operation_id)}>
              {gettext(item.title)}
            </Button>)}
        </Box>}
      {(() => {
        const payload = sectionPayload(section, resource, descriptor);
        return section === 'statistics' && isRowList(payload) ?
          <RowsTable rows={payload} label={gettext('Statistics rows')} /> :
          <NativePropertyValue compact={!containedScroll} value={payload} />;
      })()}
    </Box>
  </Box>;
}

ObjectInspectorSection.propTypes = {
  initialSection: PropTypes.string, selectedMember: PropTypes.string,
  resource: PropTypes.object,
  descriptor: PropTypes.object,
  loading: PropTypes.bool,
  tabbed: PropTypes.bool,
  containedScroll: PropTypes.bool,
  onRefresh: PropTypes.func,
  onOperation: PropTypes.func,
};

export function initialObjectDraft(fields, resource) {
  const native = providerNative(resource);
  return Object.fromEntries(fields.map((field) => {
    let value = initialFieldValue(field);
    if (Array.isArray(field.initial_value_path) &&
        field.initial_value_path.length > 0) {
      let source = native;
      for (const key of field.initial_value_path) {
        source = source && typeof source === 'object' &&
          Object.hasOwn(source, key) ? source[key] : undefined;
      }
      if (source !== undefined && source !== null) {
        value = source;
        if (field.control === 'json' && typeof source === 'object') {
          const serialized = JSON.stringify(source, null, 2);
          value = field.array_editor || field.object_editor ?
            JSON.parse(serialized) : serialized;
        }
      }
    }
    if (field.option_values_path) {
      const options = visibleFieldOptions(field, {}, resource).options || [];
      if (!options.some((option) => option.value === value)) {
        value = options[0]?.value ?? '';
      }
    }
    return [field.field_id, value];
  }));
}

export function administrationResourceId(targetResource, result) {
  const transition = result?.provider_result?.resource_identity_change;
  const resourceId = targetResource?.resource_id;
  if (!transition) return resourceId;
  if (transition.previous_resource_id !== resourceId ||
      transition.resource_kind !== targetResource?.resource_kind ||
      transition.native_identity_verified !== true ||
      transition.committed_by_provider !== true ||
      typeof transition.resource_id !== 'string' || !transition.resource_id) {
    throw new Error(gettext('The provider identity transition could not be verified.'));
  }
  return transition.resource_id;
}

export function administrationOutcomeValue(outcome, context) {
  if (!outcome || outcome.post !== context.post ||
      outcome.operationId !== context.operationId ||
      outcome.resourceKind !== context.resourceKind) return null;
  const original = outcome.targetResource;
  const current = context.targetResource;
  if (!original) return current ? null : outcome.value;
  if (!current || typeof original.resource_id !== 'string' || !original.resource_id ||
      typeof current.resource_id !== 'string' || !current.resource_id ||
      typeof original.resource_kind !== 'string' || !original.resource_kind ||
      original.resource_kind !== current.resource_kind) return null;
  // The original object may still show the raw provider response, even when
  // its identity claim is invalid. Only a verified transition follows a rename.
  if (original.resource_id === current.resource_id) return outcome.value;
  try {
    return administrationResourceId(original, outcome.value) ===
      current.resource_id ? outcome.value : null;
  } catch {
    return null;
  }
}

export function VisualAdministration({catalog, resources, selectedResource, post,
  setError, resourceGeneration, initialOperationId, initialResourceKind, initialSchema,
  onMutationApplied, onOpenDefinitionOwner, focused=false, objectEditor=false, initialSection, selectedMember}) {
  const objects = useMemo(() => (catalog?.objects || []).map((item) => ({
    ...item,
    operations: (item.operations || []).filter(
      (operation) => operation.native_supported !== false
    ),
  })).filter((item) => item.operations.length > 0 && (!objectEditor ||
    item.resource_kind === selectedResource?.resource_kind)),
  [catalog, objectEditor, selectedResource?.resource_kind]);
  const initializedKind = useRef();
  const initializedOperation = useRef();
  const initializedSelection = useRef();
  const [resourceKind, setResourceKind] = useState(
    initialResourceKind || objects[0]?.resource_kind || ''
  );
  const [operationId, setOperationId] = useState(objects[0]?.operations?.[0]?.operation_id || '');
  const [targetSelection, setTargetSelection] = useState(null);
  const [draft, setDraft] = useState({});
  const [baselineDraft, setBaselineDraft] = useState({});
  const [inspectionRevision, setInspectionRevision] = useState(0);
  const [planned, setPlanned] = useState(null);
  const [validated, setValidated] = useState(null);
  const [outcome, setOutcome] = useState(null);
  const [confirmedPlan, setConfirmedPlan] = useState(null);
  const [working, setWorking] = useState(false);
  const [nativeFormValid, setNativeFormValid] = useState(true);
  const [closeBlocked, setCloseBlocked] = useState(false);
  // Set synchronously at admission, before React renders disabled controls.
  // Closing a service task is not a native cancellation or rollback request.
  const operationInFlight = useRef(false);
  useModalCloseGuard(() => {
    if (!operationInFlight.current) return true;
    setCloseBlocked(true);
    return false;
  });
  const [refreshWarning, setRefreshWarning] = useState(null);
  const [inspectedResource, setInspectedResource] = useState(null);
  const [inspecting, setInspecting] = useState(false);
  const [openingOwner, setOpeningOwner] = useState(false);
  const nativeAdministration = providerNative(
    inspectedResource?.resource_id === selectedResource?.resource_id ?
      inspectedResource : selectedResource)?.administration;
  const definitionOwner = nativeAdministration?.definition_owner;
  const objectDescriptor = objects.find((item) => item.resource_kind === resourceKind);
  const operations = useMemo(() => (objectDescriptor?.operations || []).filter((item) =>
    (nativeAdministration?.allowed_operations === undefined ||
      Array.isArray(nativeAdministration.allowed_operations) &&
      nativeAdministration.allowed_operations.includes(item.operation_id)) &&
    (!item.target_resource_names || item.target_resource_names.includes(selectedResource?.display_name)) &&
    (!providerNative(selectedResource)?.system_object ||
      item.allow_system_target === true ||
      item.operation_id === 'inspect') &&
    (!objectEditor || (item.target_required !== false &&
      (!item.target_resource_kinds || item.target_resource_kinds.includes(
        selectedResource?.resource_kind))))),
  [objectDescriptor, objectEditor, selectedResource, nativeAdministration]);
  const operation = operations.find((item) => item.operation_id === operationId);
  const allFields = operation?.form?.fields || [];
  const compactFirebird = catalog?.engine_id === 'firebird' ||
    /^firebird[._]/.test(operation?.form_id || '');
  const compactNativeForms = compactFirebird || catalog?.engine_id === 'mariadb';
  const fields = allFields.filter((field) => fieldVisible(field, draft)).map(
    (field) => visibleFieldOptions(field, draft, inspectedResource));
  const targetKinds = operation?.target_resource_kinds || [resourceKind];
  const targetKindsIdentity = JSON.stringify(targetKinds);
  const targetScope = useMemo(() => ({post, resourceKind, targetKindsIdentity}),
    [post, resourceKind, targetKindsIdentity]);
  const scopedSelection = targetSelection?.scope === targetScope ? targetSelection : null;
  const targetId = scopedSelection?.id || '';
  const externalTargetId = selectedResource?.resource_id || null;
  const setTargetId = (id) => setTargetSelection({scope: targetScope, id,
    externalTargetId, initialized: true});
  const availableResources = [...(resources || [])];
  if (selectedResource && !availableResources.some((item) =>
    item.resource_id === selectedResource.resource_id)) {
    availableResources.push(selectedResource);
  }
  const matchingResources = availableResources.filter(
    (item) => targetKinds.includes(item.resource_kind) &&
    (!operation?.target_resource_names || operation.target_resource_names.includes(item.display_name)) && (!objectEditor ||
      item.resource_id === selectedResource?.resource_id)
  );
  // A refreshed page can remove a renamed target before the selection effect
  // reconciles its identity. Never display or submit that obsolete selection.
  const targetResource = matchingResources.find(
    (item) => item.resource_id === targetId);
  const targetUnavailable = Boolean(operation?.target_required && !targetResource);
  const outcomeContext = {post, operationId, resourceKind,
    targetResource: operation?.target_required === false ? null : targetResource};
  // A completed DROP can leave no current object, including an object editor
  // whose operation list disappears. Keep its explicitly labelled receipt,
  // never a stale editable target or a plan that could be applied again.
  const detachedDrop = outcome?.operationId === 'drop' &&
    outcome.post === post && outcome.resourceKind === resourceKind &&
    typeof outcome.targetResource?.resource_id === 'string' &&
    Boolean(outcome.targetResource.resource_id) &&
    !targetResource && !selectedResource &&
    (operationId === 'drop' || (objectEditor && !operationId));
  const result = administrationOutcomeValue(outcome, outcomeContext) ||
    (detachedDrop ? outcome.value : null);
  const setResult = (value) => setOutcome(value ? {...outcomeContext, value,
    operationTitle: operation?.title,
    targetResource: outcomeContext.targetResource ? {
      ...outcomeContext.targetResource,
    } : null} : null);
  // A response belongs to the exact editor context that requested it. Hide
  // obsolete previews during render, not only after a passive reset effect.
  // Prefill can replace a draft with an equivalent object. That is not an
  // edit and must not invalidate an otherwise current preview in flight.
  const draftIdentity = JSON.stringify(draft);
  const editorContext = useMemo(() => ({catalog, post,
    resourceGeneration, resourceKind, operationId, targetResource,
    selectedResource, inspectedResource, draftIdentity}), [catalog, post,
    resourceGeneration, resourceKind, operationId, targetResource,
    selectedResource, inspectedResource, draftIdentity]);
  const currentEditorContext = useRef(editorContext);
  useLayoutEffect(() => {
    currentEditorContext.current = editorContext;
    return () => { currentEditorContext.current = null; };
  }, [editorContext]);
  const plan = planned?.context === editorContext ? planned.value : null;
  const validation = validated?.context === editorContext ? validated.value : null;
  // Confirmation authorizes this preview instance only, even if a provider
  // reuses the same plan ID, digest or response object on the next preview.
  const confirmed = Boolean(plan && confirmedPlan === planned);
  const setConfirmed = (value) => setConfirmedPlan(value && plan ? planned : null);
  const setPlan = (value) => setPlanned(value ? {context: editorContext, value} : null);
  const setValidation = (value) => setValidated(value ? {context: editorContext, value} : null);
  const groupedObjects = useMemo(() => {
    const declaredGroups = catalog?.navigator?.groups || [];
    const groups = declaredGroups.map((group) => ({...group, objects: []}));
    const byId = Object.fromEntries(groups.map((group) =>
      [group.group_id, group]));
    objects.forEach((item) => {
      const groupId = item.navigator?.group_id || 'operations';
      if (!byId[groupId]) {
        byId[groupId] = {
          group_id: groupId,
          title: gettext('Other provider tasks'),
          order: groups.length,
          objects: [],
        };
        groups.push(byId[groupId]);
      }
      byId[groupId].objects.push(item);
    });
    return groups.filter((group) => group.objects.length > 0);
  }, [catalog, objects]);

  useEffect(() => {
    if (!initialResourceKind) initializedKind.current = undefined;
    if (initialResourceKind && initializedKind.current !== initialResourceKind && objects.some((item) =>
      item.resource_kind === initialResourceKind)) {
      initializedKind.current = initialResourceKind;
      setResourceKind(initialResourceKind);
    }
  }, [initialResourceKind, objects]);

  useEffect(() => {
    if (!objectDescriptor && objects.length) {
      setResourceKind(objects[0].resource_kind);
    }
  }, [objectDescriptor, objects]);

  useEffect(() => {
    if (!selectedResource) { initializedSelection.current = undefined; return; }
    const selection = JSON.stringify([selectedResource.resource_kind, selectedResource.resource_id]);
    if (!initialResourceKind && initializedSelection.current !== selection && objects.some((item) =>
      item.resource_kind === selectedResource.resource_kind)) {
      initializedSelection.current = selection;
      setResourceKind(selectedResource.resource_kind);
    }
  }, [objects, selectedResource, initialResourceKind]);

  useEffect(() => {
    let active = true;
    if (!selectedResource) {
      setInspectedResource(null);
      return () => { active = false; };
    }
    if (selectedResource.extensions?.cdeadmin?.service_scope_only) {
      // Firebird and other service-manager forms can remain executable while
      // their target database rejects ordinary attachments.  The synthetic
      // target is server-authoritative and must not be sent through the
      // provider resource inspector, which opens a database connection.
      setInspectedResource(selectedResource);
      setInspecting(false);
      return () => { active = false; };
    }
    setInspectedResource(null);
    setInspecting(true);
    post({
      action: 'resource_inspect', request: {
        resource_id: selectedResource.resource_id,
        generation: resourceGeneration,
      },
    }).then((resource) => {
      if (active) setInspectedResource(resource);
    }).catch((requestError) => {
      if (active) setError(errorMessage(requestError));
    }).finally(() => {
      if (active) setInspecting(false);
    });
    return () => { active = false; };
  }, [post, resourceGeneration, selectedResource, setError, inspectionRevision]);

  useEffect(() => {
    const nextOperation = operations.find((item) => item.operation_id === operationId) || operations[0];
    if (nextOperation?.operation_id !== operationId) {
      setOperationId(nextOperation?.operation_id || '');
    }
  }, [operationId, operations]);

  useEffect(() => {
    const initial = JSON.stringify([initialResourceKind, initialOperationId]);
    if (!initialOperationId) initializedOperation.current = undefined;
    if (initialOperationId && initializedOperation.current !== initial && operations.some((item) =>
      item.operation_id === initialOperationId)) {
      initializedOperation.current = initial;
      setOperationId(initialOperationId);
    }
  }, [initialOperationId, initialResourceKind, operations]);

  useEffect(() => {
    const values = initialObjectDraft(allFields, inspectedResource);
    if (operationId === 'create' && resourceKind === initialResourceKind &&
        typeof initialSchema === 'string' && Object.hasOwn(values, 'schema')) {
      values.schema = initialSchema;
    }
    setDraft(values);
    setBaselineDraft(values);
    setPlan(null);
    setValidation(null);
    setConfirmed(false);
  }, [operationId, resourceKind, inspectedResource, initialSchema, initialResourceKind]);

  useEffect(() => {
    setOutcome((current) => current?.operationId === 'drop' &&
      current.post === post && current.resourceKind === resourceKind &&
      objectEditor && !selectedResource && !operationId ? current : null);
  }, [operationId, resourceKind, post]);

  // A preview authorizes one exact draft and target, never later edits.
  useEffect(() => {
    setPlan(null);
    setValidation(null);
    setConfirmed(false);
  }, [draft, targetId]);

  useEffect(() => {
    const externalTarget = matchingResources.find((item) =>
      item.resource_id === externalTargetId);
    if (!scopedSelection?.initialized) {
      const first = externalTarget || matchingResources[0];
      if (first) setTargetId(first.resource_id);
      return;
    }
    if (externalTarget && targetId !== externalTarget.resource_id) {
      // Focused object tasks remain pinned to their caller's selected object;
      // its inspected defaults must not be applied to a different target.
      setTargetId(externalTarget.resource_id);
    } else if (scopedSelection.externalTargetId !== externalTargetId) {
      // An explicit navigator selection may choose another object. Clearing
      // selection after DROP is not permission to target its next neighbour.
      setTargetId(externalTarget?.resource_id ||
        (targetResource ? targetId : ''));
    } else if (targetId && !targetResource) {
      // Keep this scope initialized but unselected, even if a later page
      // contains another object (or reuses the removed object's identifier).
      setTargetId('');
    }
  }, [matchingResources, scopedSelection, externalTargetId, targetResource, targetId]);

  const request = () => ({
    resource_kind: resourceKind,
    operation_id: operationId,
    target_resource: operation?.target_required === false ? null :
      targetResource || null,
    draft: Object.fromEntries(fields.filter((field) => {
      const value = draft[field.field_id];
      if (!field.required && !field.submit_unchanged && field.initial_value_path &&
          JSON.stringify(value) === JSON.stringify(baselineDraft[field.field_id])) {
        return false;
      }
      return field.required || field.submit_unchanged || (value !== '' &&
        !(Array.isArray(value) && value.length === 0));
    }).map((field) => [field.field_id,
      submittedFieldValue(field, draft[field.field_id])])),
  });

  const preview = async () => {
    if (currentEditorContext.current !== editorContext ||
        operationInFlight.current || !operation || inspecting || targetUnavailable) return;
    operationInFlight.current = true;
    setCloseBlocked(false);
    setWorking(true);
    setError(null);
    setPlan(null);
    setResult(null);
    try {
      const checked = await post({
        action: 'visual_admin_validate', request: request(),
      });
      if (currentEditorContext.current !== editorContext) return;
      setValidation(checked);
      if (!checked.valid) return;
      const previewed = await post({
        action: 'visual_admin_plan', request: request(),
      });
      if (currentEditorContext.current !== editorContext) return;
      setPlan(previewed);
    } catch (requestError) {
      if (currentEditorContext.current === editorContext) {
        setError(errorMessage(requestError));
      }
    } finally {
      operationInFlight.current = false;
      setWorking(false);
    }
  };

  const apply = async () => {
    const submittedPlan = plan;
    if (currentEditorContext.current !== editorContext ||
        !submittedPlan || submittedPlan.state !== 'ready' ||
        !submittedPlan.execution_available ||
        (operation?.confirmation_required && !confirmed) ||
        operationInFlight.current || inspecting || targetUnavailable) return;
    operationInFlight.current = true;
    setCloseBlocked(false);
    setWorking(true);
    setError(null);
    setRefreshWarning(null);
    // A lost response is not evidence of rollback. Retire the submitted plan
    // before dispatch so neither a refresh failure nor a timeout invites replay.
    setPlan(null);
    try {
      const selectedTarget = operation?.target_required === false ? null :
        targetResource;
      const databaseTargetId = resourceDatabaseTargetId(selectedTarget);
      const applied = await post({
        action: 'visual_admin_apply',
        request: {
          plan_id: submittedPlan.plan_id,
          plan_digest: submittedPlan.plan_digest,
          confirmed,
          ...(databaseTargetId ? {
            database_target_id: databaseTargetId,
          } : {}),
        },
      });
      setResult(applied);
      setPlan(null);
      if (applied?.provider_result?.catalog_refresh_deferred === true) {
        setRefreshWarning(gettext('Automatic metadata refresh is deferred for this server control request. Reconnect and refresh after the server is available. Do not repeat the request.'));
      } else if (onMutationApplied) {
        try {
          await onMutationApplied({targetResource: selectedTarget,
            operationId, result: applied});
        } catch (refreshError) {
          setRefreshWarning(gettext('The operation returned successfully, but object metadata could not be reloaded. Do not repeat the operation. ') + errorMessage(refreshError));
        }
      } else {
        setInspectionRevision((revision) => revision + 1);
      }
    } catch (requestError) {
      if (currentEditorContext.current === editorContext) {
        setError(errorMessage(requestError));
      }
    } finally {
      operationInFlight.current = false;
      setWorking(false);
    }
  };

  if (!catalog) return <Alert severity="info">{gettext('This provider does not publish a visual administration catalog.')}</Alert>;
  return <Box sx={{p: 2, overflow: 'auto', flex: 1, minWidth: 0}}>
    {working && closeBlocked && <Alert severity="warning" sx={{mb: 2}}
      aria-label={gettext('Provider task close deferred')}>
      {gettext('Wait for the provider operation and its follow-up checks to finish before closing this task. Closing a task does not cancel or roll back a native operation.')}
    </Alert>}
    {refreshWarning && <Alert severity="warning" sx={{mb: 2}}>
      {refreshWarning}</Alert>}
    <Box sx={{display: 'grid', gridTemplateColumns: focused || objectEditor ? 'minmax(0, 1fr)' :
      {xs: 'minmax(0, 1fr)', md: 'minmax(180px, 240px) minmax(0, 1fr)'}, gap: 1,
    alignItems: 'start'}}>
      {!focused && !objectEditor && <Box component="nav"
        aria-label={gettext('Engine administration tasks')}
        sx={{border: 1, borderColor: 'divider', maxHeight: '72vh',
          overflow: 'auto', p: 1}}>
        <TextField select fullWidth size="small" label={gettext('Object type')}
          value={resourceKind} disabled={working} onChange={(event) => {
            const kind = event.target.value;
            const item = groupedObjects.flatMap((group) => group.objects).find((entry) => entry.resource_kind === kind);
            setResourceKind(kind); setOperationId(item?.operations?.[0]?.operation_id || '');
          }}>
          {groupedObjects.flatMap((group) => group.objects.map((item) =>
            <MenuItem key={item.resource_kind} value={item.resource_kind}>{group.title} — {item.title}</MenuItem>))}
        </TextField>
        <TextField select fullWidth size="small" label={gettext('Operation')}
          value={operationId} disabled={working} sx={{mt: 1}}
          onChange={(event) => setOperationId(event.target.value)}>
          {(objectDescriptor?.operations || []).map((item) =>
            <MenuItem key={item.operation_id} value={item.operation_id}>{item.title}</MenuItem>)}
        </TextField>
      </Box>}
      <Box component="section" aria-label={gettext('Engine task form')}
        sx={{minWidth: 0, '& .MuiFormHelperText-root': {
          whiteSpace: 'normal', overflowWrap: 'anywhere',
        }}}>
        {detachedDrop && <Alert severity="info" sx={{mb: 2}}
          aria-label={gettext('Completed object task')}>
          {gettext('The original object is no longer selected. This is its recorded response, not an editable object.')}
        </Alert>}
        {objectEditor && definitionOwner?.resource_id &&
          typeof onOpenDefinitionOwner === 'function' &&
          operationId === 'inspect' && <Box sx={{mb: 1}}>
          <Box>{nativeAdministration?.reason}</Box>
          <Button disabled={working || inspecting || openingOwner}
            onClick={async () => {
              setOpeningOwner(true);
              try {
                await onOpenDefinitionOwner(definitionOwner);
              } catch (ownerError) {
                setError(errorMessage(ownerError));
              } finally {
                setOpeningOwner(false);
              }
            }}>{gettext('Open owning %s: %s',
              definitionOwner.resource_kind, definitionOwner.display_name)}
          </Button>
        </Box>}
        {objectEditor && operationId !== 'inspect' && <Box
          aria-label={gettext('Selected administration object')}
          sx={{p: 1, mb: 1, border: 1, borderColor: 'divider',
            overflowWrap: 'anywhere'}}>
          <Box component="strong">{objectDescriptor?.title || resourceKind}</Box>
          {' · '}{selectedResource?.display_path?.join(' › ') ||
            selectedResource?.display_name}
        </Box>}
        {objectEditor && selectedResource && operations.length > 0 && <Tabs value={operation?.operation_id || false}
          variant="scrollable" scrollButtons="auto"
          aria-label={gettext('Selected object operations')}
          onChange={(_event, value) => setOperationId(value)}>
          {operations.map((item) => <Tab key={item.operation_id}
            value={item.operation_id} label={item.title} disabled={working} />)}
        </Tabs>}
        {(!objectEditor && (!focused || operationId === 'inspect') ||
          objectEditor && operationId === 'inspect') && <ObjectInspectorSection
          resource={inspectedResource || selectedResource}
          descriptor={objectEditor ? {...objectDescriptor, operations} :
            objectDescriptor} loading={inspecting}
          tabbed={objectEditor} initialSection={initialSection} selectedMember={selectedMember}
          onOperation={objectEditor ? setOperationId : undefined}
          onRefresh={objectEditor && !working &&
            JSON.stringify(draft) === JSON.stringify(baselineDraft) ?
            () => setInspectionRevision((revision) => revision + 1) : undefined} />}
        {objectEditor && selectedResource && operationId !== 'inspect' && !working &&
          JSON.stringify(draft) === JSON.stringify(baselineDraft) &&
          <Button size="small" disabled={inspecting}
            onClick={() => setInspectionRevision((revision) => revision + 1)}>
            {gettext('Refresh object properties')}</Button>}
        {(!objectEditor || operationId !== 'inspect') && <>
          <Box component="h2" sx={{mt: 0}}>
            {detachedDrop ? outcome.operationTitle : focused ? (operation?.title || gettext('Provider task')) : <>
              {objectDescriptor?.title}
              {objectDescriptor?.title && operation?.title ? ' — ' : ''}
              {operation?.title || gettext('Provider task')}
            </>}
          </Box>
          {operation?.graphical_ready === false && <Alert severity="warning"
            sx={{mb: 2}}>
            {gettext('This provider has not supplied an exact graphical form for this engine operation. Execution is blocked; ScratchRobin will not show a generic substitute.')}
          </Alert>}
          {!objectEditor && operation?.target_required && <TextField select fullWidth sx={{mt: 2}}
            disabled={working}
            label={gettext('Target resource')} value={targetResource?.resource_id || ''}
            onChange={(event) => setTargetId(event.target.value)}>
            {matchingResources.map((item) => <MenuItem key={item.resource_id}
              value={item.resource_id}>{administrationResourceLabel(item)}</MenuItem>)}
          </TextField>}
          {operation?.target_required && matchingResources.length === 0 &&
      <Alert severity="warning" sx={{mt: 2}}>{gettext('No discovered resource of this type is available. Refresh provider metadata or choose Create.')}</Alert>}
          {targetUnavailable && scopedSelection?.initialized && matchingResources.length > 0 &&
            <Alert severity="info" sx={{mt: 2}}>
              {gettext('The previous target is no longer available. Select an object explicitly before preparing another operation.')}
            </Alert>}
          <Box component="fieldset" disabled={working || inspecting}
            sx={{display: 'flex', flexDirection: 'column', gap: 2, mt: 2,
              p: 0, border: 0, minWidth: 0}}>
            <FormReference formKey={operation?.form?.form_key || 'operation:' + operation?.form_id} />
            {compactNativeForms ? <FirebirdFormLayout fields={fields} draft={draft}
              key={resourceKind + ':' + operationId + ':' + (targetResource?.resource_id || '')}
              onValidityChange={setNativeFormValid}
              disabled={working || inspecting}
              onChange={(id, value) => {
                if (!working && !inspecting) setDraft((current) =>
                  changedFieldDraft(allFields, current, id, value, inspectedResource));
              }} renderField={(field) => <VisualAdminField
                disabled={working || inspecting} field={field} value={draft[field.field_id]}
                onChange={(value) => {
                  if (!working && !inspecting) setDraft((current) =>
                    changedFieldDraft(allFields, current, field.field_id, value, inspectedResource));
                }} />} /> : <Box sx={{display: 'grid', gap: 1,
              gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 240px), 24rem))'}}>
              {fields.map((field) => <Box key={`${resourceKind}:${operationId}:${targetResource?.resource_id || ''}:${field.field_id}`} sx={{minWidth: 0,
                gridColumn: field.array_editor || field.object_editor ||
                    ['code', 'multiline', 'json', 'multiselect'].includes(field.control) ? '1 / -1' : undefined}}>
                <VisualAdminField disabled={working || inspecting} field={field} value={draft[field.field_id]}
                  onChange={(value) => {
                    if (!working && !inspecting) setDraft((current) =>
                      changedFieldDraft(allFields, current, field.field_id, value, inspectedResource));
                  }} />
              </Box>)}
            </Box>}
          </Box>
          {(operation?.blockers || []).length > 0 && <Alert severity="info" sx={{mt: 2}}>
            {gettext('Execution readiness')}: {operation.blockers.join(', ')}
          </Alert>}
          {validation && !validation.valid && <Alert severity="error" sx={{mt: 2}}>
            {validation.errors.map((item) => item.message).join(' ')}
          </Alert>}
          {plan && (() => {
            const rawStatements = Array.isArray(plan.statements)
              ? plan.statements
              : Array.isArray(plan.command_preview?.statements)
                ? plan.command_preview.statements
                : null;
            const sqlParts = rawStatements
              ? rawStatements
                .map((stmt) => (typeof stmt === 'string' ? stmt : stmt?.sql || stmt?.statement || stmt?.source || ''))
                .filter(Boolean)
              : [
                plan.sql,
                plan.source,
                plan.preview_source,
                plan.command_preview?.sql,
                plan.command_preview?.source,
              ].filter((s) => typeof s === 'string' && s.trim());
            const sqlPreview = sqlParts.length ? sqlParts.join(';\n\n') : '';
            const blockers = Array.isArray(plan.blockers) ? plan.blockers.filter(Boolean) : [];
            return (
              <Box
                role="region"
                aria-label={gettext('Provider plan preview')}
                sx={{
                  mt: 2,
                  p: 1.5,
                  border: 1,
                  borderColor: 'divider',
                  borderRadius: 1,
                  bgcolor: 'background.paper',
                }}
              >
                <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1.5, alignItems: 'center', fontSize: '0.8125rem'}}>
                  {plan.state && (
                    <Box component="span">
                      <strong>{gettext('Plan state')}:</strong> {String(plan.state)}
                    </Box>
                  )}
                  {plan.plan_id && (
                    <Box component="span" sx={{color: 'text.secondary', fontFamily: 'monospace'}}>
                      {String(plan.plan_id)}
                    </Box>
                  )}
                </Box>
                {blockers.length > 0 && (
                  <Alert severity="warning" sx={{mt: 1}}>
                    {blockers.join(', ')}
                  </Alert>
                )}
                {sqlPreview && (
                  <Box sx={{mt: 1}}>
                    <Box sx={{fontSize: '0.75rem', fontWeight: 600, color: 'text.secondary', mb: 0.5}}>
                      {gettext('SQL preview')}
                    </Box>
                    <Box
                      component="pre"
                      sx={{
                        m: 0,
                        p: 1,
                        overflow: 'auto',
                        maxHeight: 220,
                        bgcolor: 'background.default',
                        border: 1,
                        borderColor: 'divider',
                        borderRadius: 0.5,
                        fontFamily: 'monospace',
                        fontSize: '0.8125rem',
                        whiteSpace: 'pre-wrap',
                      }}
                    >
                      {sqlPreview}
                    </Box>
                  </Box>
                )}
                <Box component="details" sx={{mt: 1}}>
                  <Box
                    component="summary"
                    sx={{cursor: 'pointer', fontSize: '0.75rem', color: 'text.secondary', userSelect: 'none'}}
                  >
                    {gettext('Technical plan details')}
                  </Box>
                  <Box
                    component="pre"
                    sx={{
                      mt: 1,
                      mb: 0,
                      p: 1,
                      overflow: 'auto',
                      maxHeight: 240,
                      bgcolor: 'background.default',
                      fontSize: '0.75rem',
                    }}
                  >
                    {JSON.stringify(plan, null, 2)}
                  </Box>
                </Box>
              </Box>
            );
          })()}
          {plan?.impact && <Alert severity={
            plan.impact.availability_risk === 'high' ? 'warning' : 'info'
          } sx={{mt: 2}}>
            {gettext('Impact scope')}: {plan.impact.scope || operation?.impact_scope}.
            {' '}{gettext('Availability risk')}: {plan.impact.availability_risk || gettext('provider assessed')}.
            {' '}{plan.impact.data_movement_possible ?
              gettext('Data movement may occur.') : gettext('No data movement is expected.')}
          </Alert>}
          <ProviderAdministrationResult result={result}
            title={outcome?.operationTitle} target={outcome?.targetResource} />
          {operation?.confirmation_required && plan?.state === 'ready' &&
      <FormControlLabel control={<Checkbox checked={confirmed}
        onChange={(event) => setConfirmed(event.target.checked)} />}
      label={gettext('I confirm this provider-planned operation.')} />}
          <Box sx={{display: 'flex', gap: 1, mt: 2}}>
            <Button variant="contained" disabled={working || inspecting || !operation ||
        (compactNativeForms && !nativeFormValid) ||
        operation.graphical_ready === false ||
        targetUnavailable} onClick={preview}>
              {gettext('Validate and preview')}
            </Button>
            <Button color="warning" disabled={working || inspecting || targetUnavailable || plan?.state !== 'ready' ||
        (compactNativeForms && !nativeFormValid) ||
        !plan?.execution_available || (operation?.confirmation_required && !confirmed)}
            onClick={apply}>{gettext('Apply provider plan')}</Button>
            {working && <CircularProgress size={24} />}
          </Box>
        </>}
        {compactFirebird && <FirebirdPrivilegeQueue post={post}
          candidate={['grant', 'revoke'].includes(operationId) &&
            plan?.state === 'ready' && plan.execution_available &&
            plan.command_preview?.engine_id === 'firebird' ? {
              plan, title: operation?.title, target: targetResource,
              operationId, databaseTargetId: resourceDatabaseTargetId(targetResource),
            } : null}
          disabled={working || inspecting}
          consumePlan={() => setPlan(null)}
          beginExecution={() => {
            if (operationInFlight.current) return false;
            operationInFlight.current = true;
            setCloseBlocked(false);
            setWorking(true);
            setPlan(null);
            return true;
          }}
          endExecution={() => {
            operationInFlight.current = false;
            setWorking(false);
          }}
          onApplied={async (item) => {
            if (onMutationApplied) await onMutationApplied({
              targetResource: item.target, operationId: item.operationId,
              result: item.result,
            });
            else setInspectionRevision((revision) => revision + 1);
          }} />}
      </Box>
    </Box>
  </Box>;
}

VisualAdministration.propTypes = {
  initialSection: PropTypes.string, selectedMember: PropTypes.string,
  catalog: PropTypes.object,
  resources: PropTypes.array,
  selectedResource: PropTypes.object,
  resourceGeneration: PropTypes.string,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  onMutationApplied: PropTypes.func,
  onOpenDefinitionOwner: PropTypes.func,
  initialOperationId: PropTypes.string,
  initialResourceKind: PropTypes.string,
  initialSchema: PropTypes.string,
  focused: PropTypes.bool,
  objectEditor: PropTypes.bool,
};

function editorValue(value) {
  if (value === null) return 'null';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value ?? '');
}

function nativeValue(value) {
  if (value === 'null') return null;
  if (value === 'true') return true;
  if (value === 'false') return false;
  if (/^-?(?:\d+\.?\d*|\d*\.\d+)$/.test(value)) return Number(value);
  try {
    if (value.startsWith('{') || value.startsWith('[')) {
      return JSON.parse(value);
    }
  } catch {
    // Preserve invalid JSON-looking text as a text cell value.
  }
  return value;
}

function resourceDatabaseTargetId(resource) {
  return resource?.extensions?.cdeadmin?.database_target_id || null;
}

function preferredResourceId(resources, initialResource) {
  if (!initialResource) return '';
  const exact = resources.find((item) =>
    item.resource_id === initialResource.resource_id);
  if (exact) return exact.resource_id;

  const selectedPath = initialResource.display_path || [];
  const ancestors = resources.filter((item) => {
    const candidatePath = item.display_path || [];
    return candidatePath.length > 0 &&
      candidatePath.length <= selectedPath.length &&
      candidatePath.every((part, index) => part === selectedPath[index]);
  }).sort((left, right) =>
    (right.display_path?.length || 0) - (left.display_path?.length || 0));
  return ancestors[0]?.resource_id || '';
}

const KEY_VALUE_KINDS = new Set([
  'key', 'string', 'hash', 'list', 'set', 'sorted-set', 'stream',
  'geospatial', 'bitmap', 'hyperloglog', 'vector-set',
]);

function KeyValueDataGrid({catalog, resources, post, setError,
  initialResource}) {
  const keys = (resources || []).filter(
    (item) => KEY_VALUE_KINDS.has(item.resource_kind)
  );
  const [targetId, setTargetId] = useState(() =>
    preferredResourceId(keys, initialResource) || keys[0]?.resource_id || '');
  const paging = useNativeRowPages(post);
  const page = paging.page;
  const [editMode, setEditMode] = useState(false);
  const [editIndex, setEditIndex] = useState(0);
  const [edits, setEdits] = useState({});
  const [newValue, setNewValue] = useState('{}');
  const [deleteCandidate, setDeleteCandidate] = useState(null);
  const [working, setWorking] = useState(false);
  const hasInsertDraft = newValue !== '{}';
  const hasDrafts = Object.keys(edits).length > 0 || hasInsertDraft;
  useModalCloseGuard(() => !working && !hasDrafts);
  const target = keys.find((item) => item.resource_id === targetId);
  const descriptor = (catalog?.objects || []).find(
    (item) => item.resource_kind === target?.resource_kind
  );
  const admitted = (operationId) => (descriptor?.operations || []).some(
    (item) => item.operation_id === operationId && item.execution_available
  );

  useEffect(() => {
    const preferredId = preferredResourceId(keys, initialResource);
    if (preferredId && preferredId !== targetId) {
      setTargetId(preferredId);
      paging.reset();
      return;
    }
    if (!keys.some((item) => item.resource_id === targetId)) {
      setTargetId(keys[0]?.resource_id || '');
      paging.reset();
    }
  }, [initialResource, keys, targetId]);

  const load = async (continuation=null) => {
    if (!target) return;
    setWorking(true);
    setError(null);
    try {
      await paging.read({target_resource: target, continuation});
      setEdits({}); setNewValue('{}');
      setDeleteCandidate(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const mutate = async (operationId, draft, confirmed=false) => {
    const request = {
      resource_kind: target.resource_kind, operation_id: operationId,
      target_resource: target, draft,
    };
    const validation = await post({
      action: 'visual_admin_validate', request,
    });
    if (!validation.valid) {
      throw new Error(validation.errors.map((item) => item.message).join(' '));
    }
    const plan = await post({action: 'visual_admin_plan', request});
    if (plan.state !== 'ready' || !plan.execution_available) {
      throw new Error(
        plan.blockers?.join(', ') || gettext('The key operation is blocked.')
      );
    }
    await post({
      action: 'visual_admin_apply',
      request: {
        plan_id: plan.plan_id, plan_digest: plan.plan_digest, confirmed,
      },
    });
  };

  const saveValue = async (row, index) => {
    setWorking(true);
    setError(null);
    try {
      const original = JSON.stringify(row.values.value, null, 2);
      const source = edits[index] ?? original;
      if (source === original) return;
      await mutate('update', {
        selector: {identity_token: row.identity_token},
        changes: {value: JSON.parse(source)},
        concurrency_token: row.identity_token,
      });
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const insertValue = async () => {
    setWorking(true);
    setError(null);
    try {
      await mutate('insert', {values: JSON.parse(newValue), options: {}});
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const deleteValue = async (row) => {
    if (deleteCandidate !== row.identity_token) {
      setDeleteCandidate(row.identity_token);
      return;
    }
    setWorking(true);
    setError(null);
    try {
      await mutate('delete', {
        selector: {identity_token: row.identity_token},
        concurrency_token: row.identity_token,
        confirmation: 'provider-value-delete',
      }, true);
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    {paging.controls(load, working || hasDrafts)}
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, my: 1}}>
      <TextField select size="small" label={gettext('Data mode')} value={editMode ? 'edit' : 'view'}
        disabled={working || hasDrafts || !page} onChange={event => setEditMode(event.target.value === 'edit')}>
        <MenuItem value="view">{gettext('View')}</MenuItem><MenuItem value="edit" disabled={!admitted('insert') && !admitted('update') && !admitted('delete')}>{gettext('Edit')}</MenuItem>
      </TextField>
      {editMode && (page?.rows || []).length > 0 && <TextField select size="small" label={gettext('Record to edit')} value={Math.min(editIndex, (page?.rows || []).length - 1)}
        disabled={working || hasDrafts} onChange={event => setEditIndex(Number(event.target.value))}>
        {(page?.rows || []).map((_, index) => <MenuItem key={index} value={index}>{index + 1}</MenuItem>)}
      </TextField>}
      {hasDrafts && <Button disabled={working} onClick={() => {setEdits({}); setNewValue('{}');}}>{gettext('Discard unsubmitted edits')}</Button>}
    </Box>
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
      <TextField select sx={{minWidth: 320}}
        label={gettext('Key and native data type')} value={targetId} disabled={working || hasDrafts}
        onChange={(event) => {
          setTargetId(event.target.value); paging.reset();
        }}>
        {keys.map((item) => <MenuItem key={item.resource_id}
          value={item.resource_id}>{item.resource_kind}: {item.display_name}</MenuItem>)}
      </TextField>
      <Button variant="contained" disabled={working || hasDrafts || !target}
        onClick={() => load()}>{gettext('Load values')}</Button>
      {working && <CircularProgress size={24} />}
    </Box>
    {keys.length === 0 && <Alert severity="info" sx={{mt: 2}}>
      {gettext('No discovered Redis key is available.')}
    </Alert>}
    {target && <Box component="pre" aria-label={gettext('Redis key metadata')}
      sx={{mt: 1, p: 1, maxHeight: 160, overflow: 'auto',
        bgcolor: 'background.default'}}>
      {JSON.stringify(target.extensions || target.native || {}, null, 2)}
    </Box>}
    {page && <>
      <Alert severity="info" sx={{mt: 2}}>
        {gettext('Edits retain Redis native types and use route-bound, single-use value identities with optimistic concurrency checks.')}
      </Alert>
      {!editMode && <ProviderDataGrid rows={page.rows.map(row => row.values)} paginate={false} ariaLabel={gettext('Native key values')} />}
      {editMode && (page.rows || []).map((row, index) => index === Math.min(editIndex, page.rows.length - 1) && <Box key={row.identity_token}
        sx={{mt: 1, p: 1, border: 1, borderColor: 'divider'}}>
        <Box component="code">{JSON.stringify(row.values.selector)}</Box>
        <TextField fullWidth multiline minRows={2} maxRows={10} sx={{mt: 1}}
          disabled={working || hasInsertDraft || !admitted('update')}
          value={edits[index] ?? JSON.stringify(row.values.value, null, 2)}
          onChange={(event) => setEdits((current) => ({
            ...current, [index]: event.target.value,
          }))} />
        <Box sx={{display: 'flex', gap: 1, mt: 1}}>
          <Button disabled={working || hasInsertDraft || !admitted('update')}
            onClick={() => saveValue(row, index)}>{gettext('Save')}</Button>
          <Button color="warning" disabled={working || hasDrafts || !admitted('delete')}
            onClick={() => deleteValue(row)}>
            {deleteCandidate === row.identity_token ?
              gettext('Confirm delete') : gettext('Delete')}
          </Button>
        </Box>
      </Box>)}
      {editMode && admitted('insert') && <Box sx={{mt: 2}}>
        <TextField fullWidth multiline minRows={3}
          label={gettext('Native insert value (JSON)')} value={newValue}
          disabled={working || Object.keys(edits).length > 0}
          onChange={(event) => setNewValue(event.target.value)} />
        <Button sx={{mt: 1}} onClick={insertValue} disabled={working || Object.keys(edits).length > 0}>
          {gettext('Insert value')}
        </Button>
      </Box>}
    </>}
  </Box>;
}

KeyValueDataGrid.propTypes = {
  catalog: PropTypes.object,
  resources: PropTypes.array,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  initialResource: PropTypes.object,
};

export function StructuredDataGrid({catalog, resources, post, setError,
  languageProfile, databaseTargetId, initialResourceId, onLoadSql, sqlLoadDisabled, clientSqlDialect=3,
  autoLoad=false, browseNonce=null}) {
  const instanceScope = useProjectInstanceScope();
  const autoLoadedKeyRef = useRef(null);
  const theme = useTheme();
  const [rootFontSize, setRootFontSize] = useState(16);
  const themeScale = theme.cdeadminPresentation?.scale ?? 100;
  useLayoutEffect(() => {
    const root = document.documentElement;
    const measure = () => setRootFontSize(
      Number.parseFloat(getComputedStyle(root).fontSize) || 16);
    measure();
    // Include runtime text overrides, not only the saved presentation profile.
    const observer = new MutationObserver(measure);
    observer.observe(root, {attributes: true, attributeFilter: ['style', 'class']});
    window.addEventListener('resize', measure);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', measure);
    };
  }, [themeScale]);
  const editorScale = Math.max(themeScale / 100, rootFontSize / 16);
  const relations = (resources || []).filter(
    (item) => ['table', 'view', 'materialized-view'].includes(
      item.resource_kind
    )
  );
  const [targetId, setTargetId] = useState(() =>
    relations.some((item) => item.resource_id === initialResourceId) ?
      initialResourceId : (relations[0]?.resource_id || '')
  );
  const [page, setPage] = useState(null);
  const [pages, setPages] = useState([]);
  const [pageIndex, setPageIndex] = useState(0);
  const [editMode, setEditMode] = useState(false);
  const [pageSize, setPageSize] = useState(200);
  const [maximumRows, setMaximumRows] = useState(1000);
  const cursorRef = useRef(null);

  const [edits, setEdits] = useState({});
  const [newValues, setNewValues] = useState({});
  const [deleteCandidate, setDeleteCandidate] = useState(null);
  const hasDrafts = Object.keys(edits).length > 0 || Object.keys(newValues).length > 0;
  const retrievedRows = pages.reduce((count, item) => count + (item.rows?.length || 0), 0);
  const limitsValid = Number.isInteger(maximumRows) && maximumRows >= 1 && maximumRows <= 100000;
  const cancelCursor = async () => {
    if (!cursorRef.current) return;
    await post({action: 'visual_admin_rows_cancel', request: {continuation: cursorRef.current}});
    cursorRef.current = null;
  };
  const showPage = (index) => {
    if (working || hasDrafts || !pages[index]) return;
    setPageIndex(index); setPage(pages[index]); setDeleteCandidate(null);
  };
  const [working, setWorking] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [transaction, setTransaction] = useState(null);
  const [stagedMutationCount, setStagedMutationCount] = useState(0);
  const [autoCommit, setAutoCommit] = useState(false);
  useModalCloseGuard(() => !working && !hasDrafts && stagedMutationCount === 0);
  const sessionIdRef = useRef(null);
  const databaseTargetIdRef = useRef(null);
  const target = relations.find((item) => item.resource_id === targetId);
  const targetDescriptor = (catalog?.objects || []).find(
    (item) => item.resource_kind === target?.resource_kind
  );
  const operations = targetDescriptor?.operations || [];
  const admitted = (operationId) =>
    ((target?.resource_kind === 'table' &&
      (page?.operation_authority !== 'firebird-native-preparation' ||
       page.row_operations?.includes(operationId))) ||
      (target?.resource_kind === 'view' &&
        (page?.editable || (operationId === 'insert' && page?.insert_identity_token)) &&
        page?.row_operations?.includes(operationId))) &&
    operations.some((item) => item.operation_id === operationId &&
      item.execution_available);
  const selectedDatabaseTargetId = resourceDatabaseTargetId(target) ||
    databaseTargetId || null;

  useEffect(() => {
    sessionIdRef.current = sessionId;
    databaseTargetIdRef.current = selectedDatabaseTargetId;
  }, [selectedDatabaseTargetId, sessionId]);

  useEffect(() => () => {
    const retainedSessionId = sessionIdRef.current;
    if (!retainedSessionId) return;
    post({
      action: 'close_session', session_id: retainedSessionId,
      database_target_id: databaseTargetIdRef.current,
    }).catch(() => {});
    sessionIdRef.current = null;
  }, [post]);

  useEffect(() => {
    if (!relations.some((item) => item.resource_id === targetId)) {
      if (sessionIdRef.current) return;
      setTargetId(relations[0]?.resource_id || '');
      setPage(null); setPages([]); setPageIndex(0);
      setTransaction(null);
    }
  }, [relations, targetId]);

  const ensureSession = async () => {
    if (sessionId) return sessionId;
    if (!languageProfile) {
      throw new Error(gettext('No provider query language is available.'));
    }
    const opened = await post({
      action: 'open_session', language_profile: languageProfile,
      ...(languageProfile === 'firebird-sql' ? {session_purpose: 'firebird-row-grid'} : {}),
      database_target_id: selectedDatabaseTargetId,
    });
    sessionIdRef.current = opened.session_id;
    databaseTargetIdRef.current = selectedDatabaseTargetId;
    setSessionId(opened.session_id);
    return opened.session_id;
  };

  const load = async (continuation=null) => {
    if (!target || !limitsValid) return;
    setWorking(true);
    setError(null);
    try {
      if (!continuation) await cancelCursor();
      const activeSession = await ensureSession();
      const remaining = maximumRows - (continuation ? retrievedRows : 0);
      if (remaining <= 0) return;
      const nextPage = await post({
        action: 'visual_admin_rows',
        request: {
          target_resource: target, limit: Math.min(pageSize, maximumRows), continuation,
          session_id: activeSession,
          database_target_id: selectedDatabaseTargetId,
        },
      });
      if (nextPage.rows?.length > remaining) {
        nextPage.prefetched_excess_rows = nextPage.rows.length - remaining;
        nextPage.rows = nextPage.rows.slice(0, remaining);
        nextPage.retrieval_limited = true;
      }
      cursorRef.current = nextPage.continuation || null;
      const nextPages = continuation ? [...pages, nextPage] : [nextPage];
      const count = nextPages.reduce((sum, item) => sum + (item.rows?.length || 0), 0);
      if (count >= maximumRows && cursorRef.current) {
        await cancelCursor();
        nextPage.continuation = null;
        nextPage.retrieval_limited = true;
      }
      setPages(nextPages);
      setPageIndex(nextPages.length - 1);
      setPage(nextPage);
      setEdits({});
      setNewValues({});
      setDeleteCandidate(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  useEffect(() => {
    if (!autoLoad || !target || working || !limitsValid) return;
    const loadKey = `${target.resource_id}:${browseNonce || 'initial'}`;
    if (autoLoadedKeyRef.current === loadKey) return;
    autoLoadedKeyRef.current = loadKey;
    load();
  }, [autoLoad, browseNonce, limitsValid, target?.resource_id]);

  useEffect(() => {
    if (typeof window === 'undefined' || !instanceScope?.instanceId) return undefined;
    const onGridAction = (event) => {
      if (event?.detail?.instanceId && event.detail.instanceId !== instanceScope.instanceId) return;
      const act = event?.detail?.action;
      if (act === 'load') load();
      else if (act === 'commit') controlTransaction('commit');
      else if (act === 'rollback') controlTransaction('rollback');
      else if (act === 'toggle_edit') setEditMode((prev) => !prev);
    };
    window.addEventListener('scratchrobin:provider-grid-action', onGridAction);
    return () => window.removeEventListener('scratchrobin:provider-grid-action', onGridAction);
  });

  const mutate = async (operationId, draft, confirmed=false) => {
    const activeSession = await ensureSession();
    const request = {
      resource_kind: target.resource_kind, operation_id: operationId,
      target_resource: target, draft, session_id: activeSession,
      database_target_id: selectedDatabaseTargetId,
    };
    const validation = await post({
      action: 'visual_admin_validate', request,
    });
    if (!validation.valid) {
      throw new Error(validation.errors.map((item) => item.message).join(' '));
    }
    const plan = await post({action: 'visual_admin_plan', request});
    if (plan.state !== 'ready' || !plan.execution_available) {
      throw new Error(
        plan.blockers?.join(', ') || gettext('The row plan is blocked.')
      );
    }
    await cancelCursor();
    setPages([]); setPageIndex(0);
    const applied = await post({
      action: 'visual_admin_apply',
      request: {
        plan_id: plan.plan_id, plan_digest: plan.plan_digest, confirmed,
        session_id: activeSession,
        database_target_id: selectedDatabaseTargetId,
      },
    });
    if (applied?.provider_result?.staged_in_provider_session !== true) {
      throw new Error(gettext(
        'The provider did not retain this grid edit in its transaction session.'
      ));
    }
    setStagedMutationCount((count) => count + 1);
    // The mutation is already staged: never offer to replay its draft if commit fails.
    setEdits({}); setNewValues({}); setDeleteCandidate(null);
    if (autoCommit) {
      try {
        setTransaction(await post({
          action: 'transaction_action', session_id: activeSession,
          transaction_action: 'commit', database_target_id: selectedDatabaseTargetId,
        }));
        setStagedMutationCount(0);
      } catch (error) {
        setAutoCommit(false);
        throw error;
      }
    }
  };

  const controlTransaction = async (action) => {
    if (!sessionId) return;
    setWorking(true);
    setError(null);
    try {
      await cancelCursor();
      setTransaction(await post({
        action: 'transaction_action', session_id: sessionId,
        transaction_action: action,
        database_target_id: selectedDatabaseTargetId,
      }));
      setStagedMutationCount(0);
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const refreshTransaction = async () => {
    if (!sessionId) return;
    setWorking(true);
    setError(null);
    try {
      setTransaction(await post({
        action: 'transaction', session_id: sessionId,
        database_target_id: selectedDatabaseTargetId,
      }));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const releaseSession = async () => {
    if (!sessionId || stagedMutationCount > 0) return;
    setWorking(true);
    setError(null);
    try {
      await post({
        action: 'close_session', session_id: sessionId,
        database_target_id: selectedDatabaseTargetId,
      });
      sessionIdRef.current = null;
      cursorRef.current = null;
      setPage(null); setPages([]); setPageIndex(0);
      setSessionId(null);
      setTransaction(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const saveRow = async (row, index) => {
    setWorking(true);
    setError(null);
    try {
      const changes = {};
      Object.entries(edits[index] || {}).forEach(([name, value]) => {
        if (value !== editorValue(row.values[name])) {
          const kind = page.columns.find((column) => column.name === name)?.input_kind;
          changes[name] = kind ? rowInputValue(value, kind, page.columns.find((column) => column.name === name)?.array_spec) : nativeValue(value);
        }
      });
      if (Object.keys(changes).length === 0) return;
      await mutate('update', {
        selector: {identity_token: row.identity_token}, changes,
        concurrency_token: row.identity_token,
      });
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const insertRow = async () => {
    setWorking(true);
    setError(null);
    try {
      const values = {};
      Object.entries(newValues).forEach(([name, value]) => {
        const kind = page.columns.find((column) => column.name === name)?.input_kind;
        values[name] = kind ? rowInputValue(value, kind, page.columns.find((column) => column.name === name)?.array_spec) : nativeValue(value);
      });
      await mutate('insert', {values, options: target.resource_kind === 'view' ?
        {identity_token: page.insert_identity_token} : {}});
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const deleteRow = async (row) => {
    if (deleteCandidate !== row.identity_token) {
      setDeleteCandidate(row.identity_token);
      return;
    }
    setWorking(true);
    setError(null);
    try {
      await mutate('delete', {
        selector: {identity_token: row.identity_token},
        concurrency_token: row.identity_token,
        confirmation: 'provider-row-delete',
      }, true);
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const gridRows = page ? [
    ...(page.rows || []).map((row, index) => ({
      ...(row.values || {}),
      __rowIndex: index,
      __identityToken: row.identity_token,
      __providerRow: row,
    })),
    ...(editMode && admitted('insert') ? [{
      ...newValues, __rowIndex: -1, __insert: true,
      __identityToken: '__new__',
    }] : []),
  ] : [];
  const gridColumns = (page?.columns || []).map((column) => ({
    ...column,
    // Inline editors contain a NULL/value selector as well as the value.
    // Keep them usable at enlarged text sizes; scroll rather than compress.
    minWidth: Math.max(column.minWidth || 0, Math.ceil((editMode ? 360 : 140) * editorScale)),
    key: typeof column.key === 'string' ? column.key : column.name,
    name: `${column.name}${(column.identity_key || column.key === true) ? ' 🔑' : ''}`,
    editable: false,
    renderCell: ({row}) => !editMode ? <span title={editorValue(row[column.name])}>{row[column.name] === null ? 'NULL' : editorValue(row[column.name])}</span> : <Box sx={{display: 'flex', alignItems: 'center'}}>
      {column.input_kind ? <ProviderRowInput kind={column.input_kind}
        blobIdentity={JSON.stringify([selectedDatabaseTargetId, targetId, row.__identityToken, column.name])}
        spec={column.array_spec}
        firebirdBlob={languageProfile?.startsWith('firebird-') && column.native_type === 'BLOB' && ['text', 'binary'].includes(column.input_kind)}
        label={`${column.name} ${row.__insert ? gettext('new value') : gettext('value')}`}
        draft={row.__insert ? (newValues[column.name] ?? rowInputDraft('')) :
          (edits[row.__rowIndex]?.[column.name] ?? rowInputDraft(row[column.name], column.input_kind))}
        disabled={working || (Object.keys(newValues).length > 0 && !row.__insert) ||
          Object.keys(edits).some((index) => Number(index) !== row.__rowIndex) || (row.__insert ?
          (column.insertable ?? column.editable) === false :
          column.editable === false || !page.editable)}
        onChange={(value) => row.__insert ?
          setNewValues((current) => ({...current, [column.name]: value})) :
          setEdits((current) => ({...current, [row.__rowIndex]: {
            ...current[row.__rowIndex], [column.name]: value,
          }}))} /> : <TextField size="small"
        inputProps={{'aria-label': `${column.name} ${row.__insert ?
          gettext('new value') : gettext('value')}`}}
        placeholder={row.__insert ? gettext('New value') : undefined}
        value={row.__insert ? (newValues[column.name] || '') :
          (edits[row.__rowIndex]?.[column.name] ??
          editorValue(row[column.name]))}
        disabled={working || (Object.keys(newValues).length > 0 && !row.__insert) ||
          Object.keys(edits).some((index) => Number(index) !== row.__rowIndex) || (row.__insert ?
          (column.insertable ?? column.editable) === false : column.editable === false) ||
        (!row.__insert && !page.editable)}
        onChange={(event) => row.__insert ?
          setNewValues((current) => ({
            ...current, [column.name]: event.target.value,
          })) : setEdits((current) => ({
            ...current,
            [row.__rowIndex]: {
              ...current[row.__rowIndex], [column.name]: event.target.value,
            },
          }))} />}
      {row.__insert && Object.hasOwn(newValues, column.name) &&
      <Button size="small" disabled={working}
        aria-label={gettext('Omit %s from insert', column.name)}
        onClick={() => setNewValues((current) => {
          const next = {...current};
          delete next[column.name];
          return next;
        })}>{gettext('Omit')}</Button>}
    </Box>,
  }));
  if (page && editMode) {
    gridColumns.push({
      key: '__actions', name: gettext('Actions'), width: '10rem',
      minWidth: Math.ceil(150 * editorScale),
      exportable: false, editable: false,
      renderCell: ({row}) => row.__insert ?
        <Button disabled={working || (Object.keys(newValues).length === 0 &&
          !page.insert_default_values)}
        onClick={insertRow}>{page.insert_default_values &&
          Object.keys(newValues).length === 0 ?
            gettext('Insert default row') : gettext('Insert row')}</Button> :
        <Box sx={{display: 'flex', gap: 1, width: 'max-content'}}>
          <GridAction label={gettext('Save')} disabled={working || !row.__identityToken ||
            !admitted('update') || !Object.keys(edits[row.__rowIndex] || {}).length}
          onClick={() => saveRow(row.__providerRow, row.__rowIndex)}>
            <SaveIcon fontSize="small" /></GridAction>
          <GridAction label={deleteCandidate === row.__identityToken ? gettext('Confirm delete') : gettext('Delete')} color="warning" disabled={working || hasDrafts || !row.__identityToken ||
            !admitted('delete')} onClick={() => deleteRow(row.__providerRow)}>
            <DeleteOutlineIcon fontSize="small" /></GridAction>
        </Box>,
    });
  }

  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
      <TextField select size="small" sx={{width: '20rem', maxWidth: '100%'}}
        label={gettext('Table or view')}
        value={targetId} disabled={working || hasDrafts || stagedMutationCount > 0}
        onChange={async (event) => {
          const nextTarget = event.target.value;
          try {
            await cancelCursor();
            if (sessionId) await post({action: 'close_session', session_id: sessionId,
              database_target_id: selectedDatabaseTargetId});
            sessionIdRef.current = null; setSessionId(null);
            setTargetId(nextTarget); setPage(null); setPages([]); setPageIndex(0);
            setTransaction(null); setEditMode(false);
          } catch (error) { setError(errorMessage(error)); }
        }}>
        {relations.map((item) => <MenuItem key={item.resource_id}
          value={item.resource_id}>{(item.display_path || [item.display_name]).join('.')}</MenuItem>)}
      </TextField>
      <TextField size="small" select label={gettext('Rows per page')} value={pageSize}
        disabled={working || Boolean(page)} onChange={(event) => setPageSize(Number(event.target.value))}
        sx={{width: '8rem'}}>{[25, 50, 100, 200, 500].map((value) =>
          <MenuItem key={value} value={value}>{value}</MenuItem>)}</TextField>
      <TextField size="small" type="number" label={gettext('Maximum rows retrieved')}
        value={maximumRows} disabled={working || Boolean(page)} error={!limitsValid}
        inputProps={{min: 1, max: 100000}} sx={{width: '12rem'}}
        onChange={(event) => setMaximumRows(Number(event.target.value))} />
      <TextField select size="small" label={gettext('Grid mode')} value={editMode ? 'edit' : 'view'}
        disabled={working || hasDrafts || !page} sx={{width: '8rem'}}
        onChange={(event) => setEditMode(event.target.value === 'edit')}>
        <MenuItem value="view">{gettext('View')}</MenuItem>
        <MenuItem value="edit" disabled={!admitted('insert') && !admitted('update') && !admitted('delete')}>
          {gettext('Edit')}</MenuItem>
      </TextField>
      <Button variant="contained" disabled={working || !target || hasDrafts || !limitsValid}
        onClick={() => load()}>{gettext('Load rows')}</Button>
      <FormControlLabel label={gettext('Autocommit')} control={<Checkbox size="small"
        checked={autoCommit} disabled={working || hasDrafts || stagedMutationCount > 0}
        onChange={(event) => setAutoCommit(event.target.checked)} />} />
      <GridAction label={gettext('Commit changes')} disabled={autoCommit || working || hasDrafts || stagedMutationCount === 0}
        onClick={() => controlTransaction('commit')}><CheckIcon fontSize="small" /></GridAction>
      <GridAction label={gettext('Rollback changes')} color="warning"
        disabled={autoCommit || working || hasDrafts || stagedMutationCount === 0}
        onClick={() => controlTransaction('rollback')}><UndoIcon fontSize="small" /></GridAction>
      <Button disabled={working || !sessionId}
        onClick={refreshTransaction}>
        {gettext('Provider transaction state')}</Button>
      <Button disabled={working || hasDrafts || !sessionId || stagedMutationCount > 0}
        onClick={releaseSession}>{gettext('Close data session')}</Button>
      {working && <CircularProgress size={24} />}
    </Box>
    {relations.length === 0 && <Alert severity="info" sx={{mt: 2}}>
      {gettext('No discovered table or view is available.')}
    </Alert>}
    {hasDrafts && <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
      <span>{gettext('Save or discard unsubmitted edits before navigating.')}</span>
      <Button disabled={working} onClick={() => {setEdits({}); setNewValues({}); setDeleteCandidate(null);}}>
        {gettext('Discard unsubmitted edits')}</Button>
    </Box>}
    {page && <>
      <GridNavigation page={pageIndex} pages={pages.length} busy={working || hasDrafts}
        canNext={pageIndex < pages.length - 1 || Boolean(cursorRef.current)}
        endKnown={!cursorRef.current}
        onFirst={() => showPage(0)} onPrevious={() => showPage(pageIndex - 1)}
        onNext={() => pageIndex < pages.length - 1 ? showPage(pageIndex + 1) : load(cursorRef.current)}
        onLast={() => showPage(pages.length - 1)}>
        <span>{gettext('%s rows retained', retrievedRows)}</span>
        {pages.at(-1)?.retrieval_limited && <span>{gettext('Retrieval limit reached')}</span>}
        {pages.at(-1)?.prefetched_excess_rows > 0 && <span>{gettext('%s excess rows from the final native batch discarded', pages.at(-1).prefetched_excess_rows)}</span>}
      </GridNavigation>
      {stagedMutationCount > 0 && <Alert severity="warning" sx={{mt: 2}}
        aria-label={gettext('Staged provider grid changes')}>
        {gettext('%s grid change(s) are staged in the provider session. Commit or roll back before changing tables or closing this workspace.', stagedMutationCount)}
      </Alert>}
      <Alert severity={page.editable ? 'info' : 'warning'} sx={{mt: 2}}>
        {admitted('insert') && !page.editable ?
          gettext('Insertion is available. Existing rows cannot be changed without an admitted row identity.') :
          page.editable ? gettext('Edits use provider-issued native row identities.') :
            target?.resource_kind === 'table' ?
              gettext('This table is read-only because the provider did not admit a stable row identity.') :
              gettext('This grid is read-only because ScratchRobin has no admitted view row-mutation contract. The engine may support writes to this view through native commands; this message does not classify the view as read-only in the engine.')}
      </Alert>
      {languageProfile?.startsWith('firebird-') && <Box component="details" sx={{my: 1}}>
        <Box component="summary" sx={{cursor: 'pointer'}}>{gettext('Generate SQL from fetched rows')}</Box>
        <FirebirdRowSql page={page} table={target?.display_name || ''} clientSqlDialect={clientSqlDialect}
          onLoad={onLoadSql} disabled={working || sqlLoadDisabled} />
      </Box>}
      <ProviderDataGrid columns={gridColumns} rows={gridRows} paginate={false}
        contract={page.grid || {}}
        gridId={page.grid?.grid_id || `provider/admin/${targetId}`}
        readOnly={!editMode || !page.editable}
        rowKeyGetter={(row) => row.__identityToken ?? `display-row-${row.__rowIndex}`}
        ariaLabel={gettext('Provider table or view rows')} />
      {transaction && <ProviderTransactionObservation transaction={transaction}
        label={gettext('Provider grid transaction state')} />}
    </>}
    {cursorRef.current && <Button disabled={working || hasDrafts} onClick={async () => {
      try {
        await cancelCursor();
        const closed = pages.map((item) => ({...item, continuation: null}));
        setPages(closed); setPage(closed[pageIndex]);
      } catch (error) {setError(errorMessage(error));}
    }}>{gettext('Cancel row cursor')}</Button>}
  </Box>;
}

StructuredDataGrid.propTypes = {
  autoLoad: PropTypes.bool,
  browseNonce: PropTypes.oneOfType([PropTypes.string, PropTypes.number]),
  clientSqlDialect: PropTypes.number,
  catalog: PropTypes.object,
  resources: PropTypes.array,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  languageProfile: PropTypes.string,
  databaseTargetId: PropTypes.string,
  initialResourceId: PropTypes.string,
  onLoadSql: PropTypes.func,
  sqlLoadDisabled: PropTypes.bool,
};

const ANALYTIC_CONTAINER_KINDS = {
  'time-series-analytic': ['table'],
  'vector-analytic': ['collection'],
  'search-analytic': ['index'],
  'search-document-analytic': ['index'],
  'columnar-analytic': ['table'],
  'wide-column': ['table'],
  'bitemporal-document-relational': ['table'],
};

function AnalyticDataBrowser({modelFamily, resources, post, setError,
  initialResource}) {
  const kinds = ANALYTIC_CONTAINER_KINDS[modelFamily] || [];
  const containers = (resources || []).filter(
    (item) => kinds.includes(item.resource_kind)
  );
  const [targetId, setTargetId] = useState(() =>
    preferredResourceId(containers, initialResource) ||
      containers[0]?.resource_id || '');
  const [filterSource, setFilterSource] = useState('{}');
  const paging = useNativeRowPages(post);
  const page = paging.page;
  const [working, setWorking] = useState(false);
  const target = containers.find((item) => item.resource_id === targetId);

  useEffect(() => {
    const preferredId = preferredResourceId(containers, initialResource);
    if (preferredId && preferredId !== targetId) {
      setTargetId(preferredId);
      paging.reset();
      return;
    }
    if (!containers.some((item) => item.resource_id === targetId)) {
      setTargetId(containers[0]?.resource_id || '');
      paging.reset();
    }
  }, [containers, initialResource, targetId]);

  const load = async (continuation=null) => {
    if (!target) return;
    setWorking(true);
    setError(null);
    try {
      const request = {target_resource: target, limit: 200, continuation};
      if (['vector-analytic', 'search-analytic',
        'search-document-analytic'].includes(modelFamily)) {
        request.filter = JSON.parse(filterSource || '{}');
      }
      await paging.read(request);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const records = page?.records || page?.documents || [];
  const components = {
    'time-series-analytic': 'cdeadmin/results/TimeSeriesView',
    'vector-analytic': 'cdeadmin/results/VectorView',
    'search-analytic': 'cdeadmin/results/SearchView',
    'search-document-analytic': 'cdeadmin/results/SearchView',
    'columnar-analytic': 'cdeadmin/results/ColumnarView',
    'wide-column': 'cdeadmin/results/WideColumnView',
    'bitemporal-document-relational':
      'cdeadmin/results/BitemporalDocumentView',
  };
  const viewModel = ['columnar-analytic', 'wide-column'].includes(modelFamily) ? {
    rows: records, columns: page?.columns || page?.schema?.columns || [],
    native_observation: page?.native_observation || {},
  } : {
    records, schema: page?.schema || page?.metadata || {},
    temporal_fields: page?.temporal_fields || {},
  };
  const specializedResult = page ? {
    component_reference: components[modelFamily],
    descriptor: {
      result_kind: page.grid?.result_kind,
      grid: {...page.grid, native_page: true},
    },
    view_model: viewModel,
  } : null;
  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    {paging.controls(load, working)}
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
      <TextField select sx={{minWidth: 280}}
        label={gettext('Analytic data container')} value={targetId}
        onChange={(event) => {setTargetId(event.target.value); paging.reset();}}>
        {containers.map((item) => <MenuItem key={item.resource_id}
          value={item.resource_id}>
          {(item.display_path || [item.display_name]).join('.')}
        </MenuItem>)}
      </TextField>
      <Button variant="contained" disabled={working || !target}
        onClick={() => load()}>{gettext('Load data')}</Button>
      {working && <CircularProgress size={24} />}
    </Box>
    {['vector-analytic', 'search-analytic',
      'search-document-analytic'].includes(modelFamily) &&
      <StructuredField fullWidth multiline
        minRows={2} sx={{mt: 2}} label={gettext('Native filter')}
        value={filterSource}
        onChange={(event) => setFilterSource(event.target.value)} />}
    {containers.length === 0 && <Alert severity="info" sx={{mt: 2}}>
      {gettext('No discovered analytic data container is available.')}
    </Alert>}
    {page && <Alert severity="info" sx={{mt: 2}}>
      {gettext('Use the Administration tab for provider-validated inserts, updates, deletes, schema changes, indexes, retention, and security operations.')}
    </Alert>}
    {specializedResult && <ResultView rendered={specializedResult} />}

  </Box>;
}

AnalyticDataBrowser.propTypes = {
  modelFamily: PropTypes.string.isRequired,
  resources: PropTypes.array,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  initialResource: PropTypes.object,
};

function ResultTable({rendered}) {
  const view = rendered?.view_model;
  const columns = view?.columns || [];
  const rows = view?.rows || [];
  const contract = rendered?.descriptor?.grid || {};
  return (
    <ProviderDataGrid columns={columns} rows={rows} contract={contract}
      ariaLabel={gettext('Tabular provider results')} />
  );
}

ResultTable.propTypes = {rendered: PropTypes.object};

function KeyValueView({rendered}) {
  const entries = rendered?.view_model?.entries ||
    rendered?.view_model?.records || rendered?.view_model?.rows || [];
  return <Box aria-label={gettext('Key-value results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    <ProviderDataGrid rows={entries}
      contract={rendered?.descriptor?.grid || {}}
      ariaLabel={gettext('Key-value command result grid')} />
  </Box>;
}

KeyValueView.propTypes = {rendered: PropTypes.object};

function resultCell(value) {
  if (value === null || value === undefined) return '';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

function providerGridColumns(columns=[]) {
  return columns.map((column, index) => ({
    ...column,
    key: column.key || column.name || `column_${index + 1}`,
    name: column.name || column.label || column.key || `Column ${index + 1}`,
    engineType: column.engine_type || column.engineType || column.type || '',
    cellType: column.cell_type || column.cellType,
    editable: column.editable === true && column.read_only !== true,
    exportable: column.exportable !== false,
    resizable: column.resizable !== false,
  }));
}

const ServerPagedResultContext = createContext(false);

function ProviderDataGrid({columns=[], rows=[], contract={}, ariaLabel,
  readOnly=true, gridId, paginate: requestedPagination=contract.native_page !== true, ...props}) {
  const serverPaged = useContext(ServerPagedResultContext);
  const paginate = requestedPagination && !serverPaged && rows.length > 0;
  const gridRows = rows.map((row) => {
    if (Array.isArray(row) && columns.length) {
      return Object.fromEntries(row.map((value, index) => [
        String(columns[index]?.key ?? columns[index]?.name ?? index), value,
      ]));
    }
    return row && typeof row === 'object' && !Array.isArray(row) ? row : {value: row};
  });
  const inferredColumns = columns.length || !gridRows.length ? columns :
    Object.keys(gridRows[0]).map((name) => ({
      key: name, name,
      cell_type: typeof gridRows[0][name] === 'object' ? 'json' : undefined,
    }));
  const contractColumns = contract.columns || [];
  const suppliedColumns = inferredColumns.map((column, index) => {
    const key = column.key || column.name || `column_${index + 1}`;
    const metadata = contractColumns.find((item) =>
      (item.key || item.name) === key || item.name === column.name
    );
    const merged = {...metadata, ...column};
    if (!merged.cell_type && !merged.cellType && gridRows.some((row) =>
      row?.[key] !== null && typeof row?.[key] === 'object')) {
      merged.cell_type = 'json';
    }
    return merged;
  });
  const finalColumns = providerGridColumns(
    suppliedColumns.length ? suppliedColumns : contractColumns
  );
  return <Box sx={{minWidth: 0, mt: 1, height: paginate ? 'min(58vh, 38rem)' : 'min(52vh, 34rem)', minHeight: 180}}
    onMouseDownCapture={(event) => {
      const button = event.target.closest?.('button');
      if (event.button !== 0 || !button || button.disabled ||
        !event.currentTarget.contains(button)) return;
      event.preventDefault();
      button.focus({preventScroll: true});
    }}>
    <PagedDataGrid columns={finalColumns} rows={gridRows} pagination={paginate}
      gridId={gridId || contract.grid_id || 'provider/result'}
      persistColumnState selectionMode={contract.selection_mode || 'row'}
      enableCellSelect={contract.selection_mode === 'cell' ||
      contract.selection_mode === 'range'}
      readOnly={readOnly || contract.read_only !== false}
      aria-label={ariaLabel || contract.accessible_name ||
      gettext('Provider data grid')}
      noRowsText={gettext('Query completed without rows.')}
      {...props} />
  </Box>;
}

ProviderDataGrid.propTypes = {
  paginate: PropTypes.bool,
  columns: PropTypes.array,
  rows: PropTypes.array,
  contract: PropTypes.object,
  ariaLabel: PropTypes.string,
  readOnly: PropTypes.bool,
  gridId: PropTypes.string,
};

function WideColumnView({rendered}) {
  const view = rendered?.view_model || {};
  const columns = view.columns || [];
  const rows = view.rows || [];
  const warnings = view.native_observation?.warnings || [];
  return <Box aria-label={gettext('Wide-column results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    {warnings.length > 0 && <Alert severity="warning" sx={{mb: 1}}>
      {warnings.join(' ')}
    </Alert>}
    <ProviderDataGrid columns={columns.map((column) => ({
      ...column, key: column.key || column.name,
      name: `${column.name} (${column.type || gettext('CQL value')})`,
    }))} rows={rows}
    contract={rendered?.descriptor?.grid || {}}
    ariaLabel={gettext('Wide-column data grid')} />
  </Box>;
}

WideColumnView.propTypes = {rendered: PropTypes.object};

function ColumnarView({rendered}) {
  const view = rendered?.view_model || {};
  const columns = view.columns || [];
  const rows = view.rows || [];
  return <Box aria-label={gettext('Columnar results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    <ProviderDataGrid columns={columns.map((column) => ({
      ...column, key: column.key || column.name,
      name: `${column.name} (${column.type || ''})`,
    }))} rows={rows}
    contract={rendered?.descriptor?.grid || {}}
    ariaLabel={gettext('Columnar data grid')} />
  </Box>;
}

ColumnarView.propTypes = {rendered: PropTypes.object};

function CubePivotView({rendered}) {
  const view = rendered?.view_model || {};
  const [transposed, setTransposed] = useState(false);
  const [drillDepth, setDrillDepth] = useState((view.levels || []).length);
  const levels = (view.levels || []).slice(0, drillDepth);
  const measures = view.measures || [];
  const cells = view.cells || [];
  const pivotNames = [
    ...(transposed ? measures : levels),
    ...(transposed ? levels : measures),
  ];
  const pivotColumns = pivotNames.map((name) => ({key: name, name}));
  const pivotRows = cells.map((cell) => Object.fromEntries(pivotNames.map(
    (name) => [name, transposed ?
      (cell.measures?.[name] ?? cell.coordinates?.[name]) :
      (cell.coordinates?.[name] ?? cell.measures?.[name])]
  )));
  const exportCellset = (format) => {
    let content;
    let type;
    if (format === 'json') {
      content = JSON.stringify(view, null, 2);
      type = 'application/json';
    } else {
      const quote = (value) => `"${String(value ?? '').replaceAll('"', '""')}"`;
      const names = [...levels, ...measures];
      content = [names, ...cells.map((cell) => [
        ...levels.map((name) => cell.coordinates?.[name]),
        ...measures.map((name) => cell.measures?.[name]),
      ])].map((row) => row.map(quote).join(',')).join('\n');
      type = 'text/csv';
    }
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([content], {type}));
    link.download = `cellset.${format}`;
    link.click();
    URL.revokeObjectURL(link.href);
  };
  return <Box aria-label={gettext('Cube pivot results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center', mb: 1}}>
      <Button onClick={() => setTransposed((value) => !value)}>
        {gettext('Transpose axes')}</Button>
      <Button disabled={drillDepth >= (view.levels || []).length}
        onClick={() => setDrillDepth((value) => value + 1)}>
        {gettext('Drill down')}</Button>
      <Button disabled={drillDepth <= 1}
        onClick={() => setDrillDepth((value) => value - 1)}>
        {gettext('Drill up')}</Button>
      <Button onClick={() => exportCellset('csv')}>{gettext('Export CSV')}</Button>
      <Button onClick={() => exportCellset('json')}>{gettext('Export JSON')}</Button>
    </Box>
    {(view.slice || []).length > 0 && <Alert severity="info" sx={{mb: 1}}>
      {gettext('Active slice')}: {JSON.stringify(view.slice)}
    </Alert>}
    <ProviderDataGrid columns={pivotColumns} rows={pivotRows}
      contract={{...rendered?.descriptor?.grid,
        grid_id: `${rendered?.descriptor?.grid?.grid_id || 'provider/cellset'}/${
          transposed ? 'transposed' : 'standard'}`,
        selection_mode: 'range'}}
      ariaLabel={gettext('Cube pivot cell grid')} />
  </Box>;
}

CubePivotView.propTypes = {rendered: PropTypes.object};

function TimeSeriesView({rendered}) {
  const records = rendered?.view_model?.records || [];
  const schema = rendered?.view_model?.schema || {};
  return <Box aria-label={gettext('Time-series results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap', mb: 1}}>
      {schema.measurement && <Box><strong>{gettext('Measurement')}:</strong>
        {' '}{resultCell(schema.measurement)}</Box>}
      {schema.tags && <Box><strong>{gettext('Tags')}:</strong>
        {' '}{resultCell(schema.tags)}</Box>}
      {schema.fields && <Box><strong>{gettext('Fields')}:</strong>
        {' '}{resultCell(schema.fields)}</Box>}
      {(schema.retention || schema.retention_policy) && <Box>
        <strong>{gettext('Retention')}:</strong>{' '}
        {resultCell(schema.retention || schema.retention_policy)}</Box>}
    </Box>
    <ProviderDataGrid rows={records}
      contract={rendered?.descriptor?.grid || {}}
      ariaLabel={gettext('Time-series point grid')} />
  </Box>;
}

TimeSeriesView.propTypes = {rendered: PropTypes.object};

function VectorView({rendered}) {
  const records = rendered?.view_model?.records || [];
  const schema = rendered?.view_model?.schema || {};
  return <Box aria-label={gettext('Vector results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    {Object.keys(schema).length > 0 && <Box component="pre"
      aria-label={gettext('Vector collection metadata')}
      sx={{p: 1, bgcolor: 'background.default', whiteSpace: 'pre-wrap'}}>
      {JSON.stringify(schema, null, 2)}
    </Box>}
    <ProviderDataGrid rows={records}
      contract={rendered?.descriptor?.grid || {}}
      ariaLabel={gettext('Vector match grid')} />
  </Box>;
}

VectorView.propTypes = {rendered: PropTypes.object};

function SearchView({rendered}) {
  const records = rendered?.view_model?.records || [];
  return <Box aria-label={gettext('Search results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    <ProviderDataGrid rows={records}
      contract={rendered?.descriptor?.grid || {}}
      ariaLabel={gettext('Indexed document search grid')} />
  </Box>;
}

SearchView.propTypes = {rendered: PropTypes.object};

function DocumentTreeView({rendered}) {
  const records = rendered?.view_model?.records || [];
  return <Box aria-label={gettext('Document results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    {records.map((record, index) => <Box component="pre" key={index}
      sx={{p: 1, mb: 1, bgcolor: 'background.default', whiteSpace: 'pre-wrap'}}>
      {JSON.stringify(record, null, 2)}
    </Box>)}
    {records.length === 0 && <Box>{gettext('Query completed without documents.')}</Box>}
  </Box>;
}

DocumentTreeView.propTypes = {rendered: PropTypes.object};

function QueryPlanView({rendered}) {
  const view = rendered?.view_model || {};
  const nodes = view.nodes || view.plan || view.records || view.rows || view;
  return <Box aria-label={gettext('Query plan results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    <Alert severity="info" sx={{mb: 1}}>
      {gettext('This plan is the provider\'s native presentation; ScratchRobin does not reinterpret cost, finality, or execution state.')}
    </Alert>
    <Box component="pre" sx={{whiteSpace: 'pre-wrap', mb: 0}}>
      {JSON.stringify(nodes, null, 2)}
    </Box>
  </Box>;
}

QueryPlanView.propTypes = {rendered: PropTypes.object};

function BitemporalDocumentView({rendered}) {
  const records = rendered?.view_model?.records || [];
  const temporal = rendered?.view_model?.temporal_fields || {};
  const temporalNames = [
    ...(temporal.valid_time || []), ...(temporal.system_time || []),
  ];
  return <Box aria-label={gettext('Bitemporal document results')}
    sx={{overflow: 'auto', mt: 1, flex: 1}}>
    {records.map((record, index) => <Box key={index}
      sx={{p: 1, mb: 1, border: 1, borderColor: 'divider'}}>
      <Box sx={{display: 'flex', gap: 2, flexWrap: 'wrap', mb: 1}}>
        <Box component="strong">{String(record?._id ?? gettext('Document'))}</Box>
        {temporalNames.filter((name) => record?.[name] != null).map((name) =>
          <Box component="small" key={name}>
            {name}: {resultCell(record[name])}
          </Box>)}
      </Box>
      <Box component="pre" sx={{whiteSpace: 'pre-wrap', mb: 0}}>
        {JSON.stringify(record, null, 2)}
      </Box>
    </Box>)}
    {records.length === 0 && <Box>
      {gettext('Query completed without bitemporal documents.')}
    </Box>}
  </Box>;
}

BitemporalDocumentView.propTypes = {rendered: PropTypes.object};

function graphEntities(records) {
  const nodes = new Map();
  const relationships = new Map();
  const visit = (value) => {
    if (Array.isArray(value)) {
      value.forEach(visit);
    } else if (value && typeof value === 'object') {
      if (value.kind === 'node' && value.element_id) {
        nodes.set(value.element_id, value);
      } else if (value.kind === 'relationship' && value.element_id) {
        relationships.set(value.element_id, value);
      } else if (value.kind === 'path') {
        visit(value.nodes); visit(value.relationships);
      } else {
        Object.values(value).forEach(visit);
      }
    }
  };
  visit(records);
  return {nodes: [...nodes.values()], relationships: [...relationships.values()]};
}

function GraphView({rendered, records: suppliedRecords, nativePage=false}) {
  const records = suppliedRecords || rendered?.view_model?.records || [];
  const graph = useMemo(() => graphEntities(records), [records]);
  const positions = useMemo(() => new Map(graph.nodes.map((node, index) => {
    const angle = (2 * Math.PI * index) / Math.max(graph.nodes.length, 1);
    return [node.element_id, {
      x: 300 + 220 * Math.cos(angle), y: 220 + 160 * Math.sin(angle),
    }];
  })), [graph.nodes]);
  return <Box aria-label={gettext('Graph results')} sx={{mt: 1, overflow: 'auto'}}>
    <Box component="svg" viewBox="0 0 600 440" role="img"
      aria-label={gettext('Neo4j graph visualization')}
      sx={{width: '100%', minWidth: 500, maxHeight: 440, bgcolor: 'background.default'}}>
      {graph.relationships.map((relationship) => {
        const start = positions.get(relationship.start_node_element_id);
        const end = positions.get(relationship.end_node_element_id);
        if (!start || !end) return null;
        return <g key={relationship.element_id}>
          <line x1={start.x} y1={start.y} x2={end.x} y2={end.y}
            stroke="currentColor" strokeWidth="2" />
          <text x={(start.x + end.x) / 2} y={(start.y + end.y) / 2 - 5}
            textAnchor="middle" fontSize="11">{relationship.type}</text>
        </g>;
      })}
      {graph.nodes.map((node) => {
        const point = positions.get(node.element_id);
        const label = node.labels?.join(':') || node.element_id;
        return <g key={node.element_id}>
          <circle cx={point.x} cy={point.y} r="34" fill="#4c9bd6"
            stroke="currentColor" />
          <text x={point.x} y={point.y + 4} textAnchor="middle"
            fontSize="11" fill="white">{label.slice(0, 18)}</text>
        </g>;
      })}
    </Box>
    <ProviderDataGrid paginate={!nativePage} columns={[
      {key: 'element_id', name: gettext('Element')},
      {key: 'entity_type', name: gettext('Type')},
      {key: 'properties', name: gettext('Properties'), cell_type: 'json'},
    ]} rows={[...graph.nodes, ...graph.relationships].map((item) => ({
      element_id: item.element_id,
      entity_type: item.kind === 'node' ? item.labels?.join(':') : item.type,
      properties: item.properties || {},
    }))} contract={{
      grid_id: `${rendered?.descriptor?.grid?.grid_id || 'provider/graph'}/entities`,
      selection_mode: 'row', read_only: true,
    }} ariaLabel={gettext('Graph entity property grid')} />
    {graph.nodes.length === 0 && <Box>
      {gettext('Query completed without graph entities.')}
    </Box>}
  </Box>;
}

GraphView.propTypes = {
  nativePage: PropTypes.bool,
  rendered: PropTypes.object,
  records: PropTypes.array,
};

function ResultView({rendered}) {
  if (rendered?.descriptor?.result_kind === 'plan' ||
    rendered?.component_reference === 'cdeadmin/results/PlanView') {
    return <QueryPlanView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/CubePivotView') {
    return <CubePivotView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/KeyValueView') {
    return <KeyValueView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/WideColumnView') {
    return <WideColumnView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/ColumnarView') {
    return <ColumnarView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/TimeSeriesView') {
    return <TimeSeriesView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/VectorView') {
    return <VectorView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/SearchView') {
    return <SearchView rendered={rendered} />;
  }
  if (rendered?.component_reference === 'cdeadmin/results/GraphView') {
    return <GraphView rendered={rendered} />;
  }
  if (rendered?.component_reference ===
    'cdeadmin/results/BitemporalDocumentView') {
    return <BitemporalDocumentView rendered={rendered} />;
  }
  if (Array.isArray(rendered?.view_model?.records)) {
    return <DocumentTreeView rendered={rendered} />;
  }
  return <ResultTable rendered={rendered} />;
}

ResultView.propTypes = {rendered: PropTypes.object};

export function ResultControls({rendered, history, post, onRendered, setError,
  setBusy, onProviderContinuation, allowedFormats, deliveryProfiles=[], bufferRows}) {
  const [comparison, setComparison] = useState(null);
  const [visited, setVisited] = useState([]);
  const [position, setPosition] = useState(0);
  const [pending, setPending] = useState(false);
  const pageCursors = useRef(new Map());
  useEffect(() => {
    const id = rendered?.descriptor?.result_id;
    if (!id) return;
    const offset = rendered.page?.offset || 0;
    const key = `${id}:${offset}`;
    const found = visited.findIndex(page => page.key === key);
    if (found >= 0) {setPosition(found); return;}
    setPosition(visited.length);
    setVisited([...visited, {key, resultId: id, cursor: pageCursors.current.get(key) || null,
      pageSize: rendered.page?.page_size || bufferRows || 500,
      next: rendered.page?.next_cursor,
      continuation: rendered.descriptor?.provider_continuation || rendered.page?.provider_continuation}]);
  }, [rendered]);

  const [deliveryProfileId, setDeliveryProfileId] = useState(
    deliveryProfiles[0]?.profile_id || '');
  const [deliveryTarget, setDeliveryTarget] = useState('');
  const [deliveryFormat, setDeliveryFormat] = useState('');
  const [deliveryOccurrence, setDeliveryOccurrence] = useState(null);
  const resultId = rendered?.descriptor?.result_id;
  const exportFormats = (rendered?.descriptor?.export_formats || []).filter(
    (format) => !allowedFormats || allowedFormats.includes(format));
  const deliveryProfile = deliveryProfiles.find(
    (item) => item.profile_id === deliveryProfileId);
  const deliverableFormats = exportFormats.filter((format) =>
    deliveryProfile?.allowed_formats?.includes(format));
  const selectedDeliveryFormat = deliverableFormats.includes(deliveryFormat) ?
    deliveryFormat : (deliverableFormats[0] || '');
  const previous = [...history].reverse().find((item) =>
    item.descriptor?.result_id !== resultId);
  const perform = async (callback) => {
    setPending(true); setBusy(true);
    setError(null);
    try {
      await callback();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setPending(false); setBusy(false);
    }
  };
  const revisit = index => {
    const page = visited[index];
    if (!page || pending) return;
    return perform(async () => onRendered(await post({action: 'result_page', request: {
      result_id: page.resultId, cursor: page.cursor, page_size: page.pageSize,
    }})));
  };
  if (!resultId) return null;
  return <Box sx={{mt: 1}}>
    <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}
      aria-label={gettext('Result actions')}>
      <GridNavigation page={position} pages={visited.length} busy={pending}
        nextLabel={gettext('Next result page')}
        endKnown={visited.length > 0 && !visited.at(-1).next && !visited.at(-1).continuation}
        canNext={position < visited.length - 1 || Boolean(rendered.page?.next_cursor) ||
          Boolean((rendered.descriptor?.provider_continuation || rendered.page?.provider_continuation) && onProviderContinuation)}
        onFirst={() => revisit(0)} onPrevious={() => revisit(position - 1)}
        onLast={() => revisit(visited.length - 1)}
        onNext={() => position < visited.length - 1 ? revisit(position + 1) : perform(async () => {
          if (rendered.page?.next_cursor) {
            const cursor = rendered.page.next_cursor;
            const next = await post({action: 'result_page', request: {
              result_id: resultId, cursor, page_size: Math.min(bufferRows || 500, rendered.descriptor?.limits?.max_page_size || rendered.page.page_size || 500),
            }});
            pageCursors.current.set(`${next.descriptor?.result_id}:${next.page?.offset || 0}`, cursor);
            onRendered(next);
          } else if (onProviderContinuation) await onProviderContinuation();
        })} />
      {exportFormats.map((format) =>
        <Button key={format} onClick={() => perform(async () => downloadBase64(
          await post({action: 'result_export', request: {
            result_id: resultId, format,
          }})
        ))}>{gettext('Export')} {format.toUpperCase()}</Button>)}
      <Button disabled={!previous} onClick={() => perform(async () =>
        setComparison(await post({action: 'result_compare', request: {
          left_result_id: previous.descriptor.result_id,
          right_result_id: resultId,
        }})))}>{gettext('Compare with previous result')}</Button>
    </Box>
    {deliveryProfiles.length > 0 && <Box sx={{display: 'grid', mt: 1,
      gridTemplateColumns: '1fr 1fr 2fr auto', gap: 1}}
    aria-label={gettext('Authenticated report delivery')}>
      <TextField select label={gettext('Delivery profile')}
        value={deliveryProfileId} onChange={(event) => {
          setDeliveryProfileId(event.target.value);
          setDeliveryFormat('');
          setDeliveryOccurrence(null);
        }}>
        {deliveryProfiles.map((profile) => <MenuItem
          key={profile.profile_id} value={profile.profile_id}>
          {profile.label} ({profile.kind.toUpperCase()})
        </MenuItem>)}
      </TextField>
      <TextField select label={gettext('Delivery format')}
        value={selectedDeliveryFormat} onChange={(event) =>
          setDeliveryFormat(event.target.value)}>
        {deliverableFormats.map((format) => <MenuItem key={format}
          value={format}>{format.toUpperCase()}</MenuItem>)}
      </TextField>
      <TextField value={deliveryTarget} onChange={(event) =>
        setDeliveryTarget(event.target.value)} label={deliveryProfile?.kind ===
        'smtp' ? gettext('Recipients (comma separated)') :
        gettext('Object filename')} />
      <Button disabled={!deliveryProfile || !selectedDeliveryFormat ||
        !deliveryTarget.trim()} onClick={() => perform(async () => {
        const target = deliveryProfile.kind === 'smtp' ? {
          recipients: deliveryTarget.split(',').map((item) => item.trim())
            .filter(Boolean),
        } : {object_name: deliveryTarget.trim()};
        setDeliveryOccurrence(await post({action: 'result_delivery',
          request: {
            request_key: deliveryRequestId(), result_id: resultId,
            format: selectedDeliveryFormat,
            profile_id: deliveryProfile.profile_id, target,
          }}));
      })}>{gettext('Deliver')}</Button>
    </Box>}
    {deliveryOccurrence && <Alert sx={{mt: 1}} severity={
      deliveryOccurrence.state === 'delivered' ? 'success' : 'warning'}>
      {gettext('Delivery state')}: {deliveryOccurrence.state}. {
        gettext('Automatic retry is disabled.')}
    </Alert>}
    {comparison && <Box component="pre"
      aria-label={gettext('Result comparison')}
      sx={{p: 1, mt: 1, overflow: 'auto', maxHeight: 260,
        bgcolor: 'background.default', whiteSpace: 'pre-wrap'}}>
      {JSON.stringify(comparison, null, 2)}
    </Box>}
  </Box>;
}

ResultControls.propTypes = {
  bufferRows: PropTypes.number,
  rendered: PropTypes.object,
  history: PropTypes.array.isRequired,
  post: PropTypes.func.isRequired,
  onRendered: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  setBusy: PropTypes.func.isRequired,
  onProviderContinuation: PropTypes.func,
  allowedFormats: PropTypes.array,
  deliveryProfiles: PropTypes.array,
};

function DocumentDataGrid({catalog, resources, post, setError,
  initialResource}) {
  const collections = (resources || []).filter(
    (item) => item.resource_kind === 'collection'
  );
  const documentDescriptor = (catalog?.objects || []).find(
    (item) => item.resource_kind === 'document'
  );
  const operations = documentDescriptor?.operations || [];
  const admitted = (operationId) => operations.some(
    (item) => item.operation_id === operationId && item.execution_available
  );
  const [targetId, setTargetId] = useState(() =>
    preferredResourceId(collections, initialResource) ||
      collections[0]?.resource_id || '');
  const paging = useNativeRowPages(post);
  const page = paging.page;
  const [editMode, setEditMode] = useState(false);
  const [editIndex, setEditIndex] = useState(0);
  const [edits, setEdits] = useState({});
  const [newDocument, setNewDocument] = useState('{}');
  const [deleteCandidate, setDeleteCandidate] = useState(null);
  const [filterSource, setFilterSource] = useState('{}');
  const [projectionSource, setProjectionSource] = useState('{}');
  const [sortSource, setSortSource] = useState('[]');
  const [unsetPaths, setUnsetPaths] = useState('');
  const [diff, setDiff] = useState(null);
  const [working, setWorking] = useState(false);
  const hasInsertDraft = newDocument !== '{}';
  const hasDrafts = Object.keys(edits).length > 0 || hasInsertDraft;
  useModalCloseGuard(() => !working && !hasDrafts);
  const target = collections.find((item) => item.resource_id === targetId);

  useEffect(() => {
    const preferredId = preferredResourceId(collections, initialResource);
    if (preferredId && preferredId !== targetId) {
      setTargetId(preferredId);
      paging.reset();
      return;
    }
    if (!collections.some((item) => item.resource_id === targetId)) {
      setTargetId(collections[0]?.resource_id || '');
      paging.reset();
    }
  }, [collections, initialResource, targetId]);

  const load = async (continuation=null) => {
    if (!target) return;
    setWorking(true);
    setError(null);
    try {
      await paging.read({target_resource: target, continuation,
        filter: JSON.parse(filterSource || '{}'), projection: JSON.parse(projectionSource || '{}'),
        sort: JSON.parse(sortSource || '[]')});
      setEdits({}); setNewDocument('{}');
      setDeleteCandidate(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const mutate = async (operationId, draft, confirmed=false) => {
    const request = {
      resource_kind: 'document', operation_id: operationId,
      target_resource: target, draft,
    };
    const validation = await post({
      action: 'visual_admin_validate', request,
    });
    if (!validation.valid) {
      throw new Error(validation.errors.map((item) => item.message).join(' '));
    }
    const plan = await post({action: 'visual_admin_plan', request});
    if (plan.state !== 'ready' || !plan.execution_available) {
      throw new Error(
        plan.blockers?.join(', ') || gettext('The document plan is blocked.')
      );
    }
    await post({
      action: 'visual_admin_apply',
      request: {
        plan_id: plan.plan_id, plan_digest: plan.plan_digest, confirmed,
      },
    });
  };

  const saveDocument = async (document, index) => {
    setWorking(true);
    setError(null);
    try {
      const replacement = JSON.parse(
        edits[index] ?? JSON.stringify(document, null, 2)
      );
      const selector = {_id: document._id};
      if (replacement._id !== undefined &&
          JSON.stringify(replacement._id) !== JSON.stringify(document._id)) {
        throw new Error(gettext('MongoDB _id is immutable.'));
      }
      delete replacement._id;
      const unset = unsetPaths.split(',').map((item) => item.trim())
        .filter(Boolean).reduce((value, path) => ({...value, [path]: ''}), {});
      const changes = Object.keys(unset).length ? {
        $set: replacement, $unset: unset,
      } : replacement;
      const before = JSON.stringify(document, null, 2).split('\n');
      const after = JSON.stringify({...replacement, _id: document._id}, null, 2).split('\n');
      setDiff({before, after, unset: Object.keys(unset)});
      await mutate('update', {selector, changes});
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const insertDocument = async () => {
    setWorking(true);
    setError(null);
    try {
      await mutate('insert', {
        values: JSON.parse(newDocument), options: {},
      });
      setNewDocument('{}');
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const deleteDocument = async (document, index) => {
    if (deleteCandidate !== index) {
      setDeleteCandidate(index);
      return;
    }
    setWorking(true);
    setError(null);
    try {
      await mutate('delete', {
        selector: {_id: document._id}, confirmation: 'delete-document',
      }, true);
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    {paging.controls(load, working || hasDrafts)}
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, my: 1}}>
      <TextField select size="small" label={gettext('Data mode')} value={editMode ? 'edit' : 'view'}
        disabled={working || hasDrafts || !page} onChange={event => setEditMode(event.target.value === 'edit')}>
        <MenuItem value="view">{gettext('View')}</MenuItem><MenuItem value="edit" disabled={!admitted('insert') && !admitted('update') && !admitted('delete')}>{gettext('Edit')}</MenuItem>
      </TextField>
      {editMode && (page?.documents || []).length > 0 && <TextField select size="small" label={gettext('Record to edit')} value={Math.min(editIndex, (page?.documents || []).length - 1)}
        disabled={working || hasDrafts} onChange={event => setEditIndex(Number(event.target.value))}>
        {(page?.documents || []).map((_, index) => <MenuItem key={index} value={index}>{index + 1}</MenuItem>)}
      </TextField>}
      {hasDrafts && <Button disabled={working} onClick={() => {setEdits({}); setNewDocument('{}');}}>{gettext('Discard unsubmitted edits')}</Button>}
    </Box>
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
      <TextField select sx={{minWidth: 260}} label={gettext('Collection')}
        value={targetId} disabled={working || hasDrafts} onChange={(event) => {
          setTargetId(event.target.value); paging.reset();
        }}>
        {collections.map((item) => <MenuItem key={item.resource_id}
          value={item.resource_id}>{(item.display_path || [item.display_name]).join('.')}</MenuItem>)}
      </TextField>
      <Button variant="contained" disabled={working || hasDrafts || !target}
        onClick={() => load()}>{gettext('Load documents')}</Button>
      {working && <CircularProgress size={24} />}
    </Box>
    <Box sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 240px), 1fr))', gap: 1, mt: 2}}>
      <StructuredField multiline minRows={2} label={gettext('Filter builder')}
        value={filterSource} onChange={(event) => setFilterSource(event.target.value)} />
      <TextField multiline minRows={2} label={gettext('Projection builder')}
        value={projectionSource} onChange={(event) => setProjectionSource(event.target.value)} />
      <TextField multiline minRows={2} label={gettext('Sort builder')}
        value={sortSource} onChange={(event) => setSortSource(event.target.value)} />
    </Box>
    <TextField fullWidth sx={{mt: 1}} label={gettext('Unset nested paths (comma separated)')}
      value={unsetPaths} onChange={(event) => setUnsetPaths(event.target.value)}
      helperText={gettext('Uses MongoDB $unset and never permits _id.')} />
    {collections.length === 0 && <Alert severity="info" sx={{mt: 2}}>
      {gettext('No discovered collection is available.')}
    </Alert>}
    {page && !editMode && <ProviderDataGrid rows={page.documents || []} paginate={false} ariaLabel={gettext('Native documents')} />}
    {editMode && page?.documents?.map((document, index) => index === Math.min(editIndex, page.documents.length - 1) && <Box key={index}
      sx={{mt: 2, display: 'flex', gap: 1, alignItems: 'flex-start'}}>
      <TextField fullWidth multiline minRows={4} maxRows={14}
        inputProps={{'aria-label': gettext('Document JSON')}}
        value={edits[index] ?? JSON.stringify(document, null, 2)}
        disabled={working || hasInsertDraft}
        onChange={(event) => setEdits((current) => ({
          ...current, [index]: event.target.value,
        }))} />
      <Box sx={{display: 'flex', flexDirection: 'column', gap: 1}}>
        <Button disabled={working || hasInsertDraft || !admitted('update')}
          onClick={() => saveDocument(document, index)}>{gettext('Save')}</Button>
        <Button color="warning" disabled={working || hasDrafts || !admitted('delete')}
          onClick={() => deleteDocument(document, index)}>
          {deleteCandidate === index ? gettext('Confirm delete') : gettext('Delete')}
        </Button>
      </Box>
    </Box>)}
    {page?.schema_sample && <Box sx={{mt: 2}}>
      <Box>{gettext('Schema sample')}: {page.schema_sample.sample_size}</Box>
      <Box component="table" sx={{width: '100%'}}><thead><tr>
        <th align="left">{gettext('Path')}</th><th>{gettext('Types')}</th>
        <th>{gettext('Present')}</th><th>{gettext('Missing')}</th>
      </tr></thead><tbody>{page.schema_sample.fields.map((field) => <tr key={field.path}>
        <td>{field.path}</td><td>{field.types.join(', ')}</td>
        <td>{field.present_count}</td><td>{field.missing_count}</td>
      </tr>)}</tbody></Box>
    </Box>}
    {diff && <Box component="pre" aria-label={gettext('Nested document diff')}
      sx={{mt: 2, maxHeight: 220, overflow: 'auto'}}>{JSON.stringify(diff, null, 2)}</Box>}
    {editMode && page && admitted('insert') && <Box sx={{mt: 2, display: 'flex', gap: 1}}>
      <StructuredField fullWidth multiline minRows={4}
        label={gettext('New document')} value={newDocument}
        disabled={working || Object.keys(edits).length > 0}
        onChange={(event) => setNewDocument(event.target.value)} />
      <Button disabled={working || Object.keys(edits).length > 0 || !newDocument.trim()}
        onClick={insertDocument}>{gettext('Insert document')}</Button>
    </Box>}
  </Box>;
}

DocumentDataGrid.propTypes = {
  catalog: PropTypes.object,
  resources: PropTypes.array,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  initialResource: PropTypes.object,
};

function GraphDataStudio({catalog, resources, post, setError,
  initialResource}) {
  const graphs = (resources || []).filter((item) => item.resource_kind === 'graph');
  const nodeDescriptor = (catalog?.objects || []).find(
    (item) => item.resource_kind === 'node'
  );
  const relationshipDescriptor = (catalog?.objects || []).find(
    (item) => item.resource_kind === 'relationship'
  );
  const admitted = (descriptor, operationId) => (descriptor?.operations || []).some(
    (item) => item.operation_id === operationId && item.execution_available
  );
  const [targetId, setTargetId] = useState(() =>
    preferredResourceId(graphs, initialResource) || graphs[0]?.resource_id || '');
  const paging = useNativeRowPages(post);
  const page = paging.page;
  const [editMode, setEditMode] = useState(false);
  const [editIndex, setEditIndex] = useState(0);
  const [labels, setLabels] = useState('Node');
  const [properties, setProperties] = useState('{}');
  const [edits, setEdits] = useState({});
  const [relationshipType, setRelationshipType] = useState('RELATED_TO');
  const [relationshipStart, setRelationshipStart] = useState('');
  const [relationshipEnd, setRelationshipEnd] = useState('');
  const [relationshipProperties, setRelationshipProperties] = useState('{}');
  const [deleteCandidate, setDeleteCandidate] = useState(null);
  const [working, setWorking] = useState(false);
  const hasInsertDraft = labels !== 'Node' || properties !== '{}' || relationshipType !== 'RELATED_TO' || Boolean(relationshipStart || relationshipEnd) || relationshipProperties !== '{}';
  const hasDrafts = Object.keys(edits).length > 0 || hasInsertDraft;
  useModalCloseGuard(() => !working && !hasDrafts);
  const target = graphs.find((item) => item.resource_id === targetId);

  useEffect(() => {
    const preferredId = preferredResourceId(graphs, initialResource);
    if (preferredId && preferredId !== targetId) {
      setTargetId(preferredId);
      paging.reset();
      return;
    }
    if (!graphs.some((item) => item.resource_id === targetId)) {
      setTargetId(graphs[0]?.resource_id || '');
      paging.reset();
    }
  }, [graphs, initialResource, targetId]);

  const load = async (continuation=null) => {
    if (!target) return;
    setWorking(true); setError(null);
    try {
      await paging.read({target_resource: target, filter: {}, continuation});
      setEdits({});
      setDeleteCandidate(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const mutate = async (resourceKind, operationId, targetResource, draft,
    confirmed=false) => {
    const request = {resource_kind: resourceKind, operation_id: operationId,
      target_resource: targetResource, draft};
    const validation = await post({action: 'visual_admin_validate', request});
    if (!validation.valid) {
      throw new Error(validation.errors.map((item) => item.message).join(' '));
    }
    const plan = await post({action: 'visual_admin_plan', request});
    if (plan.state !== 'ready' || !plan.execution_available) {
      throw new Error(plan.blockers?.join(', ') || gettext('The graph plan is blocked.'));
    }
    return post({action: 'visual_admin_apply', request: {
      plan_id: plan.plan_id, plan_digest: plan.plan_digest, confirmed,
    }});
  };

  const insertNode = async () => {
    setWorking(true); setError(null);
    try {
      await mutate('node', 'insert', target, {values: {
        labels: labels.split(',').map((item) => item.trim()).filter(Boolean),
        properties: JSON.parse(properties || '{}'),
      }, options: {}});
      setLabels('Node'); setProperties('{}');
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const entityTarget = (resourceKind, entity) => {
    const native = {element_id: entity.element_id};
    return {
      resource_kind: resourceKind,
      resource_id: `neo4j:${resourceKind}:${entity.element_id}`,
      extensions: {neo4j: {native}}, display_name: entity.element_id,
    };
  };

  const saveEntity = async (resourceKind, entity) => {
    setWorking(true); setError(null);
    try {
      const source = edits[`${resourceKind}:${entity.element_id}`] ??
        JSON.stringify(entity.properties || {}, null, 2);
      await mutate(resourceKind, 'update', entityTarget(resourceKind, entity), {
        changes: {properties: JSON.parse(source)},
      });
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const deleteEntity = async (resourceKind, entity) => {
    const candidate = `${resourceKind}:${entity.element_id}`;
    if (deleteCandidate !== candidate) {
      setDeleteCandidate(candidate);
      return;
    }
    setWorking(true); setError(null);
    try {
      await mutate(
        resourceKind, 'delete', entityTarget(resourceKind, entity),
        resourceKind === 'node' ? {selector: {detach: true}} : {}, true
      );
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const insertRelationship = async () => {
    setWorking(true); setError(null);
    try {
      await mutate('relationship', 'insert', target, {values: {
        type: relationshipType,
        start_node_element_id: relationshipStart,
        end_node_element_id: relationshipEnd,
        properties: JSON.parse(relationshipProperties || '{}'),
      }, options: {}});
      setRelationshipType('RELATED_TO'); setRelationshipStart(''); setRelationshipEnd(''); setRelationshipProperties('{}');
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const entities = graphEntities(page?.records || []);
  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    {paging.controls(load, working || hasDrafts)}
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, my: 1}}>
      <TextField select size="small" label={gettext('Data mode')} value={editMode ? 'edit' : 'view'}
        disabled={working || hasDrafts || !page} onChange={event => setEditMode(event.target.value === 'edit')}>
        <MenuItem value="view">{gettext('View')}</MenuItem><MenuItem value="edit" disabled={![nodeDescriptor, relationshipDescriptor].some(descriptor => ['insert', 'update', 'delete'].some(operation => admitted(descriptor, operation)))}>{gettext('Edit')}</MenuItem>
      </TextField>
      {editMode && [...entities.nodes, ...entities.relationships].length > 0 && <TextField select size="small" label={gettext('Record to edit')} value={Math.min(editIndex, [...entities.nodes, ...entities.relationships].length - 1)}
        disabled={working || hasDrafts} onChange={event => setEditIndex(Number(event.target.value))}>
        {[...entities.nodes, ...entities.relationships].map((_, index) => <MenuItem key={index} value={index}>{index + 1}</MenuItem>)}
      </TextField>}
      {hasDrafts && <Button disabled={working} onClick={() => {setEdits({}); setLabels('Node'); setProperties('{}'); setRelationshipType('RELATED_TO'); setRelationshipStart(''); setRelationshipEnd(''); setRelationshipProperties('{}');}}>{gettext('Discard unsubmitted edits')}</Button>}
    </Box>
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
      <TextField select sx={{minWidth: 260}} label={gettext('Graph database')}
        value={targetId} disabled={working || hasDrafts} onChange={(event) => setTargetId(event.target.value)}>
        {graphs.map((item) => <MenuItem key={item.resource_id}
          value={item.resource_id}>{item.display_name}</MenuItem>)}
      </TextField>
      <Button variant="contained" disabled={working || hasDrafts || !target}
        onClick={() => load()}>{gettext('Load graph')}</Button>
      {working && <CircularProgress size={24} />}
    </Box>
    {page && <GraphView records={page.records || []} nativePage />}
    {editMode && <>
      {entities.nodes.map((node, index) => index === Math.min(editIndex, entities.nodes.length + entities.relationships.length - 1) && <Box key={node.element_id}
        sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 24rem))', gap: 1,
          alignItems: 'center', mt: 1}}>
        <Box>{node.labels?.join(':')} — {node.element_id}</Box>
        <TextField multiline minRows={2} label={gettext('Node properties')} disabled={working || hasInsertDraft}
          value={edits[`node:${node.element_id}`] ??
          JSON.stringify(node.properties || {}, null, 2)}
          onChange={(event) => setEdits((current) => ({...current,
            [`node:${node.element_id}`]: event.target.value}))} />
        <Button disabled={working || hasInsertDraft || !admitted(nodeDescriptor, 'update')}
          onClick={() => saveEntity('node', node)}>{gettext('Save')}</Button>
        <Button color="warning"
          disabled={working || hasDrafts || !admitted(nodeDescriptor, 'delete')}
          onClick={() => deleteEntity('node', node)}>{deleteCandidate ===
          `node:${node.element_id}` ? gettext('Confirm delete node') :
            gettext('Delete node')}</Button>
      </Box>)}
      <Box sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 24rem))', gap: 1, mt: 2}}>
        <TextField label={gettext('Labels (comma separated)')} disabled={working || Object.keys(edits).length > 0} value={labels}
          onChange={(event) => setLabels(event.target.value)} />
        <StructuredField multiline minRows={3} label={gettext('Node properties')} disabled={working || Object.keys(edits).length > 0}
          value={properties} onChange={(event) => setProperties(event.target.value)} />
        <Button disabled={working || Object.keys(edits).length > 0 || !target || !admitted(nodeDescriptor, 'insert')}
          onClick={insertNode}>{gettext('Create node')}</Button>
      </Box>
      {entities.relationships.map((relationship, index) => index + entities.nodes.length === Math.min(editIndex, entities.nodes.length + entities.relationships.length - 1) && <Box
        key={relationship.element_id}
        sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 24rem))', gap: 1,
          alignItems: 'center', mt: 1}}>
        <Box>{relationship.type} — {relationship.element_id}</Box>
        <TextField multiline minRows={2} label={gettext('Relationship properties')} disabled={working || hasInsertDraft}
          value={edits[`relationship:${relationship.element_id}`] ??
          JSON.stringify(relationship.properties || {}, null, 2)}
          onChange={(event) => setEdits((current) => ({...current,
            [`relationship:${relationship.element_id}`]: event.target.value}))} />
        <Button disabled={working || hasInsertDraft || !admitted(relationshipDescriptor, 'update')}
          onClick={() => saveEntity('relationship', relationship)}>{gettext('Save')}</Button>
        <Button color="warning"
          disabled={working || hasDrafts || !admitted(relationshipDescriptor, 'delete')}
          onClick={() => deleteEntity('relationship', relationship)}>
          {deleteCandidate === `relationship:${relationship.element_id}` ?
            gettext('Confirm delete relationship') :
            gettext('Delete relationship')}</Button>
      </Box>)}
      <Box sx={{display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 24rem))',
        gap: 1, mt: 2}}>
        <TextField label={gettext('Relationship type')} disabled={working || Object.keys(edits).length > 0} value={relationshipType}
          onChange={(event) => setRelationshipType(event.target.value)} />
        <TextField select label={gettext('Start node')} disabled={working || Object.keys(edits).length > 0} value={relationshipStart}
          onChange={(event) => setRelationshipStart(event.target.value)}>
          {entities.nodes.map((node) => <MenuItem key={node.element_id}
            value={node.element_id}>{node.element_id}</MenuItem>)}
        </TextField>
        <TextField select label={gettext('End node')} disabled={working || Object.keys(edits).length > 0} value={relationshipEnd}
          onChange={(event) => setRelationshipEnd(event.target.value)}>
          {entities.nodes.map((node) => <MenuItem key={node.element_id}
            value={node.element_id}>{node.element_id}</MenuItem>)}
        </TextField>
        <StructuredField multiline minRows={3} label={gettext('Relationship properties')} disabled={working || Object.keys(edits).length > 0}
          value={relationshipProperties}
          onChange={(event) => setRelationshipProperties(event.target.value)} />
        <Button disabled={working || Object.keys(edits).length > 0 || !target || !relationshipStart ||
        !relationshipEnd || !admitted(relationshipDescriptor, 'insert')}
        onClick={insertRelationship}>{gettext('Create relationship')}</Button>
      </Box>
    </>}
    {graphs.length === 0 && <Alert severity="info" sx={{mt: 2}}>
      {gettext('No discovered graph database is available.')}
    </Alert>}

  </Box>;
}

GraphDataStudio.propTypes = {
  catalog: PropTypes.object,
  resources: PropTypes.array,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  initialResource: PropTypes.object,
};

function ChangeStreamViewer({resources, languageProfile, post, setError,
  initialResource}) {
  const collections = (resources || []).filter(
    (item) => item.resource_kind === 'collection'
  );
  const [targetId, setTargetId] = useState(() =>
    preferredResourceId(collections, initialResource) ||
      collections[0]?.resource_id || '');
  const [pipeline, setPipeline] = useState('[]');
  const [resumeToken, setResumeToken] = useState('');
  const [sessionId, setSessionId] = useState(null);
  const [occurrenceId, setOccurrenceId] = useState(null);
  const [events, setEvents] = useState([]);
  const [working, setWorking] = useState(false);
  const target = collections.find((item) => item.resource_id === targetId);

  useEffect(() => {
    const preferredId = preferredResourceId(collections, initialResource);
    if (preferredId && preferredId !== targetId && !occurrenceId) {
      setTargetId(preferredId);
      setEvents([]);
      setResumeToken('');
      return;
    }
    if (!collections.some((item) => item.resource_id === targetId) &&
        !occurrenceId) {
      setTargetId(collections[0]?.resource_id || '');
    }
  }, [collections, initialResource, occurrenceId, targetId]);

  const poll = async (id=occurrenceId) => {
    if (!id) return;
    setWorking(true);
    try {
      const response = await post({action: 'poll', occurrence_id: id});
      const records = response.rendered_result?.view_model?.records || [];
      setEvents((current) => [...current, ...records]);
      const token = response.occurrence?.result?.extensions?.mongodb?.payload?.resume_token;
      if (token) setResumeToken(JSON.stringify(token));
      if (response.occurrence?.operation?.terminal) setOccurrenceId(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const start = async () => {
    if (!target) return;
    setWorking(true);
    setError(null);
    try {
      let activeSession = sessionId;
      if (!activeSession) {
        const opened = await post({
          action: 'open_session', language_profile: languageProfile,
        });
        activeSession = opened.session_id;
        setSessionId(activeSession);
      }
      const native = target.extensions?.mongodb?.native || {};
      const request = {
        operation: 'watch', database: native.database,
        collection: native.collection, pipeline: JSON.parse(pipeline || '[]'),
        batch_size: 100, max_documents: 100000,
      };
      if (resumeToken.trim()) request.resume_after = JSON.parse(resumeToken);
      const occurrence = await post({
        action: 'execute', session_id: activeSession,
        source: JSON.stringify(request),
      });
      setOccurrenceId(occurrence.occurrence_id);
      setEvents([]);
      await poll(occurrence.occurrence_id);
    } catch (requestError) {
      setError(errorMessage(requestError));
      setWorking(false);
    }
  };

  const cancel = async () => {
    if (!occurrenceId) return;
    setWorking(true);
    try {
      await post({action: 'cancel', occurrence_id: occurrenceId});
      setOccurrenceId(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
      <TextField select sx={{minWidth: 280}} label={gettext('Collection')}
        value={targetId} onChange={(event) => setTargetId(event.target.value)}>
        {collections.map((item) => <MenuItem key={item.resource_id}
          value={item.resource_id}>{(item.display_path || []).join('.')}</MenuItem>)}
      </TextField>
      <Button variant="contained" disabled={working || !target || Boolean(occurrenceId)}
        onClick={start}>{gettext('Open change stream')}</Button>
      <Button disabled={working || !occurrenceId} onClick={() => poll()}>
        {gettext('Poll next batch')}
      </Button>
      <Button disabled={working || !occurrenceId} onClick={cancel}>
        {gettext('Cancel stream')}</Button>
      {working && <CircularProgress size={24} />}
    </Box>
    <TextField fullWidth multiline minRows={3} sx={{mt: 2}}
      label={gettext('Change-stream pipeline')} value={pipeline}
      onChange={(event) => setPipeline(event.target.value)} />
    <TextField fullWidth multiline minRows={2} sx={{mt: 2}}
      label={gettext('Resume token (canonical Extended JSON)')}
      value={resumeToken} onChange={(event) => setResumeToken(event.target.value)} />
    <Box aria-label={gettext('Change stream events')} sx={{mt: 2}}>
      {events.map((event, index) => <Box component="pre" key={index}
        sx={{p: 1, bgcolor: 'background.default'}}>{JSON.stringify(event, null, 2)}</Box>)}
    </Box>
  </Box>;
}

ChangeStreamViewer.propTypes = {
  resources: PropTypes.array,
  languageProfile: PropTypes.string,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  initialResource: PropTypes.object,
};

function OperationHistory({post, setError}) {
  const [operations, setOperations] = useState([]);
  const [working, setWorking] = useState(false);

  const load = useCallback(async () => {
    setWorking(true);
    setError(null);
    try {
      const response = await post({
        action: 'visual_admin_operation_list', request: {},
      });
      setOperations(response.items || []);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  }, [post, setError]);

  useEffect(() => { load(); }, [load]);

  const action = async (operationId, suffix) => {
    setWorking(true);
    setError(null);
    try {
      await post({
        action: `visual_admin_operation_${suffix}`,
        request: {operation_id: operationId},
      });
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
      setWorking(false);
    }
  };

  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    <Box sx={{display: 'flex', alignItems: 'center', gap: 1}}>
      <Button variant="contained" disabled={working} onClick={load}>
        {gettext('Refresh operation list')}
      </Button>
      {working && <CircularProgress size={24} />}
    </Box>
    <Alert severity="info" sx={{mt: 2}}>
      {gettext('Operation state, cancellation, and finality are reported by the selected provider. ScratchRobin does not retry mutations automatically.')}
    </Alert>
    {operations.map((operation) => <Box key={operation.operation_id}
      sx={{mt: 2, p: 2, border: 1, borderColor: 'divider'}}>
      <Box component="h3" sx={{m: 0}}>{operation.operation_kind}</Box>
      <Box>{operation.resource_kind} — {operation.stage}</Box>
      {operation.unknown_outcome && <Alert severity="warning" sx={{mt: 1}}>
        {gettext('The provider outcome is unknown. Do not replay this mutation; refresh or validate post-state.')}
      </Alert>}
      {operation.durable_audit && !operation.live_provider_handle_available &&
        <Alert severity="info" sx={{mt: 1}}>
          {gettext('This restart-safe audit record has no live provider handle. It can be reviewed, but provider refresh and cancellation are unavailable.')}
        </Alert>}
      {operation.impact && <Box sx={{mt: 1}}>
        {gettext('Impact')}: {operation.impact.scope || 'resource'} / {
          operation.impact.availability_risk || 'provider assessed'}
      </Box>}
      {(operation.events || []).length > 0 && <Box sx={{mt: 1}}>
        <Box component="strong">{gettext('Provider event timeline')}</Box>
        {(operation.events || []).map((event) => <Box
          key={`${operation.operation_id}-${event.sequence}`}
          sx={{display: 'grid',
            gridTemplateColumns: '4em minmax(12em, 1fr) minmax(12em, auto)',
            gap: 1, fontFamily: 'monospace', fontSize: '0.85em'}}>
          <Box>#{event.sequence}</Box>
          <Box>{event.event_kind}</Box>
          <Box>{event.occurred_at}</Box>
        </Box>)}
      </Box>}
      <Box sx={{display: 'flex', gap: 1, mt: 1}}>
        <Button disabled={working || !operation.live_provider_handle_available}
          onClick={() => action(operation.operation_id, 'refresh')}>
          {gettext('Observe provider state')}
        </Button>
        <Button color="warning" disabled={working ||
          !operation.live_provider_handle_available || !operation.cancellable ||
          operation.cancel_request_dispatched}
        onClick={() => action(operation.operation_id, 'cancel')}>
          {operation.cancel_request_dispatched ? gettext('Cancel requested') :
            gettext('Request cancellation')}
        </Button>
        <Button disabled={working || !operation.live_provider_handle_available}
          onClick={() => action(operation.operation_id, 'post_state')}>
          {gettext('Validate post-state')}
        </Button>
      </Box>
      <Box component="pre" sx={{overflow: 'auto', maxHeight: 220,
        bgcolor: 'background.default', p: 1}}>
        {JSON.stringify(operation, null, 2)}
      </Box>
    </Box>)}
    {!working && operations.length === 0 && <Box sx={{mt: 2}}>
      {gettext('No provider administration operations have been recorded for this endpoint.')}
    </Box>}
  </Box>;
}

OperationHistory.propTypes = {
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
};

const OPERATIONAL_STATE_FIELDS = [
  'health', 'status', 'state', 'role', 'node_role', 'member_role', 'leader',
  'primary', 'region', 'zone', 'locality', 'replication_lag', 'lag',
  'progress', 'phase', 'started_at', 'updated_at', 'size', 'storage_usage',
  'latency', 'connections', 'sessions', 'locks', 'version',
];

function operationalSnapshot(resource) {
  const native = providerNative(resource);
  return Object.fromEntries(OPERATIONAL_STATE_FIELDS.filter((field) =>
    Object.prototype.hasOwnProperty.call(native, field)
  ).map((field) => [field, native[field]]));
}

function TopologyView({workspace, resources}) {
  const kinds = new Set(workspace?.topology?.resource_kinds || []);
  const nodes = (resources || []).filter((item) => kinds.has(
    item.resource_kind
  ));
  if (!workspace?.topology?.available) {
    return <Alert severity="info">
      {gettext('This provider does not declare topology resources.')}
    </Alert>;
  }
  if (!nodes.length) {
    return <Alert severity="info">
      {gettext('No topology resources were discovered. Refresh provider objects to observe current membership and placement.')}
    </Alert>;
  }
  return <Box aria-label={gettext('Provider topology visualization')}
    sx={{display: 'grid',
      gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 1}}>
    {nodes.map((node) => {
      const path = node.authority_path || node.display_path || [];
      const snapshot = operationalSnapshot(node);
      return <Box key={node.resource_id} sx={{border: 1,
        borderColor: 'divider', borderLeftWidth: 4, p: 1}}>
        <Box component="strong">{node.display_name}</Box>
        <Box sx={{fontSize: '0.8em'}}>{node.resource_kind}</Box>
        {path.length > 0 && <Box sx={{fontSize: '0.8em', mt: 0.5,
          overflowWrap: 'anywhere'}}>{path.join(' → ')}</Box>}
        {Object.keys(snapshot).length > 0 && <Box component="pre"
          sx={{m: 0, mt: 1, whiteSpace: 'pre-wrap', fontSize: '0.75em'}}>
          {JSON.stringify(snapshot, null, 2)}
        </Box>}
      </Box>;
    })}
  </Box>;
}

TopologyView.propTypes = {
  workspace: PropTypes.object,
  resources: PropTypes.array,
};

function OperationalWorkspace({workspace, endpoint, catalog, resources,
  resourceGeneration, onRefresh, onMutationApplied, refreshing, post, setError}) {
  const facets = workspace?.facets || [];
  const initialFacet = facets.find((item) =>
    item.catalog_state !== 'unavailable') || facets[0];
  const [facetId, setFacetId] = useState(initialFacet?.facet_id || '');
  const [showHistory, setShowHistory] = useState(false);
  const facet = facets.find((item) => item.facet_id === facetId) ||
    initialFacet;

  useEffect(() => {
    if (!facets.some((item) => item.facet_id === facetId)) {
      setFacetId(initialFacet?.facet_id || '');
    }
  }, [facetId, facets, initialFacet]);

  const resourceKinds = useMemo(
    () => new Set(facet?.resource_kinds || []), [facet]
  );
  const facetResources = useMemo(() => (resources || []).filter((item) =>
    resourceKinds.has(item.resource_kind)), [resourceKinds, resources]);
  const operationKeys = useMemo(() => new Set((facet?.operations || []).map(
    (item) => `${item.resource_kind}:${item.operation_id}`
  )), [facet]);
  const commandCatalog = useMemo(() => {
    if (!catalog || !operationKeys.size) return null;
    const objects = (catalog.objects || []).map((objectItem) => ({
      ...objectItem,
      operations: (objectItem.operations || []).filter((operation) =>
        operationKeys.has(
          `${objectItem.resource_kind}:${operation.operation_id}`
        )),
    })).filter((objectItem) => objectItem.operations.length > 0);
    return objects.length > 0 ? {...catalog, objects} : null;
  }, [catalog, operationKeys]);

  if (!workspace) return <Alert severity="info">
    {gettext('This provider does not publish an operational workspace.')}
  </Alert>;

  return <Box sx={{display: 'grid', gridTemplateColumns:
    {xs: 'minmax(0, 1fr)', md: 'minmax(180px, 260px) minmax(0, 1fr)'}, flex: 1, minHeight: 0}}>
    <Box sx={{borderRight: 1, borderColor: 'divider', p: 1,
      overflow: 'auto'}}>
      <Box component="h3" sx={{m: 1}}>{gettext('Operational workspaces')}</Box>
      <TextField select fullWidth size="small" label={gettext('Workspace')}
        value={showHistory ? '__history' : (facet?.facet_id || '')}
        onChange={(event) => {
          setShowHistory(event.target.value === '__history');
          if (event.target.value !== '__history') setFacetId(event.target.value);
        }}>
        {facets.map((item) => <MenuItem key={item.facet_id} value={item.facet_id}>
          {item.category.replaceAll('-', ' ')} — {item.title} ({item.catalog_state === 'unavailable' ? '—' :
            (resources || []).filter((resource) => item.resource_kinds.includes(resource.resource_kind)).length})
        </MenuItem>)}
        <MenuItem value="__history">{gettext('Operation progress and history')}</MenuItem>
      </TextField>
    </Box>
    <Box sx={{overflow: 'auto', minWidth: 0}}>
      {showHistory ? <OperationHistory post={post} setError={setError} /> : <>
        <Box sx={{p: 2, pb: 0}}>
          <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center'}}>
            <Box component="h2" sx={{m: 0}}>{facet?.title}</Box>
            <Button disabled={refreshing || !resourceGeneration}
              onClick={onRefresh}>{gettext('Refresh provider state')}</Button>
            {refreshing && <CircularProgress size={20} />}
          </Box>
          <Box sx={{color: 'text.secondary', mt: 0.5}}>{facet?.summary}</Box>
          <Box sx={{fontSize: '0.85em', mt: 0.5}}>
            {workspace.engine_id} · {endpoint?.runtime_verification_state ||
              gettext('unverified runtime')}
            {endpoint?.verified_runtime_version ?
              ` · ${endpoint.verified_runtime_version}` : ''}
          </Box>
          <Alert severity="info" sx={{mt: 1}}>
            {gettext('Resources, state, plans, progress, cancellation, and finality are provider-reported. ScratchRobin does not infer success or automatically replay mutations.')}
          </Alert>
          {facet?.catalog_state === 'unavailable' && <Alert severity="warning"
            sx={{mt: 1}}>{facet.unavailable_reason}</Alert>}
          {facet?.facet_id === 'topology' && <Box sx={{mt: 2}}>
            <TopologyView workspace={workspace} resources={resources} />
          </Box>}
          {facet?.facet_id !== 'topology' && facetResources.length > 0 &&
            <Box sx={{mt: 2}}>
              <Box component="h3">{gettext('Provider observations')}</Box>
              <Box sx={{display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                gap: 1}}>
                {facetResources.map((resource) => <Box
                  key={resource.resource_id} sx={{border: 1,
                    borderColor: 'divider', p: 1}}>
                  <Box component="strong">{resource.display_name}</Box>
                  <Box sx={{fontSize: '0.8em'}}>{resource.resource_kind}</Box>
                  <Box component="pre" sx={{m: 0, mt: 1,
                    whiteSpace: 'pre-wrap', maxHeight: 150, overflow: 'auto',
                    fontSize: '0.75em'}}>
                    {JSON.stringify(operationalSnapshot(resource), null, 2)}
                  </Box>
                </Box>)}
              </Box>
            </Box>}
        </Box>
        {commandCatalog && <Box sx={{mt: 1, borderTop: 1,
          borderColor: 'divider'}}>
          <VisualAdministration catalog={commandCatalog}
            resources={resources} resourceGeneration={resourceGeneration}
            post={post} setError={setError}
            onMutationApplied={onMutationApplied} />
        </Box>}
      </>}
    </Box>
  </Box>;
}

OperationalWorkspace.propTypes = {
  workspace: PropTypes.object,
  endpoint: PropTypes.object,
  catalog: PropTypes.object,
  resources: PropTypes.array,
  resourceGeneration: PropTypes.string,
  onRefresh: PropTypes.func.isRequired,
  onMutationApplied: PropTypes.func.isRequired,
  refreshing: PropTypes.bool,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
};

function routeDraft(catalog, route) {
  const configuration = route?.configuration || {};
  const draft = {
    route_id: route?.route_id || null,
    priority: route?.priority ?? (catalog?.routes?.length || 0),
    host: configuration.host || '',
    port: configuration.port || catalog?.default_port || '',
    user: configuration.user || '',
    database: configuration.database || '',
  };
  (catalog?.connection_fields || []).forEach((field) => {
    let value = configuration[field.route_key];
    if (value === undefined) value = initialFieldValue(field);
    if (field.control === 'json' && typeof value !== 'string') {
      value = JSON.stringify(value, null, 2);
    }
    draft[field.field_id] = value;
  });
  return draft;
}

function ConnectionRouteWorkspace({post, setError}) {
  const [catalog, setCatalog] = useState(null);
  const [draft, setDraft] = useState(null);
  const [working, setWorking] = useState(false);

  const load = useCallback(async () => {
    setWorking(true);
    try {
      const value = await post({action: 'route_list'});
      setCatalog(value);
      setDraft((current) => routeDraft(value,
        value.routes.find((item) => item.route_id === current?.route_id) ||
        value.routes[0]));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  }, [post, setError]);

  useEffect(() => { load(); }, [load]);

  const select = (routeId) => {
    const route = catalog.routes.find((item) => item.route_id === routeId);
    setDraft(routeDraft(catalog, route));
  };

  const request = () => {
    const value = {
      route_id: draft.route_id,
      priority: Number(draft.priority),
    };
    if (catalog.supports_multiple_routes) {
      Object.assign(value, {
        host: draft.host,
        port: Number(draft.port),
        user: draft.user,
      });
      if (!catalog.database_targeting?.multiple) {
        value.database = draft.database;
      }
    }
    (catalog.connection_fields || []).filter((field) =>
      fieldVisible(field, draft)).forEach((field) => {
      let fieldValue = draft[field.field_id];
      if (field.control === 'number' && fieldValue !== '') {
        fieldValue = Number(fieldValue);
      } else if (field.control === 'json' && fieldValue) {
        fieldValue = JSON.parse(fieldValue);
      }
      value[`cde_route_${field.field_id}`] = fieldValue;
    });
    return value;
  };

  const save = async () => {
    setWorking(true);
    setError(null);
    try {
      const action = draft.route_id ? 'route_update' : 'route_create';
      const value = await post({action, request: request()});
      setCatalog(value);
      setDraft(routeDraft(value, value.routes.find((item) =>
        item.route_id === draft.route_id) ||
        value.routes[value.routes.length - 1]));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  const remove = async () => {
    setWorking(true);
    setError(null);
    try {
      const value = await post({action: 'route_delete', request: {
        route_id: draft.route_id,
      }});
      setCatalog(value);
      setDraft(routeDraft(value, value.routes[0]));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  if (!catalog || !draft) return <Box p={3}><CircularProgress /></Box>;
  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    <Alert severity="info" sx={{mb: 2}}>
      {gettext('Routes share the endpoint credential profile. ScratchRobin only fails over before a provider session exists and never replays mutations.')}
    </Alert>
    <Box sx={{display: 'flex', gap: 1, mb: 2}}>
      <TextField select label={gettext('Route')} value={draft.route_id || ''}
        sx={{minWidth: 320}} onChange={(event) => select(event.target.value)}>
        {catalog.routes.map((route) => <MenuItem key={route.route_id}
          value={route.route_id}>{`${route.priority}: ${route.configuration.host || route.configuration.database}`}</MenuItem>)}
      </TextField>
      <Button disabled={working || !catalog.supports_multiple_routes}
        onClick={() => setDraft(routeDraft(catalog))}>
        {gettext('New route')}
      </Button>
      <Button color="error" disabled={working || !draft.route_id ||
        catalog.routes.length < 2} onClick={remove}>{gettext('Delete')}</Button>
      <Button variant="contained" disabled={working} onClick={save}>
        {gettext('Save route')}
      </Button>
      <Button disabled={working} onClick={load}>{gettext('Refresh')}</Button>
    </Box>
    <Box sx={{display: 'grid', gridTemplateColumns: 'repeat(2, minmax(260px, 1fr))', gap: 2}}>
      {(catalog.supports_multiple_routes ?
        ['host', 'port', 'user',
          ...(catalog.database_targeting?.multiple ? [] : ['database']),
          'priority'] :
        ['priority']).map((name) =>
        <TextField key={name} label={gettext(name)} value={draft[name]}
          type={['port', 'priority'].includes(name) ? 'number' : 'text'}
          onChange={(event) => setDraft({...draft,
            [name]: event.target.value})} />)}
      {(catalog.connection_fields || []).filter((field) =>
        fieldVisible(field, draft)).map((field) =>
        <VisualAdminField key={field.field_id} field={field}
          value={draft[field.field_id]} onChange={(value) => setDraft({
            ...draft, [field.field_id]: value,
          })} />)}
    </Box>
    {draft.route_id && <Box component="pre" sx={{mt: 2, maxHeight: 160,
      overflow: 'auto'}}>{JSON.stringify(catalog.routes.find((item) =>
        item.route_id === draft.route_id)?.health || {}, null, 2)}</Box>}
  </Box>;
}

ConnectionRouteWorkspace.propTypes = {
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
};

function databaseFormDraft(form, target=null) {
  const source = {
    database: target?.database,
    display_name: target?.display_name,
    ...(target?.configuration || {}),
  };
  return Object.fromEntries((form?.fields || []).map((field) => {
    let value = source[field.field_id];
    if (value === undefined) value = initialFieldValue(field);
    if (field.control === 'json' && typeof value !== 'string') {
      value = JSON.stringify(value, null, 2);
    }
    return [field.field_id, value];
  }));
}

function serverFormDraft(registration, form) {
  const configuration = registration?.primary_route?.configuration || {};
  return Object.fromEntries((form?.fields || []).map((field) => {
    let value;
    if(field.field_id === 'name') {
      value = registration?.display_name;
    } else if(field.field_id === 'username') {
      value = configuration.user;
    } else if(field.field_id === 'save_password') {
      value = Boolean(registration?.is_password_saved);
    } else {
      value = configuration[field.route_key || field.field_id];
    }
    if(value === undefined) value = initialFieldValue(field);
    if(field.control === 'json' && typeof value !== 'string') {
      value = JSON.stringify(value, null, 2);
    }
    return [field.field_id, value];
  }));
}

export function ServerProfileWorkspace({registration, post, setError,
  initialMode='edit', onRemoved, onSaved}) {
  const form = registration?.forms?.forms?.[initialMode];
  const [draft, setDraft] = useState(() => serverFormDraft(
    registration, form
  ));
  const [working, setWorking] = useState(false);
  const [saved, setSaved] = useState(false);
  const removing = initialMode === 'remove';

  useEffect(() => {
    setDraft(serverFormDraft(registration, form));
    setSaved(false);
  }, [form?.form_id, registration?.display_name,
    registration?.primary_route?.route_id]);

  const save = async () => {
    setWorking(true); setError(null); setSaved(false);
    try {
      const result = await post({
        action: removing ? 'endpoint_profile_remove' :
          'endpoint_profile_update',
        request: databaseFormRequest(form, draft, !removing),
      });
      setSaved(true);
      if(removing) onRemoved?.(result);
      else onSaved?.(result);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setWorking(false);
    }
  };

  if(!form) return <Alert severity="error">
    {gettext('The provider endpoint form is unavailable.')}
  </Alert>;
  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}
    data-form-id={form.form_id}>
    <FormReference formKey="server-profile" />
    <Box component="h2" sx={{mt: 0}}>{form.title}</Box>
    <Alert severity="info" sx={{mb: 2}}>
      {gettext('This endpoint form, its fields, and its validation are owned by the selected engine profile.')}
    </Alert>
    <Box data-cde-connection-fields="server"
      sx={providerConnectionFieldGridSx}>
      {(form.fields || []).filter((field) => fieldVisible(field, draft))
        .map((field) => <VisualAdminField key={field.field_id} field={field}
          value={draft[field.field_id]} onChange={(value) => {
            setDraft({...draft, [field.field_id]: value}); setSaved(false);
          }} />)}
    </Box>
    <Box sx={{display: 'flex', alignItems: 'center', gap: 1, mt: 2}}>
      <Button variant="contained" color={removing ? 'error' : 'primary'}
        disabled={working || (form.fields || []).some((field) =>
          fieldVisible(field, draft) && field.required &&
          (draft[field.field_id] === '' || draft[field.field_id] == null)) || (removing &&
          draft.confirmation !== registration?.display_name)} onClick={save}>
        {removing ? gettext('Remove endpoint registration') :
          gettext('Save endpoint profile')}
      </Button>
      {working && <CircularProgress size={24} />}
      {saved && <Alert severity="success">
        {removing ? gettext('Endpoint registration removed.') :
          gettext('Endpoint profile saved. Verify it before reconnecting.')}
      </Alert>}
    </Box>
  </Box>;
}

ServerProfileWorkspace.propTypes = {
  registration: PropTypes.object,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  initialMode: PropTypes.string,
  onRemoved: PropTypes.func,
  onSaved: PropTypes.func,
};

function databaseFormRequest(form, draft, preserveEmpty=false) {
  return Object.fromEntries((form?.fields || []).filter((field) =>
    fieldVisible(field, draft)).map((field) => {
    let value = draft[field.field_id];
    if (field.control === 'json' && typeof value === 'string' && value) {
      value = JSON.parse(value);
    }
    return [field.field_id, value];
  }).filter(([, value]) => value !== undefined &&
    (preserveEmpty || value !== '')));
}

export function DatabaseTargetWorkspace({initialCatalog, visualCatalog,
  resources, post, setError, onRefresh, initialMode='create',
  initialTargetId='', focused=false, initialCreatePath='', onRecreateEmpty,
  approvedCreationRoot='', onTargetCatalogChanged}) {
  const recreateEmpty = initialMode === 'recreate_empty';
  const [dropAttempted, setDropAttempted] = useState(false);
  const [droppedPath, setDroppedPath] = useState('');
  const [catalog, setCatalog] = useState(initialCatalog);
  const databaseContract = catalog?.forms;
  const forms = databaseContract?.forms || {};
  const lifecycleObject = useMemo(() => {
    const objects = visualCatalog?.objects || [];
    return objects.find((item) => item.resource_kind ===
      databaseContract?.lifecycle_resource_kind) || null;
  }, [databaseContract?.lifecycle_resource_kind, visualCatalog]);
  const lifecycleOperations = Object.fromEntries(
    (lifecycleObject?.operations || []).map((operation) =>
      [operation.operation_id, operation])
  );
  const requestedMode = recreateEmpty ? 'drop' :
    (initialMode === 'attach' ? 'define' : initialMode);
  const [mode, setMode] = useState(
    ['define', 'connect', 'create', 'edit', 'alter', 'drop', 'remove']
      .includes(requestedMode) ? requestedMode : 'define'
  );
  const [draft, setDraft] = useState({});
  const [validation, setValidation] = useState(null);
  const [plan, setPlan] = useState(null);
  const [result, setResult] = useState(null);
  const [confirmed, setConfirmed] = useState(false);
  const [selected, setSelected] = useState(
    initialTargetId || initialCatalog?.active_target_id || ''
  );
  const [working, setWorking] = useState(false);
  const selectedTarget = (catalog?.targets || []).find((target) =>
    target.target_id === selected) || null;
  const selectedResource = (resources || []).find((resource) =>
    resource.resource_kind === databaseContract?.lifecycle_resource_kind &&
    (resource.display_name === selectedTarget?.database ||
      resource.display_name === selectedTarget?.display_name ||
      resource.authority_path?.at(-1) === selectedTarget?.database)) ||
    (selectedTarget ? {
      resource_id: `database-target:${selectedTarget.target_id}`,
      identity_kind: 'cdeadmin-database-target-id',
      resource_kind: databaseContract?.lifecycle_resource_kind,
      display_name: selectedTarget.display_name,
      display_path: [selectedTarget.display_name],
      authority_path: [databaseContract?.lifecycle_resource_kind,
        selectedTarget.database],
      is_virtual: false,
      extensions: {cdeadmin: {
        database_target_id: selectedTarget.target_id,
        native_name: selectedTarget.database,
      }},
    } : null);
  const lifecycleOperation = lifecycleOperations[mode];
  const isLifecycle = ['create', 'alter', 'drop'].includes(mode);
  const activeForm = isLifecycle && lifecycleOperation?.form ? {
    ...forms[mode],
    ...lifecycleOperation.form,
  } : forms[mode];
  const targetRequired = ['alter', 'drop'].includes(mode);
  const managementModes = [
    ...(catalog?.target_management && forms.define ? ['define'] : []),
    ...(forms.create?.supported && lifecycleOperations.create ?
      ['create'] : []),
    ...(selectedTarget && forms.connect ? ['connect'] : []),
    ...(selectedTarget && forms.edit ? ['edit'] : []),
    ...(selectedTarget && forms.alter?.supported && lifecycleOperations.alter ?
      ['alter'] : []),
    ...(selectedTarget && forms.drop?.supported && lifecycleOperations.drop ?
      ['drop'] : []),
    ...(selectedTarget && forms.remove ? ['remove'] : []),
  ];

  useEffect(() => {
    if (result && isLifecycle) return;
    const legacyTarget = mode === 'define' &&
      catalog?.legacy_route_database !== null &&
      catalog?.legacy_route_database !== undefined ? {
        database: String(catalog.legacy_route_database),
        display_name: String(catalog.legacy_route_database).split('/').pop(),
      } : null;
    setDraft({...databaseFormDraft(activeForm, selectedTarget || legacyTarget),
      ...(mode === 'create' && initialCreatePath ?
        {database_path: initialCreatePath} : {})});
    setValidation(null);
    setPlan(null);
    setResult(null);
    setConfirmed(false);
  }, [activeForm?.form_id, selectedTarget?.target_id,
    catalog?.legacy_route_database, mode, isLifecycle, result, initialCreatePath]);

  useEffect(() => {
    if (result) return;
    if (managementModes.length && !managementModes.includes(mode)) {
      setMode(managementModes[0]);
    }
  }, [managementModes.join('|'), mode, result]);

  const apply = async (action, request={}) => {
    setWorking(true); setError(null);
    try {
      const value = await post({action, request});
      setCatalog(value);
      onTargetCatalogChanged?.(value);
      setSelected(value.active_target_id || '');
      if (action === 'database_target_attach' &&
          value.forms?.forms?.connect && value.active_target_id) {
        setMode('connect');
      }
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally { setWorking(false); }
  };

  const lifecycleRequest = () => ({
    resource_kind: lifecycleObject.resource_kind,
    operation_id: lifecycleOperation.operation_id,
    target_resource: targetRequired ? selectedResource : null,
    draft: databaseFormRequest(activeForm, draft),
  });

  const previewLifecycle = async () => {
    setWorking(true); setError(null); setPlan(null); setResult(null);
    try {
      const checked = await post({
        action: 'visual_admin_validate', request: lifecycleRequest(),
      });
      setValidation(checked);
      if (checked.valid) {
        setPlan(await post({
          action: 'visual_admin_plan', request: lifecycleRequest(),
        }));
      }
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally { setWorking(false); }
  };

  const applyLifecycle = async () => {
    setWorking(true); setError(null);
    if (recreateEmpty) {
      setDropAttempted(true);
      setDroppedPath(selectedTarget?.database || '');
    }
    try {
      const value = await post({
        action: 'visual_admin_apply', request: {
          plan_id: plan.plan_id,
          plan_digest: plan.plan_digest,
          confirmed,
        },
      });
      setResult(value);
      if (value?.database_targets) {
        setCatalog(value.database_targets);
      }
      onTargetCatalogChanged?.(value?.database_targets);
      setPlan(null);
      if (mode !== 'drop') onRefresh?.();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally { setWorking(false); }
  };

  const submitTargetForm = async () => {
    try {
      const request = databaseFormRequest(activeForm, draft);
      if (mode === 'define') {
        return await apply('database_target_attach', request);
      }
      if (mode === 'connect') {
        return await apply('database_target_activate', {
          target_id: selected, ...request,
        });
      }
      if (mode === 'edit') {
        return await apply('database_target_update', {
          target_id: selected, ...request,
        });
      }
      if (mode === 'remove') {
        return await apply('database_target_delete', {
          target_id: selected, ...request,
        });
      }
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
    return undefined;
  };

  if (!databaseContract?.form_set_id) return <Alert severity="error">
    {gettext('This provider has no engine-owned database form contract. The generic database form is intentionally unavailable.')}
  </Alert>;
  const targetSubmitDisabled = working || !activeForm ||
    (activeForm.fields || []).some((field) => fieldVisible(field, draft) && field.required &&
      (draft[field.field_id] === '' || draft[field.field_id] == null));
  return <Box component="section" aria-label={gettext('Engine database form')}
    data-form-id={activeForm?.form_id}
    sx={{p: 2, borderBottom: focused ? 0 : 1,
      borderColor: 'divider'}}>
    <FormReference formKey="database-target" />
    {recreateEmpty && <Alert severity="warning" sx={{mb: 2}}>
      {gettext('Recreate empty: drop this database, then separately review creation of a new empty database. Schema, data and database identity are not preserved. Closing after drop leaves the database absent.')}
    </Alert>}
    {recreateEmpty && !approvedCreationRoot && <Alert severity="warning" sx={{mb: 2}}>
      {gettext('Configure an approved database creation root in the server connection before recreating a database. The database registration is removed after drop, so its inferred creation directory cannot authorize the next step.')}
    </Alert>}
    {initialCreatePath && <Alert severity="warning" sx={{mb: 2}}>
      {gettext('The original database was dropped. This creates a new empty database; a creation failure does not restore the original.')}
    </Alert>}
    <Box component="h2" sx={{mt: 0}}>
      {activeForm?.title || databaseContract.form_set_id}
    </Box>
    <Alert severity="info" sx={{mb: 2}}>
      {gettext('This form is owned by the selected engine. Its fields, validation, preview, and execution are provider-specific.')}
    </Alert>
    {!focused && managementModes.length > 0 && <TextField select fullWidth
      sx={{mb: 2}}
      label={gettext('Database action')} value={mode}
      onChange={(event) => {
        setResult(null);
        setMode(event.target.value);
      }}>
      {managementModes.map((operationId) => <MenuItem key={operationId}
        value={operationId}>{forms[operationId].title}</MenuItem>)}
    </TextField>}
    {activeForm && <Box data-cde-connection-fields="database"
      sx={providerConnectionFieldGridSx}>
      {(activeForm.fields || []).filter((field) =>
        fieldVisible(field, draft)).map(
        (field) => <Box key={field.field_id} sx={{minWidth: 0,
          gridColumn: ['multiline', 'code', 'json'].includes(field.control) ?
            '1 / -1' : undefined}}>
          <VisualAdminField field={field} value={draft[field.field_id]}
            onChange={(value) => setDraft((current) => ({
              ...current, [field.field_id]: value,
            }))} />
        </Box>)}
    </Box>}
    {!isLifecycle && activeForm && <Box sx={{display: 'flex', gap: 1,
      mt: 2, flexWrap: 'wrap'}}>
      <Button variant="contained" color={mode === 'remove' ? 'error' :
        'primary'} disabled={targetSubmitDisabled}
      onClick={submitTargetForm}>{activeForm.title}</Button>
      {catalog.server_verification && catalog.active_target_id &&
        <Button disabled={working}
          onClick={() => apply('database_target_disconnect')}>
          {gettext('Use server scope')}</Button>}
    </Box>}
    {isLifecycle && <>
      {!lifecycleOperation && <Alert severity="warning" sx={{mt: 2}}>
        {gettext('The provider does not publish this native lifecycle operation.')}
      </Alert>}
      {targetRequired && !selectedResource && <Alert severity="warning"
        sx={{mt: 2}}>
        {gettext('Select a retained database before using this operation.')}
      </Alert>}
      {validation && !validation.valid && <Alert severity="error" sx={{mt: 2}}>
        {validation.errors.map((item) => item.message).join(' ')}
      </Alert>}
      {plan && <Box component="pre" sx={{mt: 2, p: 1, overflow: 'auto',
        maxHeight: 240, bgcolor: 'background.default'}}>
        {JSON.stringify(plan, null, 2)}
      </Box>}
      {result && <Alert severity={recreateEmpty &&
        result?.provider_result?.driver_observation?.driver_returned !== true ? 'warning' : 'success'} sx={{mt: 2}}>
        {recreateEmpty ? (result?.provider_result?.driver_observation?.driver_returned === true ?
          gettext('The native drop completed. The original database is absent. Creation requires a separate review and confirmation.') :
          gettext('Native drop completion is unconfirmed. Inspect the operation receipt and server state; creation and automatic retry are disabled.')) :
          gettext('The provider completed the native database operation. Refreshing the navigator will show provider-observed state.')}
      </Alert>}
      {(result?.workspace_follow_up || []).filter((item) =>
        item.state === 'failed').map((item) => <Alert severity="warning"
        key={item.action} sx={{mt: 2}}>
        {item.message}
      </Alert>)}
      {recreateEmpty && dropAttempted && !working &&
        !result && <Alert severity="warning" sx={{mt: 2}}>
        {gettext('The drop outcome requires review. Inspect the operation receipt and server state before opening another workflow; creation and automatic retry are disabled.')}
      </Alert>}
      {recreateEmpty && result?.provider_result?.driver_observation?.driver_returned === true &&
        result?.provider_result?.dropped_endpoint_database_target?.target_id === initialTargetId && droppedPath &&
        Array.isArray(result.database_targets?.targets) &&
        !result.database_targets.targets.some(target => target.target_id === initialTargetId) &&
        (result.workspace_follow_up || []).some(item =>
          item.action === 'remove_dropped_database_registration' && item.state === 'complete') &&
        !(result.workspace_follow_up || []).some(item => item.state === 'failed') &&
        onRecreateEmpty && <Button sx={{mt: 2}} variant="contained"
        onClick={() => onRecreateEmpty(droppedPath)}>
        {gettext('Review creation of empty database')}
      </Button>}
      {lifecycleOperation?.confirmation_required && plan?.state === 'ready' &&
        <FormControlLabel control={<Checkbox checked={confirmed}
          onChange={(event) => setConfirmed(event.target.checked)} />}
        label={gettext('I confirm this provider-planned database operation.')} />}
      <Box sx={{display: 'flex', gap: 1, mt: 2}}>
        <Button variant="contained" disabled={working || (recreateEmpty && (dropAttempted || !approvedCreationRoot)) ||
          !lifecycleOperation || (targetRequired && !selectedResource)}
        onClick={previewLifecycle}>{gettext('Validate and preview')}</Button>
        <Button color="warning" disabled={working || (recreateEmpty && (dropAttempted || !approvedCreationRoot)) ||
          plan?.state !== 'ready' || !plan?.execution_available ||
          (lifecycleOperation?.confirmation_required && !confirmed)}
        onClick={applyLifecycle}>{activeForm?.title}</Button>
        {working && <CircularProgress size={24} />}
      </Box>
    </>}
    {catalog.legacy_route_database !== null &&
      catalog.legacy_route_database !== undefined &&
      <Alert severity="warning" sx={{mt: 2}}>
        {gettext('This endpoint has a legacy route-level database. Reattach it below to migrate it into the multi-database target catalog.')}
        {' '}{catalog.legacy_route_database}
      </Alert>}
    {!focused && (catalog.targets || []).length > 0 && <Box sx={{display: 'flex', gap: 1,
      mt: 2, alignItems: 'center', flexWrap: 'wrap'}}>
      <TextField select label={gettext('Retained database target')}
        value={selected} sx={{minWidth: 360}}
        onChange={(event) => setSelected(event.target.value)}>
        {catalog.targets.map((target) => <MenuItem key={target.target_id}
          value={target.target_id}>{`${target.active ? '● ' : ''}${
            target.display_name} — ${target.database}`}</MenuItem>)}
      </TextField>
    </Box>}
    {Object.values(forms).filter((form) => form.supported === false).map(
      (form) => <Alert key={form.form_id || form.operation_id}
        severity="info" sx={{mt: 1}}>
        {form.title}: {form.disabled_reason}
      </Alert>)}
  </Box>;
}

DatabaseTargetWorkspace.propTypes = {
  initialCatalog: PropTypes.object,
  visualCatalog: PropTypes.object,
  resources: PropTypes.array,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
  onRefresh: PropTypes.func,
  initialMode: PropTypes.oneOf([
    'attach', 'define', 'connect', 'create', 'edit', 'alter', 'drop',
    'remove', 'recreate_empty',
  ]),
  initialTargetId: PropTypes.string,
  focused: PropTypes.bool,
  initialCreatePath: PropTypes.string,
  onRecreateEmpty: PropTypes.func,
  approvedCreationRoot: PropTypes.string,
  onTargetCatalogChanged: PropTypes.func,
};

function parseCsv(source) {
  const rows = [];
  let row = [];
  let value = '';
  let quoted = false;
  for (let index = 0; index < source.length; index += 1) {
    const character = source[index];
    if (character === '"' && quoted && source[index + 1] === '"') {
      value += '"'; index += 1;
    } else if (character === '"') quoted = !quoted;
    else if (character === ',' && !quoted) { row.push(value); value = ''; }
    else if ((character === '\n' || character === '\r') && !quoted) {
      if (character === '\r' && source[index + 1] === '\n') index += 1;
      row.push(value); value = '';
      if (row.some((item) => item !== '')) rows.push(row);
      row = [];
    } else value += character;
  }
  row.push(value);
  if (row.some((item) => item !== '')) rows.push(row);
  if (quoted || rows.length < 2) throw new Error(gettext('CSV input is invalid.'));
  const headers = rows[0];
  if (new Set(headers).size !== headers.length || headers.some((item) => !item)) {
    throw new Error(gettext('CSV headers must be unique and non-empty.'));
  }
  return rows.slice(1).map((values) => Object.fromEntries(headers.map(
    (name, index) => [name, values[index] ?? '']
  )));
}

export const providerPropertyGridSx = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 22.5rem), 1fr))',
  gap: 2,
};

function PropertyGroup({title, value}) {
  const rows = Object.entries(value || {}).filter(([, item]) =>
    item !== undefined);
  return <Box component="section" sx={{minWidth: 0, containerType: 'inline-size'}}>
    <Box component="h3" sx={{mt: 0}}>{title}</Box>
    {rows.length === 0 && <Alert severity="info">
      {gettext('The provider reported no properties for this scope.')}
    </Alert>}
    {rows.length > 0 && <Box component="dl" sx={{m: 0, display: 'grid',
      gridTemplateColumns: 'minmax(11.25rem, 0.35fr) minmax(15rem, 1fr)',
      '@container (max-width: 28rem)': {gridTemplateColumns: 'minmax(0, 1fr)'},
      border: 1, borderColor: 'divider'}}>
      {rows.map(([name, item]) => <Fragment key={name}>
        <Box component="dt" sx={{m: 0, p: 1, fontWeight: 600, minWidth: 0,
          overflowWrap: 'anywhere',
          borderBottom: 1, borderColor: 'divider'}}>
          {name.replaceAll('_', ' ')}
        </Box>
        <Box component="dd" sx={{m: 0, p: 1, minWidth: 0, overflowWrap: 'anywhere',
          borderBottom: 1, borderColor: 'divider'}}>
          {typeof item === 'object' ? JSON.stringify(item) : String(item)}
        </Box>
      </Fragment>)}
    </Box>}
  </Box>;
}

PropertyGroup.propTypes = {
  title: PropTypes.string.isRequired,
  value: PropTypes.object,
};

function selectedProperties(source, fields, includeEmpty = false) {
  return Object.fromEntries(fields.flatMap(([field, label, convert]) => {
    const value = source?.[field];
    if (value === undefined || value === null || (!includeEmpty && value === '')) return [];
    return [[label, convert ? convert(value, source) : value]];
  }));
}

function firebirdBoolean(value) {
  return ['1', 1, true, 'true'].includes(value) ? gettext('Yes') :
    gettext('No');
}

function FirebirdDatabaseProperties({endpoint, target, server, database}) {
  const native = database?.extensions?.firebird?.native || {};
  const serverNative = server?.extensions?.firebird?.native || {};
  const targetOptions = target?.configuration || {};
  const allocatedBytes = Number(native.allocated_pages) *
    Number(native.page_size);
  const storage = selectedProperties(native, [
    ['page_size', gettext('Page size (bytes)')],
    ['allocated_pages', gettext('Allocated pages')],
    ['pages_used', gettext('Used pages')],
    ['pages_free', gettext('Free pages')],
    ['page_cache_size', gettext('Page cache size (pages)')],
    ['page_buffers', gettext('Monitoring page cache allocation (pages)')],
    ['stored_page_buffers', gettext('Stored page-buffer override (0 uses server default)')],
    ['current_memory', gettext('Current attachment memory (bytes)')],
    ['max_memory', gettext('Maximum attachment memory (bytes)')],
    ['cache_hit_ratio', gettext('Cache hit ratio')],
    ['forced_writes', gettext('Forced writes'), firebirdBoolean],
    ['reserve_space', gettext('Reserve page space'), firebirdBoolean],
    ['read_only', gettext('Read only'), firebirdBoolean],
  ]);
  if (Number.isFinite(allocatedBytes)) {
    storage[gettext('Allocated size (bytes)')] = allocatedBytes;
  }
  return <Box sx={{p: 2, overflow: 'auto', flex: 1, minHeight: 0}}>
    <Box component="h2" sx={{mt: 0}}>
      {gettext('%s — Firebird database properties', target?.display_name ||
        database?.display_name || gettext('Database'))}
    </Box>
    <Alert severity="info" sx={{mb: 2}}>
      {gettext('This page combines live Firebird database, attachment, and service-manager observations with saved connection defaults. Saved defaults are not the current state of an already-open query session. Values unavailable from Firebird are omitted rather than inferred.')}
    </Alert>
    <Box sx={providerPropertyGridSx}>
      <PropertyGroup title={gettext('Firebird database identity')}
        value={{
          ...selectedProperties(target, [
            ['display_name', gettext('Navigator name')],
            ['database', gettext('Database filename or alias')],
            ['active', gettext('Active target'), firebirdBoolean],
          ]),
          ...selectedProperties(native, [
            ['database_name', gettext('Resolved database filename')],
            ['owner', gettext('Owner')],
            ['guid', gettext('Database GUID')],
            ['file_id', gettext('Filesystem identity')],
            ['creation_date', gettext('Creation date')],
            ['db_class', gettext('Database class')],
          ]),
        }} />
      <PropertyGroup title={gettext('Firebird format and dialect')}
        value={selectedProperties(native, [
          ['ods_major', gettext('ODS major')],
          ['ods_minor', gettext('ODS minor')],
          ['sql_dialect', gettext('SQL dialect')],
          ['default_character_set', gettext('Default character set')],
          ['default_collation', gettext('Default collation')],
          ['session_time_zone', gettext('Session time zone')],
          ['provider', gettext('Database provider')],
        ])} />
      <PropertyGroup title={gettext('Firebird storage and durability')}
        value={storage} />
      <PropertyGroup title={gettext('Firebird maintenance and state')}
        value={selectedProperties(native, [
          ['sweep_interval', gettext('Sweep interval')],
          ['linger_seconds', gettext('Linger time (seconds)')],
          ['default_sql_security', gettext('Default SQL security')],
          ['backup_state_name', gettext('Backup state')],
          ['encryption_state_name', gettext('Encryption state')],
          ['shutdown_mode_name', gettext('Shutdown mode')],
          ['replica_mode', gettext('Replica mode')],
          ['encryption_page', gettext('Encryption progress page')],
          ['security_database', gettext('Security database')],
          ['idle_timeout', gettext('Attachment idle timeout')],
          ['statement_timeout', gettext('Statement timeout')],
        ])} />
      <PropertyGroup title={gettext('Firebird MGA transaction state')}
        value={selectedProperties(native, [
          ['oit', gettext('Oldest interesting transaction')],
          ['oat', gettext('Oldest active transaction')],
          ['ost', gettext('Oldest snapshot transaction')],
          ['next_transaction', gettext('Next transaction')],
        ])} />
      <PropertyGroup title={gettext('Firebird attachment activity')}
        value={selectedProperties(native, [
          ['fetches', gettext('Page fetches')],
          ['reads', gettext('Page reads')],
          ['writes', gettext('Page writes')],
          ['marks', gettext('Page marks')],
          ['next_attachment', gettext('Next attachment ID')],
          ['next_statement', gettext('Next statement ID')],
        ])} />
      <PropertyGroup title={gettext('Firebird connection defaults')}
        value={selectedProperties(targetOptions, [
          ['role', gettext('Initial role')],
          ['charset', gettext('Connection character set')],
          ['session_time_zone', gettext('Session time zone')],
          ['decfloat_round', gettext('Initial DECFLOAT rounding mode'),
            (value) => ({NATIVE_DEFAULT: gettext('Native default'),
              SERVER_DEFAULT: gettext('Use server preference')})[value] || value],
          ['no_linger', gettext('Attachment linger policy'),
            (value) => ({NATIVE_DEFAULT: gettext('Native default'),
              SERVER_DEFAULT: gettext('Use server preference'),
              SUPPRESS: gettext('Suppress current cache linger (SuperServer)')})[value] || value],
          ['attachment_cache_policy', gettext('Attachment page-cache policy'),
            (value) => ({NATIVE_DEFAULT: gettext('Native default'),
              SERVER_DEFAULT: gettext('Use server preference'),
              CUSTOM: gettext('Request cache pages')})[value] || value],
          ...(targetOptions.attachment_cache_policy === 'CUSTOM' ? [
            ['attachment_cache_pages', gettext('Requested attachment cache pages')],
          ] : []),
          ['no_gc', gettext('Disable cooperative garbage collection'),
            firebirdBoolean],
          ['no_db_triggers', gettext('Disable database triggers'),
            firebirdBoolean],
          ['dbkey_scope', gettext('DBKEY scope')],
          ['transaction_isolation', gettext('Transaction isolation')],
          ['transaction_access', gettext('Transaction access')],
          ['transaction_lock_timeout', gettext('Lock timeout (seconds)')],
        ])} />
      <PropertyGroup title={gettext('Firebird server observations')}
        value={selectedProperties(serverNative, [
          ['version', gettext('Server version')],
          ['engine_version', gettext('Engine compatibility version')],
          ['server_version', gettext('Server build and protocol')],
          ['site', gettext('Server site')],
          ['provider', gettext('Provider')],
          ['implementation', gettext('Implementation chain')],
          ['architecture', gettext('Architecture')],
          ['home_directory', gettext('Firebird home directory')],
          ['connection_count', gettext('Connection count')],
        ])} />
      <PropertyGroup title={gettext('Verified Firebird interface')}
        value={selectedProperties(endpoint, [
          ['provider_id', gettext('Provider ID')],
          ['profile_id', gettext('Profile ID')],
          ['verified_runtime_family', gettext('Runtime family')],
          ['verified_runtime_version', gettext('Verified server version')],
          ['target_adapter_id', gettext('Target adapter ID')],
          ['target_adapter_version', gettext('Target adapter version')],
        ])} />
    </Box>
  </Box>;
}

FirebirdDatabaseProperties.propTypes = {
  endpoint: PropTypes.object,
  target: PropTypes.object,
  server: PropTypes.object,
  database: PropTypes.object,
};

function MariaDBBoolean(value) {
  return ['1', 1, true, 'true', 'ON'].includes(value) ? gettext('Yes') :
    gettext('No');
}

function MariaDBDatabaseProperties({endpoint, target, server, database}) {
  const native = database?.extensions?.mariadb?.native || {};
  const serverNative = server?.extensions?.mariadb?.native || {};
  const targetOptions = target?.configuration || {};
  return <Box sx={{p: 2, overflow: 'auto', flex: 1, minHeight: 0}}>
    <Box component="h2" sx={{mt: 0}}>
      {gettext('%s — MariaDB database properties', target?.display_name ||
        database?.display_name || gettext('Database'))}
    </Box>
    <Alert severity="info" sx={{mb: 2}}>
      {gettext('These are live MariaDB 12.2 database, server, session, and replication observations. Values unavailable from MariaDB are omitted rather than inferred.')}
    </Alert>
    <Box sx={providerPropertyGridSx}>
      <PropertyGroup title={gettext('MariaDB database identity')}
        value={selectedProperties(target, [
          ['display_name', gettext('Navigator name')],
          ['database', gettext('Database name')],
          ['active', gettext('Active target'), MariaDBBoolean],
        ])} />
      <PropertyGroup title={gettext('MariaDB database defaults')}
        value={selectedProperties(native, [
          ['default_character_set', gettext('Default character set')],
          ['default_collation', gettext('Default collation')],
          ['schema_comment', gettext('Database comment')],
        ], true)}/>
      <PropertyGroup title={gettext('MariaDB server identity')}
        value={selectedProperties(serverNative, [
          ['version', gettext('Server version')],
          ['hostname', gettext('Server hostname')],
          ['port', gettext('Server port')],
          ['server_id', gettext('Replication server ID')],
          ['version_comment', gettext('Distribution')],
          ['version_compile_machine', gettext('Build architecture')],
          ['version_compile_os', gettext('Build operating system')],
        ])} />
      <PropertyGroup title={gettext('MariaDB server configuration')}
        value={selectedProperties(serverNative, [
          ['lower_case_table_names', gettext('Lower-case table-name mode')],
          ['default_storage_engine', gettext('Default storage engine')],
          ['character_set_server', gettext('Server character set')],
          ['collation_server', gettext('Server collation')],
          ['max_connections', gettext('Maximum connections')],
        ])} />
      <PropertyGroup title={gettext('MariaDB session and transaction state')}
        value={selectedProperties(serverNative, [
          ['tx_isolation', gettext('Transaction isolation')],
          ['sql_mode', gettext('Session SQL mode')],
          ['current_user', gettext('Authenticated account')],
          ['session_user', gettext('Client account')],
        ])} />
      <PropertyGroup title={gettext('MariaDB replication and binary logging')}
        value={selectedProperties(serverNative, [
          ['log_bin', gettext('Binary logging enabled'), MariaDBBoolean],
          ['binlog_format', gettext('Binary log format')],
          ['gtid_strict_mode', gettext('GTID strict mode'), MariaDBBoolean],
          ['wsrep_on', gettext('Galera replication enabled'), MariaDBBoolean],
        ])} />
      <PropertyGroup title={gettext('MariaDB connection defaults')}
        value={selectedProperties(targetOptions, [
          ['charset', gettext('Connection character set')],
          ['collation', gettext('Connection collation')],
          ['sql_mode', gettext('Initial SQL mode')],
          ['read_only', gettext('Read only'), MariaDBBoolean],
        ])} />
      <PropertyGroup title={gettext('Verified MariaDB interface')}
        value={selectedProperties(endpoint, [
          ['provider_id', gettext('Provider ID')],
          ['profile_id', gettext('Profile ID')],
          ['verified_runtime_family', gettext('Runtime family')],
          ['verified_runtime_version', gettext('Verified server version')],
          ['target_adapter_id', gettext('Target adapter ID')],
          ['target_adapter_version', gettext('Target adapter version')],
        ])} />
    </Box>
  </Box>;
}

MariaDBDatabaseProperties.propTypes = {
  endpoint: PropTypes.object,
  target: PropTypes.object,
  server: PropTypes.object,
  database: PropTypes.object,
};

function DatabasePropertiesWorkspace({endpoint, databaseTargets, resources,
  targetId}) {
  const target = (databaseTargets?.targets || []).find((item) =>
    item.target_id === targetId) || (databaseTargets?.targets || []).find(
    (item) => item.active
  );
  const server = (resources || []).find((item) =>
    item.resource_kind === 'server');
  const database = (resources || []).find((item) =>
    item.resource_kind === 'database' && (!target ||
      item.display_name === target.display_name ||
      item.extensions?.[endpoint?.verified_runtime_family]?.native
        ?.database_name === target.database ||
      item.extensions?.[endpoint?.verified_runtime_family]?.native
        ?.path === target.database));
  if (endpoint?.verified_runtime_family === 'firebird') {
    return <FirebirdDatabaseProperties endpoint={endpoint} target={target}
      server={server} database={database} />;
  }
  if (endpoint?.verified_runtime_family === 'mariadb') {
    return <MariaDBDatabaseProperties endpoint={endpoint} target={target}
      server={server} database={database} />;
  }
  return <Box sx={{p: 2, overflow: 'auto', flex: 1, minHeight: 0}}>
    <Box component="h2" sx={{mt: 0}}>
      {gettext('%s properties', target?.display_name ||
        database?.display_name || gettext('Database'))}
    </Box>
    <Alert severity="info" sx={{mb: 2}}>
      {gettext('These properties are reported by the selected provider and exact connected runtime. Server observations are included here because they qualify this database; they are not a separate database object.')}
    </Alert>
    <Box sx={providerPropertyGridSx}>
      <PropertyGroup title={gettext('Connection target')} value={target || {}} />
      <PropertyGroup title={gettext('Verified engine interface')}
        value={endpoint || {}} />
      <PropertyGroup title={gettext('Server observations')}
        value={server?.extensions?.[endpoint?.verified_runtime_family]
          ?.native || server?.extensions || {}} />
      <PropertyGroup title={gettext('Database observations')}
        value={database?.extensions?.[endpoint?.verified_runtime_family]
          ?.native || database?.extensions || {}} />
    </Box>
  </Box>;
}

DatabasePropertiesWorkspace.propTypes = {
  endpoint: PropTypes.object,
  databaseTargets: PropTypes.object,
  resources: PropTypes.array,
  targetId: PropTypes.string,
};

function DataMovementWorkspace({catalog, resources, post, setError}) {
  const choices = useMemo(() => (catalog?.objects || []).flatMap((object) =>
    (object.operations || []).filter((operation) =>
      operation.execution_available && operation.mutation_class !== 'read'
    ).map((operation) => ({object, operation,
      id: `${object.resource_kind}\u0000${operation.operation_id}`}))), [catalog]);
  const [choiceId, setChoiceId] = useState(choices[0]?.id || '');
  const [targetId, setTargetId] = useState('');
  const [format, setFormat] = useState('json');
  const [source, setSource] = useState('[]');
  const [plan, setPlan] = useState(null);
  const [result, setResult] = useState(null);
  const [confirmed, setConfirmed] = useState(false);
  const [working, setWorking] = useState(false);
  const choice = choices.find((item) => item.id === choiceId) || choices[0];
  const targets = useMemo(() => {
    const targetKinds = choice?.operation.target_resource_kinds ||
      [choice?.object.resource_kind];
    return (resources || []).filter((resource) =>
      targetKinds.includes(resource.resource_kind));
  }, [choice, resources]);

  useEffect(() => {
    if (!choices.some((item) => item.id === choiceId)) {
      setChoiceId(choices[0]?.id || '');
    }
  }, [choiceId, choices]);
  useEffect(() => {
    if (!targets.some((item) => item.resource_id === targetId)) {
      setTargetId(targets[0]?.resource_id || '');
    }
  }, [targetId, targets]);

  const records = () => {
    let parsed;
    if (format === 'json') parsed = JSON.parse(source || '[]');
    else if (format === 'jsonl') parsed = (source || '').split(/\r?\n/)
      .filter((line) => line.trim()).map((line) => JSON.parse(line));
    else parsed = parseCsv(source || '');
    if (!Array.isArray(parsed) || parsed.length < 1 || parsed.length > 500 ||
      parsed.some((item) => !item || Array.isArray(item) ||
        typeof item !== 'object')) {
      throw new Error(gettext('Import must contain 1 to 500 object records.'));
    }
    return parsed;
  };
  const draftFor = (record) => {
    const fields = choice.operation.form?.fields || [];
    const fieldNames = new Set(fields.map((field) => field.field_id));
    if (Object.keys(record).every((name) => fieldNames.has(name))) return record;
    const container = fields.find((field) =>
      ['values', 'document', 'record', 'properties'].includes(field.field_id));
    if (container) return {[container.field_id]: record};
    return record;
  };
  const preview = async () => {
    setWorking(true); setError(null); setResult(null); setConfirmed(false);
    try {
      if (!choice) throw new Error(gettext('No bulk operation is available.'));
      const target = targets.find((item) => item.resource_id === targetId) || null;
      const items = records().map((record) => ({
        resource_kind: choice.object.resource_kind,
        operation_id: choice.operation.operation_id,
        target_resource: target,
        draft: draftFor(record),
      }));
      setPlan(await post({action: 'visual_admin_bulk_plan', request: {items}}));
    } catch (requestError) {
      setPlan(null); setError(errorMessage(requestError));
    } finally { setWorking(false); }
  };
  const apply = async () => {
    setWorking(true); setError(null);
    try {
      setResult(await post({action: 'visual_admin_bulk_apply', request: {
        confirmed,
        plans: plan.plans.map(({plan: item}) => ({
          plan_id: item.plan_id, plan_digest: item.plan_digest,
        })),
      }}));
      setPlan(null); setConfirmed(false);
    } catch (requestError) { setError(errorMessage(requestError)); }
    finally { setWorking(false); }
  };
  return <Box sx={{p: 2, overflow: 'auto', flex: 1}}>
    <Alert severity="info" sx={{mb: 2}}>
      {gettext('Import and bulk edit use provider forms and native plans. Batches are ordered and are not claimed to be atomic; automatic mutation retry is disabled.')}
    </Alert>
    <Box sx={{display: 'grid', gridTemplateColumns:
      'minmax(220px, 2fr) minmax(140px, 1fr)', gap: 2}}>
      <TextField select label={gettext('Provider bulk operation')}
        value={choice?.id || ''} onChange={(event) => {
          setChoiceId(event.target.value); setPlan(null);
        }}>
        {choices.map((item) => <MenuItem key={item.id} value={item.id}>
          {item.object.title} — {item.operation.title}
        </MenuItem>)}
      </TextField>
      <TextField select label={gettext('Import format')} value={format}
        onChange={(event) => {setFormat(event.target.value); setPlan(null);}}>
        <MenuItem value="json">JSON array</MenuItem>
        <MenuItem value="jsonl">JSON Lines</MenuItem>
        <MenuItem value="csv">CSV with header</MenuItem>
      </TextField>
    </Box>
    {choice?.operation.target_required && <TextField select fullWidth sx={{mt: 2}}
      label={gettext('Target resource')} value={targetId}
      onChange={(event) => {setTargetId(event.target.value); setPlan(null);}}>
      {targets.map((item) => <MenuItem key={item.resource_id}
        value={item.resource_id}>{administrationResourceLabel(item)}</MenuItem>)}
    </TextField>}
    <TextField fullWidth multiline minRows={8} maxRows={20} sx={{mt: 2}}
      label={gettext('Import records / provider form drafts')} value={source}
      onChange={(event) => {setSource(event.target.value); setPlan(null);}} />
    <Box sx={{display: 'flex', gap: 1, mt: 2}}>
      <Button component="label">{gettext('Choose import file')}
        <input hidden type="file" accept=".json,.jsonl,.ndjson,.csv"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (!file || file.size > 4 * 1024 * 1024) {
              setError(gettext('Import files must not exceed 4 MiB.'));
              return;
            }
            const extension = file.name.split('.').pop()?.toLowerCase();
            setFormat(extension === 'csv' ? 'csv' :
              ['jsonl', 'ndjson'].includes(extension) ? 'jsonl' : 'json');
            file.text().then((value) => {setSource(value); setPlan(null);})
              .catch((requestError) => setError(errorMessage(requestError)));
          }} />
      </Button>
      <Button variant="contained" disabled={working || !choice ||
        (choice.operation.target_required && !targetId)} onClick={preview}>
        {gettext('Validate and preview batch')}</Button>
      <Button color="warning" disabled={working || !plan?.ready || !confirmed}
        onClick={apply}>{gettext('Apply confirmed batch')}</Button>
      {working && <CircularProgress size={24} />}
    </Box>
    {plan && <><FormControlLabel control={<Checkbox checked={confirmed}
      onChange={(event) => setConfirmed(event.target.checked)} />}
    label={gettext('I confirm every provider-planned mutation in this non-atomic batch.')} />
    <Box component="pre" aria-label={gettext('Bulk operation preview')}
      sx={{p: 1, maxHeight: 320, overflow: 'auto', bgcolor: 'background.default'}}>
      {JSON.stringify(plan, null, 2)}
    </Box></>}
    {result && <Box component="pre" aria-label={gettext('Bulk operation result')}
      sx={{p: 1, maxHeight: 320, overflow: 'auto', bgcolor: 'background.default'}}>
      {JSON.stringify(result, null, 2)}
    </Box>}
  </Box>;
}

DataMovementWorkspace.propTypes = {
  catalog: PropTypes.object,
  resources: PropTypes.array,
  post: PropTypes.func.isRequired,
  setError: PropTypes.func.isRequired,
};

export default function ProviderWorkspaceContent({
  closeModal, endpointUrl, initialTab='resources', initialContext={},
  onEndpointRemoved, onEndpointProfileSaved, onCredentialRequired, onOpenSearchResult,
  onRecreateEmpty, onTargetCatalogChanged, onCatalogMutated,
}) {
  const api = useMemo(() => getApiInstance(), []);
  const queryDatabaseTargetId = initialContext.database_target_id || (
    initialContext.resource_kind &&
    initialContext.resource_kind !== 'database' ? null :
      (initialContext.resource_id || null)
  );
  const [workspaceLoadGeneration, setWorkspaceLoadGeneration] = useState(0);
  const [scriptLocked, setScriptLocked] = useState(false);
  const [scriptEditorGeneration, setScriptEditorGeneration] = useState(0);
  const workspaceContext = useMemo(() => ({api, endpointUrl, initialTab,
    resourceId: initialContext.resource_id,
    nativeObjectId: initialContext.native_object_id,
    parentId: initialContext.parent_resource_id,
    resourceKind: initialContext.resource_kind,
    operationId: initialContext.operation_id,
    queryDatabaseTargetId, onCredentialRequired, workspaceLoadGeneration}),
  [api, endpointUrl, initialTab, initialContext.resource_id, initialContext.native_object_id,
    initialContext.parent_resource_id, initialContext.resource_kind,
    initialContext.operation_id, queryDatabaseTargetId, onCredentialRequired,
    workspaceLoadGeneration]);
  const currentWorkspaceContext = useRef(workspaceContext);
  const currentCatalogRequest = useRef(null);
  useLayoutEffect(() => {
    currentWorkspaceContext.current = workspaceContext;
    return () => { currentWorkspaceContext.current = null; };
  }, [workspaceContext]);
  const [tab, setTab] = useState(initialTab);
  const [loadedWorkspace, setLoadedWorkspace] = useState(null);
  // Hide a previous context's actionable forms during render, before effects
  // clear selection or a replacement bootstrap response arrives.
  const workspace = loadedWorkspace?.context === workspaceContext ?
    loadedWorkspace.value : null;
  const [source, setSource] = useState('');
  const [notebookOpen, setNotebookOpen] = useState(false);
  const [notebookMounted, setNotebookMounted] = useState(false);
  const [notebookDirty, setNotebookDirty] = useState(false);
  const [notebookExecutedSource, setNotebookExecutedSource] = useState(null);
  const [languageProfile, setLanguageProfile] = useState('');
  const [parameterSource, setParameterSource] = useState('{}');
  const [mysqlAttributeSource, setMySQLAttributeSource] = useState('{}');
  const [maximumRows, setMaximumRows] = useState('1000');
  const [bufferRows, setBufferRows] = useState(500);
  const [connectionInfoOpen, setConnectionInfoOpen] = useState(false);
  const [queryStreamActive, setQueryStreamActive] = useState(false);
  const [clientSqlDialect, setClientSqlDialect] = useState(3);
  const [historySensitive, setHistorySensitive] = useState(false);
  const [historyNotice, setHistoryNotice] = useState('');
  const [profileConfirmed, setProfileConfirmed] = useState(false);
  const [profileReport, setProfileReport] = useState(null);
  const [statisticsEnabled, setStatisticsEnabled] = useState(false);
  const [queryStatistics, setQueryStatistics] = useState(null);
  const [fetchObservation, setFetchObservation] = useState(null);
  const [scriptResult, setScriptResult] = useState(null);
  const [firebirdPlan, setFirebirdPlan] = useState(null);
  const [nativePage, setNativePage] = useState(null);
  const [requestedPlan, setRequestedPlan] = useState(false);
  const [mysqlAnalyzeRequested, setMySQLAnalyzeRequested] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [occurrenceId, setOccurrenceId] = useState(null);
  const [rendered, setRendered] = useState(null);
  const [resultHistory, setResultHistory] = useState([]);
  const [resultPresentation, setResultPresentation] = useState('native');
  const [queryPollingPaused, setQueryPollingPaused] = useState(false);
  const [querySessionBlocked, setQuerySessionBlocked] = useState(false);
  const [hadUncommittedTransaction, setHadUncommittedTransaction] = useState(false);
  const shell = useProjectShell();
  const instanceScope = useProjectInstanceScope();
  const inShell = Boolean(shell && instanceScope?.instanceId);
  const [transaction, setTransaction] = useState(null);
  const [sessionAutocommit, setSessionAutocommit] = useState(null);
  const managedAutocommit = languageProfile === 'postgresql-sql' ||
    (['mysql-sql', 'mariadb-sql'].includes(languageProfile) && workspace?.languages?.find(
      item => item.language_profile === languageProfile)?.transaction_actions?.includes('autocommit_on'));
  const diagnosticPolicyUnknown = ['mysql-sql', 'mariadb-sql'].includes(languageProfile) &&
    transaction?.provider_payload?.connection_usable === true &&
    transaction?.provider_payload?.status_current === false;
  const sessionPolicyUnknown = managedAutocommit &&
    Boolean(sessionId) && sessionAutocommit === null && !diagnosticPolicyUnknown;
  const observeTransaction = (observation) => {
    setTransaction(observation);
    const policy = observation.provider_payload?.autocommit;
    setSessionAutocommit(typeof policy === 'boolean' ? policy : null);
    if (observation.provider_payload?.session_reuse_blocked) setQuerySessionBlocked(true);
  };
  const [selectedResource, setSelectedResource] = useState(null);
  // A verified object can be outside the visible page after a mutation.
  // Bind that observation to the cache generation, not page membership.
  const selectedObservationRef = useRef(null);
  const [selectedOperationId, setSelectedOperationId] = useState(
    initialContext.operation_id || ''
  );
  const [selectedResourceKind, setSelectedResourceKind] = useState(
    initialContext.resource_kind || ''
  );
  const [resourcePage, setResourcePage] = useState(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState(null);
  const querySessionIdRef = useRef(null);
  const querySessionOpeningRef = useRef(null);
  const firebirdTxActivityRef = useRef(false);
  useModalCloseGuard(async () => {
    if (occurrenceId || (busy && (sessionId || querySessionOpeningRef.current))) {
      setError(gettext('Wait for the current query request to finish, or cancel the running query before closing this workspace.'));
      return false;
    }
    if (querySessionOpeningRef.current) await querySessionOpeningRef.current.catch(() => {});
    const closingSession = querySessionIdRef.current;
    if (!closingSession) return true;
    if (
      languageProfile === 'firebird-sql' &&
      firebirdTxActivityRef.current &&
      !querySessionBlocked
    ) {
      const decision = await promptAbandonUncommittedWork({
        surfaceTitle: workspace?.endpoint?.display_name || gettext('Firebird SQL'),
        isFirebird: true,
      });
      if (decision === 'cancel') {
        return false;
      }
      setBusy(true);
      try {
        if (decision === 'yes') {
          await post({
            action: 'transaction_action',
            session_id: closingSession,
            transaction_action: 'rollback',
            database_target_id: queryDatabaseTargetId,
          }).catch(() => {});
          firebirdTxActivityRef.current = false;
        } else if (decision === 'no') {
          await post({
            action: 'transaction_action',
            session_id: closingSession,
            transaction_action: 'commit',
            database_target_id: queryDatabaseTargetId,
          });
          firebirdTxActivityRef.current = false;
          onCatalogMutated?.({transactionAction: 'commit'});
        }
      } catch (txError) {
        setError(errorMessage(txError));
        setBusy(false);
        return false;
      }
    }
    setBusy(true);
    try {
      await post({action: 'close_session', session_id: closingSession,
        database_target_id: queryDatabaseTargetId});
      querySessionIdRef.current = null;
      firebirdTxActivityRef.current = false;
      setSessionId(null);
      setSessionAutocommit(null);
      setTransaction(null);
      return true;
    } catch (requestError) {
      setError(errorMessage(requestError));
      return false;
    } finally {
      setBusy(false);
    }
  });
  useEffect(() => {
    let active = true;
    setBusy(true);
    setError(null);
    setLoadedWorkspace(null);
    setScriptResult(null);
    setProfileConfirmed(false);
    setProfileReport(null);
    setQueryStatistics(null);
    setHistoryNotice('');
    setFirebirdPlan(null);
    setNativePage(null);
    setRequestedPlan(false);
    setResourcePage(null);
    setLoadingMore(false);
    setSelectedResource(null);
    selectedObservationRef.current = null;
    setTab(initialTab);
    setSelectedOperationId(initialContext.operation_id || '');
    setSelectedResourceKind(initialContext.resource_kind || '');
    const requestedIdentity = initialContext.resource_id ||
      initialContext.parent_resource_id;
    const requestedObject = requestedIdentity || initialContext.native_object_id;
    const localProfile = isProviderRegistrationWorkspace(initialTab, initialContext);
    const load = localProfile ? api.post(endpointUrl, {
      action: 'endpoint_profile_read',
    }) : api.get(endpointUrl);
    load.then(async (response) => {
      if (!active) return;
      const workspaceValue = response.data.data;
      if (localProfile) {
        setLoadedWorkspace({context: workspaceContext, value: workspaceValue});
        setBusy(false);
        return;
      }
      let page = workspaceValue?.resource_page || null;
      // Native Explorer discovery has a separate cache. Resolve its OID against
      // a fresh authorized snapshot, never a prior workspace's dropped objects.
      if (initialContext.native_object_id !== undefined) {
        const refreshed = await api.post(endpointUrl, {
          action: 'resource_refresh', request: {
            generation: page?.generation,
            database_target_id: queryDatabaseTargetId,
          },
        });
        if (!active) return;
        page = refreshed.data.data;
      }
      let resources = [...(page?.items || [])];
      let requestedResource = resources.find(
        (item) => requestedAdministrationResource(item, initialContext)
      );
      while (!requestedResource && page?.next_cursor &&
             requestedObject) {
        const nextResponse = await api.post(endpointUrl, {
          action: 'resource_page', request: {
            continuation: page.next_cursor,
            generation: page.generation,
            ...(initialContext.database_target_id ? {
              database_target_id: initialContext.database_target_id,
            } : {}),
          },
        });
        if (!active) return;
        const next = nextResponse.data.data;
        if (next.generation !== page.generation) {
          throw new Error(gettext(
            'Provider objects changed while resolving the selected object.'
          ));
        }
        resources = [...resources, ...(next.items || [])];
        page = {...next, items: resources};
        requestedResource = resources.find(
          (item) => requestedAdministrationResource(item, initialContext)
        );
      }
      const registeredDatabaseTarget = (!initialContext.resource_kind ||
        initialContext.resource_kind === 'database') &&
        requestedIdentity === queryDatabaseTargetId &&
        workspaceValue?.database_targets?.targets?.some((target) =>
          target.target_id === requestedIdentity);
      if (!requestedResource && requestedIdentity && registeredDatabaseTarget) {
        const kindMatches = resources.filter((item) =>
          item.resource_kind === 'database'
        );
        // A database-target UUID identifies the retained connection route,
        // not the provider-native database resource.  Resolve it only when
        // this connected route exposes one unambiguous object of the kind
        // requested by the provider context action.
        if (kindMatches.length === 1) [requestedResource] = kindMatches;
      }
      // Connection properties/query workspaces can address a registered
      // database without requesting a native catalog object. That authority
      // comes from the retained-target catalog, never another object kind.
      if (requestedObject && !requestedResource &&
          !(registeredDatabaseTarget && !initialContext.resource_kind)) {
        throw new Error(gettext('The requested provider object is unavailable. Refresh the navigator and select it again.'));
      }
      setLoadedWorkspace({context: workspaceContext, value: workspaceValue});
      setResourcePage(page);
      if (requestedResource) setSelectedResource(requestedResource);
      const language = workspaceValue?.languages?.[0];
      setLanguageProfile(language?.language_profile || '');
      setSource(defaultSource(language));
      setParameterSource(defaultParameterSource(language));
      setBusy(false);
    }).catch((requestError) => {
      if (!active) return;
      if (!localProfile && requestError?.response?.status === 401 &&
          typeof onCredentialRequired === 'function') {
        onCredentialRequired(() => {
          setWorkspaceLoadGeneration((generation) => generation + 1);
        });
        return;
      }
      setError(errorMessage(requestError));
      setBusy(false);
    });
    return () => { active = false; };
  }, [workspaceContext]);

  const post = useCallback((payload) => {
    const scopedPayload = queryDatabaseTargetId &&
      DATABASE_SCOPED_REQUEST_ACTIONS.has(payload.action) ? {
        ...payload,
        request: {
          ...(payload.request || {}),
          database_target_id: queryDatabaseTargetId,
        },
      } : queryDatabaseTargetId &&
      DATABASE_SCOPED_TOP_LEVEL_ACTIONS.has(payload.action) &&
      payload.database_target_id === undefined ? {
          ...payload,
          database_target_id: queryDatabaseTargetId,
        } : payload;
    const submit = () => api.post(endpointUrl, scopedPayload)
      .then((response) => response.data.data);
    return submit().catch((requestError) => {
      if (requestError?.response?.status !== 401 ||
          typeof onCredentialRequired !== 'function') {
        throw requestError;
      }
      return new Promise((resolve, reject) => {
        onCredentialRequired(() => submit().then(resolve).catch(reject));
      });
    });
  }, [api, endpointUrl, onCredentialRequired, queryDatabaseTargetId]);

  // Browse data: a request for this connection names a resource; its
  // provider builds the text that reads it, and the editor shows it
  // (LanguageSourceEditor). Nothing is run.
  const sourceRequest = useSQLSourceRequest(endpointUrl);
  const [selectRequest, setSelectRequest] = useState(null);
  // Visual SQL builder (owner direction 2026-11-06, option b): offered when
  // the engine declares it; its query reaches the editor the way Browse
  // data does, so typed text is replaced only after confirmation.
  const [builderOpen, setBuilderOpen] = useState(false);
  const builderInserts = useRef(0);
  const insertBuiltQuery = ({source: built, languageProfile: builtProfile}) => {
    builderInserts.current += 1;
    const languageTitle = (workspace?.languages || []).find((item) =>
      item.language_profile === builtProfile)?.title;
    setSelectRequest({source: built, languageProfile: builtProfile, languageTitle,
      nonce: `sql-builder:${builderInserts.current}`, what: 'the built query',
      retry: 'build the query again'});
  };
  // Taking a request removes it, which re-runs this effect; the request it
  // started must still land, so it is matched by nonce, not by cleanup.
  const handledSourceRequest = useRef(null);
  const workspaceMounted = useRef(true);
  useEffect(() => () => {workspaceMounted.current = false;}, []);
  useEffect(() => {
    if (!sourceRequest || !workspace || handledSourceRequest.current === sourceRequest.nonce) return;
    const nonce = sourceRequest.nonce;
    handledSourceRequest.current = nonce;
    takeSQLSourceRequest(endpointUrl, nonce);
    const latest = () => workspaceMounted.current && handledSourceRequest.current === nonce;
    if (typeof sourceRequest.sql === 'string') {
      const requestedDialect = sourceRequest.dialect || languageProfile;
      const languageTitle = (workspace.languages || []).find((item) =>
        item.language_profile === requestedDialect)?.title;
      setSelectRequest({
        source: sourceRequest.sql,
        languageProfile: requestedDialect,
        languageTitle,
        nonce,
        what: sourceRequest.title || 'the BI question SQL',
        retry: 'open the SQL again',
      });
      return;
    }
    // The editor's active dialect lets a provider with several languages
    // write in the one in use; client_sql_dialect matters only where the
    // provider's language has dialects.
    post({action: 'browse_source', request: {resource_id: sourceRequest.resource_id,
      language_profile: languageProfile, client_sql_dialect: clientSqlDialect,
      ...(sourceRequest.script ? {script: sourceRequest.script} : {})}})
      .then((browse) => {
        if (!latest()) return;
        const languageTitle = (workspace.languages || []).find((item) =>
          item.language_profile === browse?.language_profile)?.title;
        setSelectRequest({source: browse?.source, languageProfile: browse?.language_profile,
          languageTitle, nonce});
      })
      .catch((requestError) => {if (latest()) setError(requestError.message);});
  }, [sourceRequest?.nonce, Boolean(workspace)]);

  useEffect(() => {
    querySessionIdRef.current = sessionId;
  }, [sessionId]);

  useEffect(() => () => {
    if (!querySessionIdRef.current) return;
    post({
      action: 'close_session', session_id: querySessionIdRef.current,
      database_target_id: queryDatabaseTargetId,
    }).catch(() => {});
    querySessionIdRef.current = null;
  }, [post, queryDatabaseTargetId]);

  const acceptRendered = useCallback((value) => {
    setRendered(value);
    const resultId = value?.descriptor?.result_id;
    if (!resultId) return;
    setResultHistory((current) => [
      ...current.filter((item) => item.descriptor?.result_id !== resultId),
      value,
    ].slice(-10));
  }, []);

  useEffect(() => {
    if (selectedResource && !resourcePage?.items?.some((item) =>
      item.resource_id === selectedResource.resource_id) && !(
      selectedObservationRef.current?.resourceId === selectedResource.resource_id &&
      selectedObservationRef.current?.generation === resourcePage?.generation)) {
      setSelectedResource(null);
    }
  }, [resourcePage, selectedResource]);

  const beginCatalogRequest = () => {
    if (currentWorkspaceContext.current !== workspaceContext) return null;
    const request = {context: workspaceContext};
    currentCatalogRequest.current = request;
    setLoadingMore(true);
    setError(null);
    return request;
  };
  const isCurrentCatalogRequest = (request) => request &&
    currentWorkspaceContext.current === request.context &&
    currentCatalogRequest.current === request;

  const loadMoreResources = async () => {
    if (!resourcePage?.next_cursor) return;
    const request = beginCatalogRequest();
    if (!request) return;
    try {
      const next = await post({
        action: 'resource_page', request: {
          continuation: resourcePage.next_cursor,
          generation: resourcePage.generation,
        },
      });
      if (!isCurrentCatalogRequest(request)) return;
      if (next.generation !== resourcePage.generation) {
        throw new Error(gettext(
          'Provider objects changed while paging. Reopen the workspace.'
        ));
      }
      setResourcePage({
        ...next,
        items: [...(resourcePage.items || []), ...(next.items || [])],
      });
    } catch (requestError) {
      if (isCurrentCatalogRequest(request)) setError(errorMessage(requestError));
    } finally {
      if (isCurrentCatalogRequest(request)) setLoadingMore(false);
    }
  };

  const refreshResources = async () => {
    if (!resourcePage?.generation) return;
    const request = beginCatalogRequest();
    if (!request) return;
    try {
      const refreshed = await post({
        action: 'resource_refresh', request: {
          generation: resourcePage.generation,
        },
      });
      if (!isCurrentCatalogRequest(request)) return;
      setResourcePage(refreshed);
      setSelectedResource(null);
    } catch (requestError) {
      if (isCurrentCatalogRequest(request)) setError(errorMessage(requestError));
    } finally {
      if (isCurrentCatalogRequest(request)) setLoadingMore(false);
    }
  };

  const reloadResources = async () => {
    const request = beginCatalogRequest();
    if (!request) return;
    try {
      const refreshed = await post({
        action: 'resource_page', request: {},
      });
      if (!isCurrentCatalogRequest(request)) return;
      setResourcePage(refreshed);
      setSelectedResource(null);
    } catch (requestError) {
      if (isCurrentCatalogRequest(request)) setError(errorMessage(requestError));
    } finally {
      if (isCurrentCatalogRequest(request)) setLoadingMore(false);
    }
  };

  const reloadAfterAdministration = async ({targetResource, operationId, result}) => {
    if (targetResource?.extensions?.cdeadmin?.service_scope_only) return;
    if (result?.provider_result?.staged_in_provider_session === true) return;
    const request = beginCatalogRequest();
    if (!request) return;
    const resourceId = administrationResourceId(targetResource, result);
    try {
      const refreshed = await post({action: 'resource_page', request: {}});
      if (!isCurrentCatalogRequest(request)) return;
      if (!refreshed?.generation || !Array.isArray(refreshed.items)) {
        throw new Error(gettext('The refreshed provider catalog is unavailable.'));
      }
      // Applying invalidates the old generation. Never refresh/inspect against it.
      let nextSelected = null;
      try {
        if (targetResource && operationId !== 'drop') {
          nextSelected = refreshed.items.find((item) =>
            item.resource_id === resourceId);
          if (!nextSelected) {
            // The provider cache includes objects outside the first visible page.
            nextSelected = await post({action: 'resource_inspect', request: {
              resource_id: resourceId,
              generation: refreshed.generation,
            }});
          }
        }
      } finally {
        if (isCurrentCatalogRequest(request)) {
          selectedObservationRef.current = nextSelected ? {
            resourceId: nextSelected.resource_id, generation: refreshed.generation,
          } : null;
          setResourcePage(refreshed);
          setSelectedResource(nextSelected);
          onCatalogMutated?.({targetResource, operationId, result});
        }
      }
    } catch (requestError) {
      // Discard obsolete UI work, not the original native operation. Current
      // reload failures still reach the owning editor's no-replay warning.
      if (isCurrentCatalogRequest(request)) throw requestError;
    } finally {
      if (isCurrentCatalogRequest(request)) setLoadingMore(false);
    }
  };

  const ensureSession = useCallback(async () => {
    if (querySessionOpeningRef.current) return querySessionOpeningRef.current;
    if (querySessionIdRef.current) return querySessionIdRef.current;
    const opening = (async () => {
      const language = languageProfile;
      if (!language) throw new Error(gettext('No query language is available.'));
      const opened = await post({
        action: 'open_session', language_profile: language,
        database_target_id: queryDatabaseTargetId,
      });
      querySessionIdRef.current = opened.session_id;
      try {
        if (language === 'postgresql-sql' || (['mysql-sql', 'mariadb-sql'].includes(language) && managedAutocommit)) {
          const observed = await post({action: 'transaction', session_id: opened.session_id,
            database_target_id: queryDatabaseTargetId});
          setTransaction(observed);
          const policy = observed.provider_payload?.autocommit;
          setSessionAutocommit(typeof policy === 'boolean' ? policy : null);
          if (typeof policy !== 'boolean' || observed.provider_payload?.session_reuse_blocked) {
            throw new Error(gettext('Refresh the native transaction state before executing.'));
          }
        }
        return opened.session_id;
      } finally {
        // Publish the session with its initial policy observation. An interim
        // unknown-policy render invalidates the completion that opened it.
        // Failed observations still expose the session for explicit refresh.
        setSessionId(opened.session_id);
      }
    })();
    querySessionOpeningRef.current = opening;
    try { return await opening; }
    finally { if (querySessionOpeningRef.current === opening) querySessionOpeningRef.current = null; }
  }, [languageProfile, managedAutocommit, post, queryDatabaseTargetId]);

  const poll = useCallback(async (id) => {
    setBusy(true);
    setError(null);
    try {
      const response = await post({
        action: 'poll', occurrence_id: id, buffer_rows: bufferRows,
        database_target_id: queryDatabaseTargetId,
      });
      const opensearch = response.occurrence?.result?.extensions?.opensearch?.payload;
      const searchsql = response.occurrence?.result?.extensions?.opensearch_sql_ppl?.payload;
      const milvus = response.occurrence?.result?.extensions?.milvus?.payload;
      const neo4j = response.occurrence?.result?.extensions?.neo4j?.payload;
      const influxdb = response.occurrence?.result?.extensions?.influxdb?.payload;
      const clickhouse = response.occurrence?.result?.extensions?.clickhouse?.payload;
      const mongodb = response.occurrence?.result?.extensions?.mongodb?.payload;
      const redis = response.occurrence?.result?.extensions?.redis?.payload;
      const tikv = response.occurrence?.result?.extensions?.tikv?.payload;
      const foundation = response.occurrence?.result?.extensions?.foundationdb?.payload;
      const cassandra = response.occurrence?.result?.extensions?.cassandra?.payload;
      const ignite = response.occurrence?.result?.extensions?.apache_ignite?.payload;
      const immudb = response.occurrence?.result?.extensions?.immudb?.payload;
      const xtdb = response.occurrence?.result?.extensions?.xtdb?.payload;
      const dolt = response.occurrence?.result?.extensions?.dolt?.payload;
      const vitess = response.occurrence?.result?.extensions?.vitess?.payload;
      const tidb = response.occurrence?.result?.extensions?.tidb?.payload;
      const ycql = languageProfile === 'ycql' && response.occurrence?.result?.extensions?.yugabytedb?.payload;
      const ysql = languageProfile === 'ysql' && response.occurrence?.result?.extensions?.yugabytedb?.payload;
      const cockroach = response.occurrence?.result?.extensions?.cockroachdb?.payload;
      const duck = response.occurrence?.result?.extensions?.duckdb?.payload;
      const sqlite = response.occurrence?.result?.extensions?.sqlite?.payload;
      const postgres = response.occurrence?.result?.extensions?.postgresql?.payload;
      const maria = response.occurrence?.result?.extensions?.mariadb?.payload;
      const mysql = response.occurrence?.result?.extensions?.mysql?.payload
        || response.occurrence?.result?.extensions?.mariadb?.payload || postgres || sqlite || duck || cockroach || ysql || ycql || tidb || vitess || dolt || xtdb || immudb || ignite || cassandra || foundation || tikv || redis || mongodb || clickhouse || influxdb || neo4j || milvus || opensearch || searchsql;
      if (mysql?.has_page) setNativePage(mysql);
      else if ((postgres || (['mysql-sql', 'mariadb-sql'].includes(languageProfile) && mysql)) && (mysql?.statement_metrics || mysql?.error)) {
        setNativePage(previous => ({...previous,
          statement_metrics: mysql.statement_metrics || previous?.statement_metrics,
          error: mysql.error}));
      }
      if (cassandra?.local_delivery_stopped) {
        setError(gettext('Cassandra result delivery stopped locally. This does not confirm server cancellation or rollback; dispatched mutations may have completed.'));
      }
      if (ycql?.local_delivery_stopped) {
        setError(gettext('YCQL result delivery stopped locally. This does not confirm server cancellation or rollback; dispatched mutations may have completed.'));
      }
      if (mysql ? mysql.has_page : response.occurrence?.result?.complete !== false) {
        acceptRendered(response.rendered_result);
      }
      if (mysql?.error) {
        setError((searchsql ? gettext('OpenSearch SQL/PPL query did not complete.') : opensearch ? gettext('OpenSearch query did not complete.') : milvus ? gettext('Milvus query did not complete.') : neo4j ? gettext('Neo4j query did not complete.') : influxdb ? gettext('InfluxDB query did not complete.') : clickhouse ? gettext('ClickHouse query did not complete.') : mongodb ? gettext('MongoDB query did not complete.') : redis ? gettext('Redis operation did not complete.') : tikv ? gettext('TiKV operation did not complete.') : foundation ? gettext('FoundationDB operation did not complete.') : cassandra ? gettext('Cassandra query did not complete.') : ignite ? gettext('Ignite query did not complete.') : immudb ? gettext('immudb query did not complete.') : xtdb ? gettext('XTDB query did not complete.') : dolt ? gettext('Dolt query did not complete.') : vitess ? gettext('Vitess query did not complete.') : tidb ? gettext('TiDB query did not complete.') : ycql ? gettext('YugabyteDB YCQL query did not complete.') : ysql ? gettext('YugabyteDB YSQL query did not complete.') : cockroach ? gettext('CockroachDB query did not complete.') : duck ? gettext('DuckDB query did not complete.') : sqlite ? gettext('SQLite query did not complete.') : postgres ? gettext('PostgreSQL query did not complete.') : maria ? gettext('MariaDB query did not complete.') : gettext('MySQL query did not complete.')) + ' ' +
          [mysql.error.type, mysql.error.errno, mysql.error.sqlstate,
            mysql.error.sqlite_errorcode, mysql.error.sqlite_errorname, mysql.error.native_code]
            .filter(value => value !== undefined).join(' '));
      }
      if (mysql?.session_reuse_blocked) {
        setQuerySessionBlocked(true);
        setError((searchsql ? gettext('OpenSearch SQL/PPL outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : opensearch ? gettext('OpenSearch outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : milvus ? gettext('Milvus outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : neo4j ? gettext('Neo4j outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : influxdb ? gettext('InfluxDB outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : clickhouse ? gettext('ClickHouse outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : mongodb ? gettext('MongoDB outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : redis ? gettext('Redis outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : tikv ? gettext('TiKV outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : foundation ? gettext('FoundationDB outcome is unknown. Do not replay the command. Close this session and explicitly reconnect.') : cassandra ? gettext('Cassandra connection state is unknown. Do not replay the command. Close this session and explicitly reconnect.') : ignite ? gettext('Ignite connection state is unknown. Do not replay the command. Close this session and explicitly reconnect.') : immudb ? gettext('immudb connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : xtdb ? gettext('XTDB connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : dolt ? gettext('Dolt connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : vitess ? gettext('Vitess connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : tidb ? gettext('TiDB connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : ycql ? gettext('YugabyteDB YCQL connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : ysql ? gettext('YugabyteDB YSQL connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : cockroach ? gettext('CockroachDB connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : duck ? gettext('DuckDB connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : sqlite ? gettext('SQLite connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : postgres ? gettext('PostgreSQL connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : maria ? gettext('MariaDB connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.') : gettext('MySQL connection state is unknown. Do not replay the statement. Close this query session and explicitly reconnect.')));
      }
      const native = response.occurrence?.result?.extensions?.firebird?.payload;
      setFetchObservation(native?.fetch_observation || null);
      setScriptResult(native?.script || null);
      setProfileReport(native?.profiling || null);
      setQueryStatistics(native?.query_statistics || null);
      if (native?.statement_metrics) setNativePage(native);
      setFirebirdPlan(native?.query_plan || null);
      if (native?.error) {
        const codes = (native.error.native_status_codes || []).join(', ');
        setError(gettext('Firebird query did not complete.') +
          (codes ? ' ' + gettext('Native status codes:') + ' ' + codes : ''));
      }
      if (native?.session_reuse_blocked || native?.reconnect_required) {
        setQuerySessionBlocked(true);
        if (native.had_uncommitted_transaction || sessionAutocommit === false) {
          setHadUncommittedTransaction(true);
        }
        const reason = native.session_reuse_blocked_reason;
        if (native.had_uncommitted_transaction) {
          setError(gettext('Connection dropped while an uncommitted transaction was open. Uncommitted work was rolled back by the engine. Confirm reconnect to open a clean session.'));
        } else if (reason === 'result_cleanup_failed') {
          setError(gettext('Firebird result cleanup failed. Do not replay the statement. Close this query session and explicitly reconnect.'));
        } else if (reason === 'cancellation_state_unknown' || native.cancel_cleanup_error_type) {
          setError(gettext('Firebird cancellation state is unknown. Close this query session and explicitly reconnect.'));
        } else {
          setError(gettext('This Firebird query session cannot be reused. Close it and explicitly reconnect.'));
        }
      }
      if (['mysql-sql', 'mariadb-sql'].includes(languageProfile) && managedAutocommit && response.occurrence?.operation?.terminal) {
        setSessionAutocommit(null);
        try {
          const observed = await post({action: 'transaction', session_id: querySessionIdRef.current,
            database_target_id: queryDatabaseTargetId});
          setTransaction(observed);
          const policy = observed.provider_payload?.autocommit;
          setSessionAutocommit(typeof policy === 'boolean' ? policy : null);
        } catch {
          setTransaction(null);
        }
      }
      setQueryPollingPaused(Boolean(mysql?.has_page));
      const isTerminal = Boolean(response.occurrence?.operation?.terminal);
      setOccurrenceId(isTerminal ? null : id);
      if (isTerminal && inShell && shell?.focusedId && shell.focusedId !== instanceScope?.instanceId && typeof window !== 'undefined') {
        const hasErr = Boolean(mysql?.error || native?.error || mysql?.session_reuse_blocked || native?.session_reuse_blocked);
        window.dispatchEvent(new CustomEvent('scratchrobin:instance-notification', {
          detail: {
            instanceId: instanceScope.instanceId,
            appId: 'sql-editor',
            title: workspace?.endpoint?.display_name || gettext('SQL Editor'),
            message: hasErr ? gettext('Background query failed') : gettext('Background query finished'),
            status: hasErr ? 'error' : 'success',
          },
        }));
      }
    } catch (requestError) {
      setQueryPollingPaused(true);
      const errMsg = errorMessage(requestError);
      setError(errMsg);
      if (inShell && shell?.focusedId && shell.focusedId !== instanceScope?.instanceId && typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('scratchrobin:instance-notification', {
          detail: {
            instanceId: instanceScope.instanceId,
            appId: 'sql-editor',
            title: workspace?.endpoint?.display_name || gettext('SQL Editor'),
            message: errMsg || gettext('Background query failed'),
            status: 'error',
          },
        }));
      }
    } finally {
      setBusy(false);
    }
  }, [acceptRendered, bufferRows, inShell, instanceScope?.instanceId, languageProfile, managedAutocommit, post, queryDatabaseTargetId, sessionAutocommit, shell?.focusedId, workspace?.endpoint?.display_name]);

  useEffect(() => {
    if (!workspace?.languages?.some(item => item.language_profile === languageProfile) ||
        !occurrenceId || busy || queryPollingPaused) return undefined;
    const timer = setTimeout(() => poll(occurrenceId), 400);
    return () => clearTimeout(timer);
  }, [languageProfile, occurrenceId, busy, queryPollingPaused, poll, workspace]);

  const execute = async (executionSource=source, presentation='native', sessionCommand=false, scriptMode=false, planMode=false, profileMode=false, analyzeRequested=false, notebookRun=false) => {
    if (querySessionBlocked || scriptLocked || queryStreamActive) return;
    if (!Number.isInteger(bufferRows) || bufferRows < 1 || bufferRows > 500) {
      setError(gettext('Result buffer rows must be an integer from 1 to 500.')); return;
    }
    if (sessionCommand && (languageProfile !== 'firebird-sql' || !sessionId || busy || occurrenceId)) return;
    setBusy(true);
    setError(null);
    setRendered(null);
    setNotebookExecutedSource(null);
    setFetchObservation(null);
    setScriptResult(null);
    setFirebirdPlan(null);
    setNativePage(null);
    setRequestedPlan(false);
    setResultPresentation(presentation);
    setRequestedPlan(presentation === 'plan');
    setMySQLAnalyzeRequested(languageProfile === 'mysql-sql' && presentation === 'plan' && analyzeRequested);
    setProfileReport(null);
    setQueryStatistics(null);
    try {
      let rowPolicy = {};
      if (languageProfile === 'firebird-sql' && !sessionCommand && !planMode) {
        if (!/^\d+$/.test(maximumRows) || Number(maximumRows) > 1000000) {
          throw new Error(gettext('Maximum fetched rows must be an integer from 0 to 1000000.'));
        }
        rowPolicy = {max_rows: Number(maximumRows) || null};
      }
      const parameters = notebookRun ? [] : sessionCommand || (planMode && languageProfile === 'firebird-sql') ? [] : JSON.parse(
        parameterSource || defaultParameterSource(activeLanguage));
      const expectsArray = sessionCommand || activeLanguage?.parameter_shape === 'array';
      const permitsEither = !sessionCommand && activeLanguage?.parameter_shape === 'object-or-array';
      if(permitsEither ? (!parameters || typeof parameters !== 'object') : expectsArray ? !Array.isArray(parameters) :
        (!parameters || typeof parameters !== 'object' || Array.isArray(parameters))) {
        throw new Error(permitsEither ? gettext('This provider requires a JSON parameter object or array.') : expectsArray ?
          gettext('This provider requires an ordered JSON parameter array.') :
          gettext('This provider requires a JSON parameter object.'));
      }
      if (scriptMode && parameters.length) throw new Error(gettext('Scripts do not accept parameter bindings. Clear the parameter array first.'));
      const attributes=languageProfile==='mysql-sql' && !sessionCommand && !notebookRun ? mysqlQueryAttributes(mysqlAttributeSource) : {};
      if(languageProfile === 'mysql-sql' && !sessionCommand && !scriptMode && !planMode && !Object.keys(parameters).length && !Object.keys(attributes).length) setNotebookExecutedSource({source: executionSource, context: endpointUrl + ':' + queryDatabaseTargetId});
      const activeSession = sessionCommand ? sessionId : await ensureSession();
      // A previous observation is no longer current once execution begins.
      setTransaction(null);
      if (
        languageProfile === 'firebird-sql' &&
        !planMode &&
        !profileMode &&
        sessionAutocommit !== true &&
        (scriptMode ||
          !/^\s*(?:--[^\n]*\n|\/\*[\s\S]*?\*\/\s*)*(?:SELECT|SHOW)\b/i.test(
            String(executionSource || '')
          ))
      ) {
        firebirdTxActivityRef.current = true;
      }
      const occurrence = await post({
        action: 'execute', session_id: activeSession, source: executionSource,
        parameters,
        ...(Object.keys(attributes).length ? {mysql_query_attributes:attributes} : {}),
        ...(scriptMode ? {script_mode: true} : {}),
        ...(planMode ? {plan_mode: true} : {}),
        ...(profileMode ? {profile_mode: true} : {}),
        ...(languageProfile === 'firebird-sql' && statisticsEnabled && !planMode && !scriptMode && !sessionCommand ? {statistics_mode: true} : {}),
        ...rowPolicy,
        ...(languageProfile === 'firebird-sql' ? {
          client_sql_dialect: sessionCommand ? 3 : clientSqlDialect,
        } : {}),
        ...(['firebird-sql', 'postgresql-sql', 'mysql-sql', 'mariadb-sql', 'duckdb-sql', 'sqlite-sql'].includes(languageProfile) ? {history_sensitive: historySensitive} : {}),
        database_target_id: queryDatabaseTargetId,
      });
      setHistoryNotice(occurrence.sql_history?.warning || '');
      setOccurrenceId(occurrence.occurrence_id);
      await poll(occurrence.occurrence_id);
      if (
        !planMode &&
        !profileMode &&
        !sessionCommand &&
        /\b(CREATE|ALTER|DROP|RECREATE|RENAME|COMMENT\s+ON)\b/i.test(String(executionSource || ''))
      ) {
        onCatalogMutated?.({source: executionSource});
      }
    } catch (requestError) {
      setError(errorMessage(requestError));
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!occurrenceId) return;
    setBusy(true);
    try {
      await post({
        action: 'cancel', occurrence_id: occurrenceId,
        database_target_id: queryDatabaseTargetId,
      });
      await poll(occurrenceId);
    } catch (requestError) {
      setError(errorMessage(requestError));
      setBusy(false);
    }
  };

  const refreshTransaction = async () => {
    setBusy(true);
    if (managedAutocommit) setSessionAutocommit(null);
    try {
      const activeSession = await ensureSession();
      observeTransaction(await post({
        action: 'transaction', session_id: activeSession,
        database_target_id: queryDatabaseTargetId,
      }));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  const controlTransaction = async (action) => {
    setBusy(true); setError(null);
    try {
      const activeSession = await ensureSession();
      const observation = await post({
        action: 'transaction_action', session_id: activeSession,
        transaction_action: action,
        database_target_id: queryDatabaseTargetId,
      });
      observeTransaction(observation);
      if (action === 'commit' || action === 'rollback') {
        firebirdTxActivityRef.current = false;
      }
      if (action === 'commit') {
        onCatalogMutated?.({transactionAction: action});
      }
    } catch (requestError) {
      if (managedAutocommit) setSessionAutocommit(null);
      setError(errorMessage(requestError));
    } finally { setBusy(false); }
  };

  const releaseQuerySession = async () => {
    if (querySessionOpeningRef.current) await querySessionOpeningRef.current.catch(() => {});
    const closingSession = querySessionIdRef.current;
    if (!closingSession) return;
    setBusy(true);
    setError(null);
    try {
      await post({
        action: 'close_session', session_id: closingSession,
        database_target_id: queryDatabaseTargetId,
      });
      querySessionIdRef.current = null;
      firebirdTxActivityRef.current = false;
      setSessionId(null);
      setSessionAutocommit(null);
      setScriptLocked(false);
      setScriptEditorGeneration(value => value + 1);
      setQuerySessionBlocked(false);
      setHadUncommittedTransaction(false);
      setTransaction(null); setRendered(null); setResultHistory([]);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  const reconnectQuerySession = async () => {
    const targetSession = querySessionIdRef.current;
    if (!targetSession) return;
    if (hadUncommittedTransaction && typeof window !== 'undefined' && typeof window.confirm === 'function') {
      const ok = window.confirm(
        gettext('An uncommitted transaction was lost when the connection dropped. Confirm reconnecting to a clean session?')
      );
      if (!ok) return;
    }
    setBusy(true);
    setError(null);
    try {
      await post({
        action: 'reconnect_session',
        session_id: targetSession,
        confirmed: true,
        database_target_id: queryDatabaseTargetId,
      });
      setQuerySessionBlocked(false);
      setHadUncommittedTransaction(false);
      setTransaction(null);
    } catch {
      try {
        await post({
          action: 'close_session',
          session_id: targetSession,
          database_target_id: queryDatabaseTargetId,
        }).catch(() => {});
        querySessionIdRef.current = null;
        setSessionId(null);
        setQuerySessionBlocked(false);
        setHadUncommittedTransaction(false);
        await ensureSession();
      } catch (retryError) {
        setError(errorMessage(retryError));
      }
    } finally {
      setBusy(false);
    }
  };

  const selectLanguage = async (profile) => {
    setBusy(true);
    setError(null);
    try {
      if (querySessionOpeningRef.current) await querySessionOpeningRef.current.catch(() => {});
      if (querySessionIdRef.current) {
        await post({
          action: 'close_session', session_id: querySessionIdRef.current,
          database_target_id: queryDatabaseTargetId,
        });
        querySessionIdRef.current = null;
      }
      setLanguageProfile(profile);
      setResultPresentation('native');
      const language = workspace?.languages?.find((item) =>
        item.language_profile === profile);
      setSource(defaultSource(language));
      setParameterSource(defaultParameterSource(language));
      setSessionId(null);
      setSessionAutocommit(null);
      setQuerySessionBlocked(false);
      setOccurrenceId(null);
      setRendered(null);
      setFetchObservation(null);
      setScriptResult(null);
      setFirebirdPlan(null);
      setNativePage(null);
      setRequestedPlan(false);
      setTransaction(null);
    } catch (requestError) {
      // The existing language and session remain owned until native release.
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  const [inspectorTarget, setInspectorTarget] = useState({section: initialContext.section});
  const openNativeObject = (resource, section='properties', member='') => {
    setSelectedResource(resource);setSelectedResourceKind(resource.resource_kind);
    setSelectedOperationId('inspect');setInspectorTarget({section, member});setTab('object');
  };

  const openResourceAdministration = (resource, operationId='inspect') => {
    if (resource) {
      setSelectedResource(resource);
      setSelectedResourceKind(resource.resource_kind);
    }
    setSelectedOperationId(operationId);
    setTab('administration');
  };

  const openDefinitionOwner = async (owner) => {
    const resource = await post({action: 'resource_inspect', request: {
      resource_id: owner.resource_id, generation: resourcePage?.generation,
    }});
    if (resource?.resource_id !== owner.resource_id ||
      resource?.resource_kind !== owner.resource_kind) {
      throw new Error(gettext('The owning object is unavailable in this catalog.'));
    }
    selectedObservationRef.current = {resourceId: resource.resource_id,
      generation: resourcePage?.generation};
    setSelectedResource(resource);
    setSelectedResourceKind(resource.resource_kind);
    setSelectedOperationId('inspect');
    setTab('object');
  };

  const activeLanguage = workspace?.languages?.find((item) =>
    item.language_profile === languageProfile) || workspace?.languages?.[0];
  const activePlanTemplates = queryPlanTemplates(activeLanguage);
  const queryRoute = workspace?.endpoint_registration?.primary_route?.configuration || {};
  const queryTarget = workspace?.database_targets?.targets?.find(target => target.target_id === queryDatabaseTargetId);
  useEffect(() => {
    if (workspace?.endpoint) labelSQLConnection(endpointUrl,
      `${workspace.endpoint.display_name || workspace.endpoint.endpoint_id} / ${queryTarget?.display_name || queryDatabaseTargetId || 'server'}`,
      workspace.endpoint.verified_runtime_family || workspace.endpoint.profile_id);
  }, [endpointUrl, workspace?.endpoint, queryTarget, queryDatabaseTargetId]);
  const bufferValid = Number.isInteger(bufferRows) && bufferRows >= 1 && bufferRows <= 500;


  const focusedDatabaseForm = initialTab === 'connections' && Boolean(
    initialContext.database_mode
  );
  const focusedServerForm = initialTab === 'connections' && Boolean(
    initialContext.server_mode
  );
  const composedWorkspace = initialContext.composition_mode === 'tabbed';
  const isNonRelationalDataModel = [
    'document', 'graph', 'data-structure-key-value',
    'time-series-analytic', 'vector-analytic', 'search-analytic',
    'search-document-analytic', 'columnar-analytic', 'wide-column',
    'bitemporal-document-relational',
  ].includes(workspace?.visual_admin?.model_family);
  const isDedicatedDataSurface = Boolean(
    inShell && tab === 'data' && !isNonRelationalDataModel
  );
  const isDedicatedSqlSurface = Boolean(inShell && tab === 'studio');
  const isDedicatedSurface = isDedicatedDataSurface || isDedicatedSqlSurface;
  const dedicatedSqlTargetResource = useMemo(() => {
    const items = resourcePage?.items || [];
    if (initialContext.resource_id) {
      const matched = items.find((r) => r.resource_id === initialContext.resource_id);
      if (matched) return matched;
      const fallbackName = initialContext.display_name ||
        String(initialContext.resource_id).split(':').pop() || 'Object';
      return {
        resource_id: initialContext.resource_id,
        resource_kind: initialContext.resource_kind || 'table',
        display_name: fallbackName,
        name: fallbackName,
      };
    }
    return selectedResource || null;
  }, [initialContext.display_name, initialContext.resource_id, initialContext.resource_kind, resourcePage?.items, selectedResource]);
  const dedicatedTargetResource = useMemo(() => {
    const items = resourcePage?.items || [];
    if (initialContext.resource_id) {
      const matched = items.find((r) => r.resource_id === initialContext.resource_id);
      if (matched) return matched;
      const fallbackName = initialContext.display_name ||
        String(initialContext.resource_id).split(':').pop() || 'Object';
      return {
        resource_id: initialContext.resource_id,
        resource_kind: initialContext.resource_kind || 'table',
        display_name: fallbackName,
        name: fallbackName,
      };
    }
    if (selectedResource && ['table', 'view', 'materialized-view'].includes(selectedResource.resource_kind)) {
      return selectedResource;
    }
    return items.find((r) => ['table', 'view', 'materialized-view'].includes(r.resource_kind)) || null;
  }, [initialContext.display_name, initialContext.resource_id, initialContext.resource_kind, resourcePage?.items, selectedResource]);

  useEffect(() => {
    if (!inShell || !instanceScope?.instanceId || !shell || tab === 'studio') return undefined;
    if (isDedicatedDataSurface) {
      if (composedWorkspace) {
        const composedTabs = [
          ['properties', gettext('Database Properties')],
          ['resources', gettext('Resource Explorer')],
          ['studio', gettext('Data Studio')],
          ['data', gettext('Edit Data')],
          ['administration', gettext('Administration')],
          ['operations', gettext('Operations & Health')],
          ...(['firebird-native', 'firebird-embedded'].includes(workspace?.endpoint?.profile_id)
            ? [['firebird-recovery', gettext('Prepared Transaction Recovery')]]
            : []),
          ['semantic', gettext('Cubes & Semantic Models')],
          ['movement', gettext('Import & Bulk')],
          ...((initialTab === 'connections' || workspace?.endpoint?.route_management_available)
            ? [['connections', gettext('Databases & Connections')]]
            : []),
        ];
        instanceScope.setSubsections({
          items: composedTabs.map(([id, label]) => ({
            id,
            label,
            hint: label,
            icon: resolveSectionIconKey(id, label),
            checked: id === tab,
          })),
          onSelect: (nextTab) => setTab(nextTab),
        });
      }
      return undefined;
    }
    const instId = instanceScope.instanceId;
    const pfx = `provider-ws.${instId}`;
    const regActions = [];
    const controls = [];
    const addAct = (suffix, icon, text, invoke, status = T_ACTION_STATUS.ENABLED) => {
      const id = `${pfx}.${suffix}`;
      regActions.push({
        id,
        icon,
        application: 'data-navigator',
        defaultText: text,
        defaultHint: text,
        focusScoped: true,
        status,
        target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke},
      });
      controls.push(id);
    };
    addAct('refresh', 'action.refresh', gettext('Refresh Catalog'), () => reloadResources());
    if (tab === 'data') {
      addAct('grid_load', 'action.execute', gettext('Load Rows'), () =>
        window.dispatchEvent(new CustomEvent('scratchrobin:provider-grid-action', {detail: {instanceId: instId, action: 'load'}}))
      );
      addAct('grid_edit', 'action.edit', gettext('Toggle Edit Mode'), () =>
        window.dispatchEvent(new CustomEvent('scratchrobin:provider-grid-action', {detail: {instanceId: instId, action: 'toggle_edit'}}))
      );
      addAct('grid_commit', 'action.commit', gettext('Commit Changes'), () =>
        window.dispatchEvent(new CustomEvent('scratchrobin:provider-grid-action', {detail: {instanceId: instId, action: 'commit'}}))
      );
      addAct('grid_rollback', 'action.rollback', gettext('Rollback Changes'), () =>
        window.dispatchEvent(new CustomEvent('scratchrobin:provider-grid-action', {detail: {instanceId: instId, action: 'rollback'}}))
      );
    }
    if (tab !== initialTab) {
      addAct('back', 'action.undo', gettext('Back'), () => setTab(initialTab));
    }
    regActions.forEach((a) => shell.actionsRegistry?.upsert?.(a));
    if (composedWorkspace) {
      const composedTabs = [
        ['properties', gettext('Database Properties')],
        ['resources', gettext('Resource Explorer')],
        ['studio', gettext('Data Studio')],
        ['data', gettext('Edit Data')],
        ['administration', gettext('Administration')],
        ['operations', gettext('Operations & Health')],
        ...(['firebird-native', 'firebird-embedded'].includes(workspace?.endpoint?.profile_id)
          ? [['firebird-recovery', gettext('Prepared Transaction Recovery')]]
          : []),
        ['semantic', gettext('Cubes & Semantic Models')],
        ['movement', gettext('Import & Bulk')],
        ...((initialTab === 'connections' || workspace?.endpoint?.route_management_available)
          ? [['connections', gettext('Databases & Connections')]]
          : []),
      ];
      instanceScope.setSubsections({
        items: composedTabs.map(([id, label]) => ({
          id,
          label,
          hint: label,
          icon: resolveSectionIconKey(id, label),
          checked: id === tab,
        })),
        onSelect: (nextTab) => setTab(nextTab),
      });
    }
    const endpointLabel = workspace?.endpoint?.display_name || workspace?.endpoint?.endpoint_id || '';
    shell.updateInstance?.(instId, {
      actions: regActions,
      ribbonTabs: [
        {
          id: `${pfx}.home`,
          label: gettext('Workspace'),
          groups: [{id: `${pfx}.actions`, label: gettext('Actions'), controls}],
        },
      ],
      ...(endpointLabel ? {statusText: `${endpointLabel} — ${tab}`} : {}),
    });
    return () => {
      regActions.forEach((a) => shell.actionsRegistry?.unregister?.(a.id));
    };
  }, [composedWorkspace, inShell, initialTab, instanceScope, isDedicatedDataSurface, tab, workspace?.endpoint?.display_name, workspace?.endpoint?.endpoint_id, workspace?.endpoint?.profile_id]);

  if (focusedServerForm) {
    return <ModalContent sx={{minWidth: 0}}>
      {error && <Alert severity="error">{error}</Alert>}
      {busy && !workspace && <Box p={3}><CircularProgress /></Box>}
      {workspace && <ServerProfileWorkspace
        registration={workspace.endpoint_registration}
        post={post} setError={setError}
        initialMode={initialContext.server_mode}
        onSaved={onEndpointProfileSaved}
        onRemoved={(result) => {
          onEndpointRemoved?.(result);
          closeModal();
        }} />}
      {!inShell && <ModalFooter><Button onClick={closeModal}>{gettext('Close')}</Button>
      </ModalFooter>}
    </ModalContent>;
  }

  if (focusedDatabaseForm) {
    return <ModalContent sx={{minWidth: 0}}>
      {error && <Alert severity="error">{error}</Alert>}
      {busy && !workspace && <Box p={3}><CircularProgress /></Box>}
      {workspace && <Box sx={{overflow: 'auto', flex: 1, minHeight: 0}}>
        <DatabaseTargetWorkspace
          initialCatalog={workspace.database_targets}
          visualCatalog={workspace.visual_admin}
          resources={resourcePage?.items || []}
          post={post} setError={setError}
          onRefresh={reloadResources}
          initialMode={initialContext.database_mode}
          initialTargetId={initialContext.resource_id}
          initialCreatePath={initialContext.recreate_empty_path || ''}
          onRecreateEmpty={onRecreateEmpty}
          onTargetCatalogChanged={onTargetCatalogChanged}
          approvedCreationRoot={workspace.endpoint_registration?.primary_route?.configuration?.database_create_root || ''}
          focused />
      </Box>}
      {!inShell && <ModalFooter><Button onClick={closeModal}>{gettext('Close')}</Button>
      </ModalFooter>}
    </ModalContent>;
  }

  return (
    <ModalContent>
      {composedWorkspace && !inShell && <Tabs value={tab}
        onChange={(_event, value) => setTab(value)}>
        <Tab value="properties" label={gettext('Database Properties')} />
        <Tab value="resources" label={gettext('Resource Explorer')} />
        <Tab value="studio" label={gettext('Data Studio')} />
        <Tab value="data" label={gettext('Edit Data')} />
        <Tab value="administration" label={gettext('Administration')} />
        <Tab value="operations" label={gettext('Operations & Health')} />
        {['firebird-native', 'firebird-embedded'].includes(workspace?.endpoint?.profile_id) &&
          <Tab value="firebird-recovery" label={gettext('Prepared Transaction Recovery')} />}
        <Tab value="semantic" label={gettext('Cubes & Semantic Models')} />
        <Tab value="movement" label={gettext('Import & Bulk')} />
        {(initialTab === 'connections' ||
          workspace?.endpoint?.route_management_available) &&
          <Tab value="connections"
            label={gettext('Databases & Connections')} />}
        {workspace?.visual_admin?.model_family === 'document' &&
          <Tab value="streams" label={gettext('Change streams')} />}
      </Tabs>}
      {!composedWorkspace && workspace && tab !== 'studio' && !isDedicatedDataSurface && <Box sx={{display: 'flex',
        alignItems: 'center', gap: 1, px: 2, py: 1,
        borderBottom: 1, borderColor: 'divider'}}>
        <Box component="strong">{{
          'metadata-search': gettext('Metadata Search'),
          'firebird-server-catalog': gettext('Registered Database Catalogs'),
          'firebird-events': gettext('Native Events'),
          'firebird-templates': gettext('Native Code Templates'),
          'firebird-test-data': gettext('Generate Test Data'),
          'postgresql-test-data': gettext('PostgreSQL Test Data'),
          'postgresql-large-object-files': gettext('PostgreSQL Large-object Files'),
          'mysql-test-data': gettext('MySQL Test Data'),
          'mariadb-test-data': gettext('MariaDB Test Data'),
          'mariadb-physical': gettext('MariaDB Physical Backups & Recovery'),
          'mariadb-archive-retention': gettext('MariaDB Archive Retention & Holds'),
          'mariadb-host': gettext('MariaDB Host Configuration & Service'),
          'mariadb-upgrade': gettext('MariaDB Server Upgrade'),
          'mariadb-galera': gettext('MariaDB Galera Cluster'),
          'mariadb-utilities': gettext('MariaDB 12.2.2 Host Utilities'),
          'duckdb-test-data': gettext('DuckDB Test Data'),
          'duckdb-copy': gettext('DuckDB Native COPY'),
          'duckdb-attachment': gettext('DuckDB Attachment'),
          'duckdb-extensions': gettext('DuckDB Extension Sources'),
          'firebird-isql': gettext('External Firebird ISQL'),
          object: gettext('Object Browser'),
          resources: gettext('Resource Explorer'),
          properties: gettext('Database Properties'),
          studio: gettext('Data Studio'),
          data: gettext('Edit Data'),
          administration: gettext('Administration'),
          'firebird-recovery': gettext('Prepared Transaction Recovery'),
          operations: gettext('Operations & Health'),
          semantic: gettext('Cubes & Semantic Models'),
          movement: gettext('Import & Bulk'),
          export: gettext('Export'),
          connections: gettext('Databases & Connections'),
          streams: gettext('Change streams'),
        }[tab]}</Box>
        {tab === 'administration' &&
          ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) &&
          <Button onClick={() => setTab('firebird-recovery')}>
            {gettext('Prepared Transaction Recovery')}</Button>}
        {tab !== initialTab && <Button size="small" sx={{ml: 'auto'}}
          onClick={() => setTab(initialTab)}>{gettext('Back')}</Button>}
      </Box>}
      {!isDedicatedSurface && <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 0.5}}>
        {workspace && tab !== 'studio' && ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) &&
        <Button onClick={() => setTab('metadata-search')}>{gettext('Search database metadata')}</Button>}
        {workspace && tab !== 'studio' && queryDatabaseTargetId && ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) &&
        <Button onClick={() => setTab('firebird-events')}>{gettext('Monitor database events')}</Button>}
        {workspace && tab === 'firebird-events' && <FirebirdEvents key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} />}
        {workspace && selectedResource && ['object', 'resources'].includes(tab) && ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) &&
        <Button onClick={() => setTab('firebird-templates')}>{gettext('Object code templates')}</Button>}
      </Box>}
      {workspace && (selectedResource || dedicatedSqlTargetResource) && tab === 'firebird-templates' && <FirebirdTemplates post={post}
        resource={selectedResource || dedicatedSqlTargetResource} generation={resourcePage?.generation} databaseTargetId={queryDatabaseTargetId}
        disabled={busy || !!occurrenceId || scriptLocked}
        onLoad={({source: renderedSource, parameters}) => {
          if (busy || occurrenceId || scriptLocked) return;
          setSource(renderedSource); setParameterSource(JSON.stringify(parameters)); setClientSqlDialect(3); setTab('studio');
        }} />}
      {workspace && queryDatabaseTargetId && ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) && tab === 'firebird-test-data' && <FirebirdTestData
        key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId}
        endpointId={String(workspace.endpoint?.endpoint_id || '')}
        languageProfile={languageProfile} resources={resourcePage?.items || []} />}
      {workspace && queryDatabaseTargetId && workspace.database_tool_tabs?.includes('postgresql-test-data') && tab === 'postgresql-test-data' && <PostgresqlTestData key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} />}
      {workspace && queryDatabaseTargetId && workspace.database_tool_tabs?.includes('postgresql-large-object-files') && tab === 'postgresql-large-object-files' && <PostgresqlLargeObjectFiles key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} endpointUrl={endpointUrl} />}
      {workspace && tab === 'firebird-isql' && <FirebirdIsql post={post}
        databaseTargetId={queryDatabaseTargetId} />}
      {workspace && tab === 'metadata-search' && <MetadataSearch
        targets={workspace.database_targets?.targets} post={post} onOpen={onOpenSearchResult} />}
      {workspace && tab === 'firebird-server-catalog' && ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) &&
        <FirebirdServerCatalog endpoint={workspace.endpoint} targets={workspace.database_targets?.targets || []} post={post} />}
      {!isDedicatedSurface && <FormReference formKey="workspace" />}
      {(error || (workspace && !isDedicatedSurface)) && <Box role="region" tabIndex={0}
        aria-label={gettext('Provider workspace status')}
        sx={{minHeight: 0, maxHeight: '40%', overflow: 'auto', flexShrink: 0}}>
        {error && <Alert severity="error">{error}</Alert>}
        {workspace && !isDedicatedSurface && <EngineContractStatus
          contract={workspace.engine_contracts} />}
        {workspace && !isDedicatedSurface && <GridActivationStatus hidePassed={tab === 'studio'} contract={workspace.grid_workspace} />}
      </Box>}
      {busy && !workspace && <Box p={3}><CircularProgress /></Box>}
      {workspace && tab === 'resources' && <NativeNavigation
        design={workspace.native_navigation} endpoint={workspace.endpoint}
        catalog={workspace.visual_admin} resources={resourcePage?.items || []}
        onOpen={openNativeObject} onOperation={openResourceAdministration}
        onRefresh={refreshResources} />}
      {workspace && tab === 'resources' &&
        <TreeHandoff page={resourcePage} onLoadMore={loadMoreResources} onRefresh={refreshResources}
          loadingMore={loadingMore} />}
      {workspace && tab === 'properties' &&
        <DatabasePropertiesWorkspace endpoint={workspace.endpoint}
          databaseTargets={workspace.database_targets}
          resources={resourcePage?.items || []}
          targetId={initialContext.resource_id} />}
      {workspace && tab === 'firebird-recovery' &&
        ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) &&
        <FirebirdRecoveryGroup post={post} />}
      {workspace && FIREBIRD_ADMIN_TABS.includes(tab) &&
        renderFirebirdAdminWorkspace({
          tab,
          endpointUrl,
          databaseTargetId: queryDatabaseTargetId,
          initialContext,
        })}
      {workspace && MYSQL_ADMIN_TABS.includes(tab) &&
        renderMySQLAdminWorkspace({
          tab,
          endpointUrl,
          databaseTargetId: queryDatabaseTargetId,
        })}
      {workspace && MARIADB_ADMIN_TABS.includes(tab) && renderMariaDBAdminWorkspace({tab, endpointUrl, databaseTargetId: queryDatabaseTargetId})}
      {workspace && POSTGRESQL_ADMIN_TABS.includes(tab) && renderPostgresqlAdminWorkspace({tab, endpointUrl})}
      {workspace && SQLITE_ADMIN_TABS.includes(tab) && renderSqliteAdminWorkspace({tab, endpointUrl, databaseTargetId: queryDatabaseTargetId})}
      {workspace && DUCKDB_ADMIN_TABS.includes(tab) && renderDuckdbAdminWorkspace({tab, endpointUrl, databaseTargetId: queryDatabaseTargetId})}
      {/* Owner direction 2026-11-05: the connection details open from the
          toolbar's info button instead of a banner above the editor. */}
      {workspace && tab === 'studio' && <InfoDialog open={connectionInfoOpen}
        title={gettext('Connection details')} onClose={() => setConnectionInfoOpen(false)}
        size="medium" actions={<Button onClick={() => setConnectionInfoOpen(false)}>{gettext('Close')}</Button>}>
        <Box role="status" aria-label={gettext('SQL editor connection')} sx={{overflowWrap: 'anywhere'}}>
          <strong>{workspace.endpoint?.display_name || workspace.endpoint?.endpoint_id || gettext('Unnamed connection')}</strong>
          {queryRoute.host && <> ({queryRoute.host}{queryRoute.port ? `:${queryRoute.port}` : ''})</>}
          {' — '}{queryTarget?.display_name || queryTarget?.name || queryDatabaseTargetId || gettext('No database selected')}
          {' — '}{workspace.endpoint?.verified_runtime_family || workspace.endpoint?.profile_id}
          {' — '}{activeLanguage?.title || languageProfile}
          {languageProfile === 'firebird-sql' && ` / SQL ${clientSqlDialect}`}
          {' — '}{querySessionBlocked ? gettext('Session requires reconnect') : sessionId ? gettext('Session open') : gettext('Session not open')}
          <Box component="small" sx={{display: 'block'}}>
            {gettext('Connection')}: {workspace.endpoint?.endpoint_id}
            {queryDatabaseTargetId && <> · {gettext('Database')}: {queryDatabaseTargetId}</>}
          </Box>
        </Box>
      </InfoDialog>}
      {workspace && isDedicatedSqlSurface && (
        <SqlEditorSurface
          endpointLabel={
            [
              workspace.endpoint?.display_name || workspace.endpoint?.endpoint_id,
              queryTarget?.display_name || queryDatabaseTargetId,
            ].filter(Boolean).join(' / ')
          }
          engineId={workspace.endpoint?.verified_runtime_family || workspace.endpoint?.profile_id || 'relational'}
          languageProfile={languageProfile || workspace.languages?.[0]?.language_profile || ''}
          activeLanguage={activeLanguage}
          databaseTargetId={queryDatabaseTargetId}
          serverId={serverIdFromEndpointUrl(endpointUrl)}
          targetResource={dedicatedSqlTargetResource}
          resources={resourcePage?.items || []}
          initialScriptKind={
            initialContext.script_kind ||
            initialContext.generate_sql_kind ||
            initialContext.script ||
            (initialContext.browse_data ? 'select' : '')
          }
          initialSql={initialContext.initial_sql || (source && source !== defaultSource(activeLanguage) ? source : '')}
          initialQuickQueryId={initialContext.quick_query_id || ''}
          initialSessionToolsTab={initialContext.session_tools_tab || ''}
          post={post}
        />
      )}
      {workspace && !isDedicatedSqlSurface && <QueryToolFrame role="region"
        aria-label={gettext('Provider query workspace')}
        sx={{p: 0, flex: 1, display: tab === 'studio' ? 'flex' : 'none', flexDirection: 'column',
          minHeight: 0, minWidth: 0, overflow: 'auto'}}>
        <QueryToolToolbar aria-label="SQL execution toolbar">
          {queryDatabaseTargetId && notebookEngine(languageProfile) && <Button onClick={() => {setNotebookMounted(true); setNotebookOpen(!notebookOpen);}}>{gettext('SQL notebook')}</Button>}
          <QueryToolAction action="execute" title={gettext('Run')} disabled={busy || queryStreamActive || scriptLocked || querySessionBlocked || sessionPolicyUnknown || !!occurrenceId || !source.trim()}
            onClick={() => execute()} />
          {languageProfile === 'firebird-sql' && <QueryToolAction action="explain" title={gettext('Explain / query plan')}
            disabled={busy || queryStreamActive || scriptLocked || querySessionBlocked || sessionPolicyUnknown || !!occurrenceId || !source.trim()}
            onClick={() => execute(source, 'plan', false, false, true)} />}
          {activePlanTemplates.map((template, index) =>
            <QueryToolAction action={index === 0 ? 'explain' : 'analyze'} title={languageProfile === 'mysql-sql' ? template.label : index === 0 ? gettext('Explain / query plan') : template.label} key={template.label} disabled={busy || queryStreamActive || scriptLocked || querySessionBlocked || sessionPolicyUnknown || !!occurrenceId || !source.trim()}
              onClick={() => execute(
                template.source_template.replace('{source}', source), 'plan', false, false, languageProfile === 'postgresql-sql', false,
                /^EXPLAIN\s+ANALYZE\b/i.test(template.source_template)
              )} />)}
          <QueryToolAction action="refresh" title={gettext('Poll')} disabled={busy || !occurrenceId || Boolean(rendered?.page?.next_cursor)} onClick={() => poll(occurrenceId)} />
          <QueryToolAction action="cancel" title={gettext('Cancel request')} disabled={busy || !occurrenceId} onClick={cancel} />
          <QueryToolAction action="refresh" title={gettext('Provider transaction state')} disabled={busy || querySessionBlocked || !!occurrenceId} onClick={refreshTransaction} />
          {managedAutocommit && <FormControlLabel
            control={<Checkbox checked={sessionAutocommit === true}
              indeterminate={sessionAutocommit === null}
              disabled={busy || queryStreamActive || scriptLocked || querySessionBlocked || diagnosticPolicyUnknown || !!occurrenceId}
              onChange={(_event, checked) => controlTransaction(checked ? 'autocommit_on' : 'autocommit_off')} />}
            label={gettext('Autocommit')} />}
          {(activeLanguage?.transaction_actions || []).filter(action => !action.startsWith('autocommit_')).map((action) =>
            <QueryToolAction action={action} title={gettext(action)} key={action} color={action === 'rollback' ? 'warning' : 'primary'}
              disabled={busy || queryStreamActive || scriptLocked || querySessionBlocked || !!occurrenceId || (managedAutocommit && sessionAutocommit !== false)} onClick={() => controlTransaction(action)} />)}
          <QueryToolAction action="close" title={gettext('Close query session')} disabled={busy || !!occurrenceId || !sessionId}
            onClick={releaseQuerySession} />
          {querySessionBlocked && sessionId && <Button size="small" color="warning" disabled={busy || !!occurrenceId}
            onClick={reconnectQuerySession}>{hadUncommittedTransaction ? gettext('Confirm & Reconnect') : gettext('Reconnect session')}</Button>}
          <QueryToolAction action="info" title={gettext('Connection details')}
            onClick={() => setConnectionInfoOpen(true)} />
          {workspace.sql_builder && <Button size="small" onClick={() => setBuilderOpen(true)}
            disabled={busy || queryStreamActive || scriptLocked || !!occurrenceId}>
            {gettext('Build query…')}</Button>}
          <TextField select size="small" sx={{ml: 1}} InputProps={{sx: {width: 200}}}
            label={gettext('Dialect')} value={languageProfile}
            disabled={busy || queryStreamActive || !!occurrenceId || scriptLocked || notebookDirty}
            onChange={(event) => selectLanguage(event.target.value)}>
            {(workspace.languages || []).map((language) => <MenuItem
              key={language.language_profile} value={language.language_profile}>
              {language.title}
            </MenuItem>)}
          </TextField>
          <TextField type="number" size="small" label={gettext('Max rows')}
            value={bufferRows} disabled={busy || queryStreamActive || !!occurrenceId || Boolean(rendered) || scriptLocked}
            error={!bufferValid} inputProps={{min: 1, max: 500, step: 1}}
            InputProps={{sx: {width: 80}}} onChange={event => setBufferRows(Number(event.target.value))}
            title={gettext('Rows per browser buffer (1–500). Native fetch limits are separate. Close the query session to change this after a result.')} />
          <SQLConnectionSlot />
          {busy && <CircularProgress size={24} />}
        </QueryToolToolbar>
        {notebookMounted && queryDatabaseTargetId && notebookEngine(languageProfile) && <Box sx={{display: notebookOpen ? 'block' : 'none', maxHeight: '55%', overflow: 'auto', flexShrink: 0}}>
          <SQLNotebook key={endpointUrl + ':' + queryDatabaseTargetId}
            scope={{engine: notebookEngine(languageProfile), endpoint_id: String(workspace.endpoint.endpoint_id), database_target_id: queryDatabaseTargetId}}
            editorSource={source} rendered={rendered} executedSource={notebookExecutedSource?.context === endpointUrl + ':' + queryDatabaseTargetId ? notebookExecutedSource.source : null}
            onDirty={setNotebookDirty}
            disabled={busy || queryStreamActive || scriptLocked || querySessionBlocked || sessionPolicyUnknown || !!occurrenceId}
            onLoad={value => {setSource(value); setParameterSource('[]'); setMySQLAttributeSource('{}');}}
            onRun={value => {setSource(value); setParameterSource('[]'); setMySQLAttributeSource('{}'); execute(value, 'native', false, false, false, false, false, true);}} />
        </Box>}
        {sourcePresets(activeLanguage).length === 0 &&
          !defaultSource(activeLanguage).trim() && !source.trim() &&
          <Alert severity="info" sx={{mb: 1}}>
            {gettext('This provider has not supplied an evidence-bound query template. The editor is intentionally empty.')}
          </Alert>}
        <LanguageSourceEditor key={languageProfile + ':' + queryDatabaseTargetId + ':' + scriptEditorGeneration}
          language={activeLanguage} source={source} onChange={setSource}
          resources={resourcePage?.items}
          onExecute={(preparedSource, scriptMode) => execute(preparedSource, 'native', false, scriptMode)}
          post={post} ensureSession={ensureSession} databaseTargetId={queryDatabaseTargetId} parameterSource={parameterSource} mysqlAttributeSource={mysqlAttributeSource}
          disabled={busy || Boolean(occurrenceId) || querySessionBlocked || sessionPolicyUnknown}
          onScriptLock={setScriptLocked} historySensitive={historySensitive} clientSqlDialect={clientSqlDialect}
          selectRequest={selectRequest} />
        {workspace.sql_builder && <SqlBuilderDialog open={builderOpen} post={post}
          onClose={() => setBuilderOpen(false)} onInsert={insertBuiltQuery} />}
        <Box aria-label="SQL results and diagnostics" sx={{flex: 1, minHeight: 120, overflow: 'auto'}}>
          <Tabs value={resultPresentation} onChange={(_, value) => setResultPresentation(value)}
            variant="scrollable" aria-label="SQL result panels">
            <Tab value="native" label={gettext('Data Output')} />
            {(languageProfile === 'firebird-sql' || activePlanTemplates.length > 0) && <Tab value="plan" label={gettext('Explain')} />}
            <Tab value="messages" label={gettext('Messages')} />
            <Tab value="options" label={gettext('Engine options')} />
          </Tabs>
          <Box role="tabpanel" aria-label="Engine options" hidden={resultPresentation !== 'options'} sx={{p: 1}}><Box component="details" open><summary>Execution options, scripts and diagnostics</summary>        <Box sx={{display: 'flex', gap: 1, mb: 1, flexWrap: 'wrap'}}
            aria-label={gettext('Provider language examples')}>
            {sourcePresets(activeLanguage).map(([label, example]) =>
              <Button size="small" key={label} disabled={scriptLocked} onClick={() => setSource(example)}>
                {label}</Button>)}
          </Box>

          {['mysql-sql', 'mariadb-sql'].includes(languageProfile) && <MySQLQueryOptions engine={languageProfile === 'mariadb-sql' ? 'mariadb' : 'mysql'} transaction={transaction} />}
          {['firebird-sql', 'postgresql-sql', 'mysql-sql', 'mariadb-sql', 'duckdb-sql', 'sqlite-sql'].includes(languageProfile) && <>
            <FormControlLabel label={gettext('Omit this sensitive source from SQL history')} control={<Checkbox
              checked={historySensitive} disabled={busy || scriptLocked || Boolean(occurrenceId)}
              onChange={(event) => setHistorySensitive(event.target.checked)} />} />
            <FirebirdQueryHistory post={post} databaseTargetId={queryDatabaseTargetId}
              engine={languageProfile === 'firebird-sql' ? 'firebird' : languageProfile === 'mysql-sql' ? 'mysql' : languageProfile === 'mariadb-sql' ? 'mariadb' : languageProfile === 'duckdb-sql' ? 'duckdb' : languageProfile === 'sqlite-sql' ? 'sqlite' : 'postgresql'} dialect={languageProfile === 'firebird-sql' ? clientSqlDialect : undefined}
              onLoad={setSource} notice={historyNotice} disabled={busy || scriptLocked || Boolean(occurrenceId)} />
          </>}
          {languageProfile === 'firebird-sql' && <>
            <FormControlLabel label={gettext('Allow native profiler storage and replacement of any active profile on this attachment')}
              control={<Checkbox checked={profileConfirmed} disabled={busy || scriptLocked || Boolean(occurrenceId)}
                onChange={event => setProfileConfirmed(event.target.checked)} />} />
            <Button disabled={!profileConfirmed || busy || scriptLocked || querySessionBlocked || Boolean(occurrenceId)}
              onClick={() => {setProfileConfirmed(false); execute(source, 'native', false, false, false, true);}}>
              {gettext('Run with native profiling')}</Button>
            <FormControlLabel label={gettext('Collect fresh attachment query statistics')} control={<Checkbox
              checked={statisticsEnabled} disabled={busy || scriptLocked || Boolean(occurrenceId)}
              onChange={event => setStatisticsEnabled(event.target.checked)} />} />
            <FirebirdProfiler report={profileReport} statistics={queryStatistics} />
          </>}
          {languageProfile === 'firebird-sql' && <FirebirdParameters source={source} dialect={clientSqlDialect}
            plan={firebirdPlan} parameters={parameterSource} onChange={setParameterSource}
            onPrepare={() => execute(source, 'native', false, false, true)}
            disabled={busy || querySessionBlocked || scriptLocked || Boolean(occurrenceId)} />}
          <TextField multiline minRows={2} maxRows={6} value={parameterSource}
            disabled={busy || scriptLocked || Boolean(occurrenceId)}
            sx={{mt: 1}} label={activeLanguage?.parameter_shape === 'array' ?
              gettext('Query parameters (JSON array)') : activeLanguage?.parameter_shape === 'object-or-array' ?
                gettext('Query parameters (JSON object or array)') : gettext('Query parameters (JSON)')}
            helperText={activeLanguage?.parameter_hint ||
            gettext('Use a JSON object of parameter names and values.')}
            onChange={(event) => setParameterSource(event.target.value)} />
          {languageProfile==='mysql-sql' && <StructuredField multiline minRows={2} maxRows={6}
            value={mysqlAttributeSource} disabled={busy || scriptLocked || Boolean(occurrenceId)} sx={{mt:1}}
            label={gettext('MySQL query attributes')}
            helperText={gettext('Sent with each submitted query. Uses the exact-value encodings shown for query parameters.')}
            onChange={event=>setMySQLAttributeSource(event.target.value)} />}
          {languageProfile === 'firebird-sql' && <TextField select
            size="small" sx={{mt: 1}} label={gettext('Statement SQL dialect')}
            value={clientSqlDialect} disabled={busy || querySessionBlocked || !!occurrenceId}
            onChange={(event) => setClientSqlDialect(Number(event.target.value))}
            helperText={gettext('Applies to the next user-written statement only. Does not change the database dialect, attachment default, or pending transaction. Generated administration SQL keeps its own dialect.')}>
            <MenuItem value={3}>{gettext('3 — modern SQL')}</MenuItem>
            <MenuItem value={1}>{gettext('1 — legacy SQL')}</MenuItem>
            <MenuItem value={2}>{gettext('2 — transition diagnostics')}</MenuItem>
          </TextField>}
          {languageProfile === 'firebird-sql' && <TextField
            type="number" size="small" sx={{mt: 1}}
            label={gettext('Maximum fetched rows')} value={maximumRows}
            disabled={busy || !!occurrenceId || scriptLocked}
            inputProps={{min: 0, max: 1000000, step: 1}}
            onChange={(event) => setMaximumRows(event.target.value)}
            helperText={gettext('0 removes the row-count limit; ordinary results still have a memory budget. Use Run streaming for large results. Otherwise fetching stops and the cursor closes at this application limit. This does not limit modified rows or commit/roll back. A selectable procedure may not run to completion. Driver prefetch may execute more procedure work than the displayed rows.')} />}
          {languageProfile === 'firebird-sql' && <FirebirdResultStream
            key={`${queryDatabaseTargetId}:${scriptEditorGeneration}`} bufferRows={bufferRows} onActiveChange={setQueryStreamActive}
            post={post} ensureSession={ensureSession} downloadUrl={endpointUrl}
            databaseTargetId={queryDatabaseTargetId} source={source}
            parameters={parameterSource} dialect={clientSqlDialect}
            disabled={busy || querySessionBlocked || !!occurrenceId} />}
          {languageProfile === 'firebird-sql' && <FirebirdScript
            key={'script:' + queryDatabaseTargetId}
            source={source} result={scriptResult} onSourceChange={setSource}
            disabled={busy || querySessionBlocked || !!occurrenceId}
            onPreview={async (scriptSource) => {
              setBusy(true);
              try { return await post({action: 'script_preview',
                session_id: await ensureSession(), source: scriptSource,
                database_target_id: queryDatabaseTargetId}); }
              finally { setBusy(false); }
            }}
            onRun={(scriptSource) => execute(scriptSource, 'native', false, true)} />}
          {languageProfile === 'firebird-sql' && <FirebirdSessionTraps
            key={sessionId || 'no-session'} sessionId={sessionId}
            disabled={busy || querySessionBlocked || !!occurrenceId}
            onExecute={(command) => execute(command, 'native', true)} />}
          {languageProfile === 'firebird-sql' && queryDatabaseTargetId && <FirebirdEDSPool
            key={'eds:' + queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId}
            sessionId={sessionId} ensureSession={ensureSession}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked}
            onBusyChange={setBusy} onBlocked={() => setQuerySessionBlocked(true)} />}
          {languageProfile === 'duckdb-sql' && <DuckDBExtensions
            key={'extensions:' + queryDatabaseTargetId} post={post} ensureSession={ensureSession}
            sessionId={sessionId} databaseTargetId={queryDatabaseTargetId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked}
            onBusyChange={setBusy} onBlocked={() => setQuerySessionBlocked(true)} />}
          {languageProfile === 'duckdb-sql' && queryDatabaseTargetId && <DuckDBSessionSecrets
            post={post} ensureSession={ensureSession} sessionId={sessionId} databaseTargetId={queryDatabaseTargetId}
            catalog={workspace.visual_admin} disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked}
            onBusyChange={setBusy} onBlocked={() => setQuerySessionBlocked(true)}
            renderAdministration={props => <VisualAdministration {...props} />} />}
          {languageProfile === 'duckdb-sql' && queryDatabaseTargetId && <DuckDBOperationReceipts
            post={post} databaseTargetId={queryDatabaseTargetId} />}
          {languageProfile === 'sqlite-sql' && <SQLiteExtensions
            key={queryDatabaseTargetId} post={post} ensureSession={ensureSession}
            sessionId={sessionId} databaseTargetId={queryDatabaseTargetId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked}
            onBusyChange={setBusy} onBlocked={() => setQuerySessionBlocked(true)} />}
          {languageProfile === 'sqlite-sql' && <SQLitePreupdate
            key={'preupdate:' + queryDatabaseTargetId} post={post} ensureSession={ensureSession}
            sessionId={sessionId} databaseTargetId={queryDatabaseTargetId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked} onBusyChange={setBusy} />}
          {languageProfile === 'sqlite-sql' && <SQLiteNativeArrays
            key={'native-arrays:' + queryDatabaseTargetId} post={post} ensureSession={ensureSession}
            sessionId={sessionId} databaseTargetId={queryDatabaseTargetId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked} onBusyChange={setBusy}
            onLoad={({source: renderedSource,parameters}) => {
              setSource(renderedSource);setParameterSource(JSON.stringify(parameters));setTab('studio');
            }} />}
          {languageProfile === 'sqlite-sql' && <SQLiteNativeSessions
            key={'native-captures:' + queryDatabaseTargetId} post={post} ensureSession={ensureSession}
            sessionId={sessionId} databaseTargetId={queryDatabaseTargetId} endpointUrl={endpointUrl}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked} onBusyChange={setBusy} />}
          {languageProfile === 'sqlite-sql' && <SQLiteSessionFTS
            key={'fts:' + queryDatabaseTargetId} post={post} ensureSession={ensureSession}
            sessionId={sessionId} databaseTargetId={queryDatabaseTargetId}
            catalog={workspace.visual_admin}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked}
            onBusyChange={setBusy} onBlocked={() => setQuerySessionBlocked(true)}
            renderAdministration={props => <VisualAdministration {...props} />} />}
          {languageProfile === 'sqlite-sql' && queryDatabaseTargetId && <SQLiteRetainedSchema
            key={'retained-ddl:'+queryDatabaseTargetId} post={post} ensureSession={ensureSession}
            sessionId={sessionId} databaseTargetId={queryDatabaseTargetId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked}
            onBusyChange={setBusy} onBlocked={()=>setQuerySessionBlocked(true)} />}
          </Box></Box>
          {languageProfile === 'dolt-sql' && <Alert severity="info" sx={{mt: 1}}>
            {gettext('SQL commit does not create a Dolt version-control commit. Cancelling aborts this connection and may leave an unknown outcome.')}
          </Alert>}
          {languageProfile === 'vitess-sql' && <Alert severity="info" sx={{mt: 1}}>
            {gettext('Cancelling a Vitess query aborts this connection. Its outcome may be unknown; close the session and verify the result before retrying.')}
          </Alert>}
          {['mysql-sql', 'mariadb-sql', 'postgresql-sql', 'sqlite-sql', 'duckdb-sql', 'cockroachdb-sql', 'ysql', 'ycql', 'tidb-sql', 'vitess-sql', 'dolt-sql', 'xtdb-sql-2.1', 'immudb-sql', 'ignite-sql-keyvalue', 'cql-3', 'foundationdb-keyvalue-json', 'tikv-keyvalue-json', 'redis-resp3-command', 'mongodb-query-api-json', 'clickhouse-sql', 'influxdb3-sql-influxql', 'cypher', 'milvus-query-search-api', 'opensearch-query-dsl', 'opensearch-sql-ppl', 'opensearch-sql', 'opensearch-ppl', 'influxdb3-sql', 'influxdb3-influxql'].includes(languageProfile) && nativePage && <Alert severity="info"
            sx={{mt: 1}} aria-label={languageProfile === 'opensearch-sql-ppl' ? gettext('OpenSearch SQL/PPL result page') : languageProfile === 'opensearch-query-dsl' ? gettext('OpenSearch result page') : languageProfile === 'milvus-query-search-api' ? gettext('Milvus result page') : languageProfile === 'cypher' ? gettext('Neo4j result page') : languageProfile === 'influxdb3-sql-influxql' ? gettext('InfluxDB result page') : languageProfile === 'clickhouse-sql' ? gettext('ClickHouse result page') : languageProfile === 'mongodb-query-api-json' ? gettext('MongoDB result page') : languageProfile === 'redis-resp3-command' ? gettext('Redis result page') : languageProfile === 'tikv-keyvalue-json' ? gettext('TiKV result page') : languageProfile === 'foundationdb-keyvalue-json' ? gettext('FoundationDB result page') : languageProfile === 'cql-3' ? gettext('Cassandra result page') : languageProfile === 'ignite-sql-keyvalue' ? gettext('Ignite result page') : languageProfile === 'immudb-sql' ? gettext('immudb result page') : languageProfile === 'xtdb-sql-2.1' ? gettext('XTDB result page') : languageProfile === 'dolt-sql' ? gettext('Dolt result page') : languageProfile === 'vitess-sql' ? gettext('Vitess result page') : languageProfile === 'tidb-sql' ? gettext('TiDB result page') : languageProfile === 'ycql' ? gettext('YugabyteDB YCQL result page') : languageProfile === 'ysql' ? gettext('YugabyteDB YSQL result page') : languageProfile === 'cockroachdb-sql' ? gettext('CockroachDB result page') : languageProfile === 'duckdb-sql' ? gettext('DuckDB result page') : languageProfile === 'sqlite-sql' ? gettext('SQLite result page') : languageProfile === 'postgresql-sql' ? gettext('PostgreSQL result page') : languageProfile === 'mariadb-sql' ? gettext('MariaDB result page') : gettext('MySQL result page')}>
            {gettext('Result set:')} {(nativePage.result_set_index ?? 0) + 1}
            {' '}{gettext('Row offset:')} {nativePage.row_offset}
            {' '}{gettext('Rows on this page:')} {nativePage.buffered_row_count ?? (nativePage.rows || nativePage.entries || nativePage.documents || nativePage.points || nativePage.graphs || nativePage.matches || nativePage.hits || []).length}
            {nativePage.result_set_end && ' ' + gettext('End of result set.')}
          </Alert>}
          {nativePage?.native?.server_limit_applies && <Alert severity="info">
            {gettext('Native server result limits apply. Cursor exhaustion does not establish that every matching record was returned.')}
          </Alert>}
          {nativePage?.native?.partial && <Alert severity="warning">
            {gettext('OpenSearch returned a partial result. Review shard failures and timeout status before using it.')}
          </Alert>}
          {nativePage?.native?.bulk_errors && <Alert severity="warning">
            {gettext('Some bulk items failed. Other items may have succeeded; inspect each item before retrying.')}
          </Alert>}
          {languageProfile==='mysql-sql' && nativePage?.error?.query_dispatch==='partially_started' &&
            <Alert severity="warning" aria-label="MySQL partial execution">
              {gettext('Earlier commands ran. The next command was not sent. Review the completed results and transaction state before running the script again.')}
            </Alert>}
          {fetchObservation && <Alert severity={fetchObservation.limit_reached ? 'warning' : 'info'}
            sx={{mt: 1}} aria-label={gettext('Firebird fetch observation')}>
            {fetchObservation.limit_reached ?
              gettext('Fetch limit reached. Further rows may exist; the total was not counted. The cursor has been closed, without commit or rollback. Driver prefetch may execute more procedure work than the displayed rows.') :
              gettext('The end of this result cursor was observed. No commit or rollback was requested.')}
            {' '}{gettext('Rows returned:')} {fetchObservation.rows_returned}
          </Alert>}
          <Box role="tabpanel" aria-label="Messages" hidden={resultPresentation !== 'messages'}>
            {['postgresql-sql', 'mysql-sql', 'mariadb-sql'].includes(languageProfile) && nativePage?.error && <Box component="pre"
              aria-label={languageProfile === 'mysql-sql' ? 'MySQL diagnostic' : languageProfile === 'mariadb-sql' ? 'MariaDB diagnostic' : 'PostgreSQL diagnostic'} sx={{whiteSpace: 'pre-wrap'}}>
              {['severity_nonlocalized', 'sqlstate', 'errno', 'message_primary', 'message_detail',
                'message_hint', 'statement_position'].filter(key => nativePage.error[key])
                .map(key => `${key}: ${nativePage.error[key]}`).join('\n')}
            </Box>}
            {occurrenceId && <Alert severity="info" sx={{mt: 1}} role="status">
              {gettext('Waiting for provider query completion. A cancellation request does not confirm commit or rollback.')}
            </Alert>}
            {transaction && <ProviderTransactionObservation transaction={transaction}
              label={gettext('Provider query transaction state')} />}
          </Box>
          <Box role="tabpanel" aria-label="Explain" hidden={resultPresentation !== 'plan'}>
            {languageProfile === 'firebird-sql' && <FirebirdQueryPlan result={firebirdPlan} />}
            {rendered && requestedPlan && languageProfile === 'mysql-sql' && <MySQLQueryPlan
              key={rendered.result_id || rendered.descriptor?.result_id || source}
              rendered={rendered} analyzeRequested={mysqlAnalyzeRequested}
              pending={Boolean(occurrenceId)} failed={Boolean(nativePage?.error || querySessionBlocked)} />}
            {rendered && requestedPlan && languageProfile !== 'mysql-sql' && activePlanTemplates.length > 0 && <QueryPlanView rendered={rendered} />}
            {!requestedPlan && languageProfile !== 'firebird-sql' && <Alert severity="info">
              {gettext('No plan requested for this execution. Use Explain or explicitly run Explain Analyze.')}
            </Alert>}
          </Box>
          {(rendered || nativePage) && <Box role="status" aria-label="Statement metrics" sx={{py: 0.5}}>
          Rows on displayed page: {rendered?.page?.page_size ?? 0} · Server-retained rows: {rendered?.page?.sampled_count ?? 'Unavailable'} · Preparation: {nativePage?.statement_metrics?.prepare_ms ?? 'Unavailable'} ms · Execution: {nativePage?.statement_metrics?.execute_ms ?? 'Unavailable'} ms
            {languageProfile === 'duckdb-sql' && nativePage?.statement_metrics && <Box>
              Buffered rows: {nativePage.statement_metrics.rows_buffered ?? 'Unavailable'} · Native dispatch and reader setup: {nativePage.statement_metrics.dispatch_ms ?? 'Unavailable'} ms · Local fetch and encoding: {nativePage.statement_metrics.fetch_ms ?? 'Unavailable'} ms.
              {' '}{nativePage.statement_metrics.measurement_scope}
            </Box>}
            {languageProfile === 'sqlite-sql' && nativePage?.statement_metrics && <Box>
              Buffered rows: {nativePage.statement_metrics.rows_buffered ?? 'Unavailable'} · Native dispatch: {nativePage.statement_metrics.dispatch_ms ?? 'Unavailable'} ms · Local fetch and encoding: {nativePage.statement_metrics.fetch_ms ?? 'Unavailable'} ms.
              {' '}{nativePage.statement_metrics.measurement_scope}
            </Box>}
            {['postgresql-sql', 'mysql-sql', 'mariadb-sql'].includes(languageProfile) && <Box>
              {['mysql-sql', 'mariadb-sql'].includes(languageProfile) ? gettext('Client dispatch (first response; excludes result fetching):') : gettext('Client dispatch (includes transfer and native buffering):')} {nativePage?.statement_metrics?.dispatch_ms ?? gettext('Unavailable')} ms
            </Box>}
            <Box component="pre" sx={{whiteSpace: 'pre-wrap'}}>Plan used: {nativePage?.statement_metrics?.plan || 'Unavailable'}</Box>
          </Box>}
          <Box role="tabpanel" aria-label="Data Output" hidden={resultPresentation !== 'native'}>
            {rendered && <ResultControls rendered={rendered} history={resultHistory}
              post={post} onRendered={acceptRendered} setError={setError}
              bufferRows={bufferRows} setBusy={setBusy}
              onProviderContinuation={() => poll(occurrenceId)} />}
            {rendered &&
          <ServerPagedResultContext.Provider value={true}>
            <ResultView rendered={rendered} />
          </ServerPagedResultContext.Provider>}
          </Box>
        </Box>
      </QueryToolFrame>}
      {workspace && tab === 'object' &&
        workspace.visual_admin?.objects?.find((item) =>
          item.resource_kind === selectedResource?.resource_kind
        )?.editor?.sections?.includes('data') &&
        <Button onClick={() => setTab('data')}>
          {gettext('Browse object data')}</Button>}
      {workspace && ['administration', 'object'].includes(tab) &&
        <VisualAdministration catalog={workspace.visual_admin}
          resources={resourcePage?.items || []}
          selectedResource={selectedResource}
          resourceGeneration={resourcePage?.generation}
          post={post} setError={setError}
          onMutationApplied={reloadAfterAdministration}
          onOpenDefinitionOwner={openDefinitionOwner}
          initialOperationId={selectedOperationId}
          initialResourceKind={selectedResourceKind}
          initialSchema={initialContext.schema_name}
          initialSection={inspectorTarget.section} selectedMember={inspectorTarget.member}
          objectEditor={tab === 'object'}
          focused={Boolean(initialContext.operation_id &&
            initialContext.resource_kind)} />}
      {workspace && tab === 'operations' &&
        <><OperationalWorkspace workspace={workspace.operational_workspace}
          endpoint={workspace.endpoint}
          catalog={workspace.visual_admin}
          resources={resourcePage?.items || []}
          resourceGeneration={resourcePage?.generation}
          onRefresh={refreshResources} refreshing={loadingMore}
          onMutationApplied={reloadAfterAdministration}
          post={post} setError={setError} />
        {workspace.endpoint?.profile_id === 'postgresql-native' && <PostgresqlContinuity post={post} databaseTargetId={queryDatabaseTargetId} endpointUrl={endpointUrl} />}
        {workspace.endpoint?.profile_id === 'mariadb-native' && queryDatabaseTargetId &&
          <MariaDBBackupStages key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId}
            ensureSession={ensureSession} sessionId={sessionId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked} onBusyChange={setBusy}
            onBlocked={() => setQuerySessionBlocked(true)} />}</>}
      {workspace && tab === 'semantic' &&
        <BIModelsTool post={post} />}
      {workspace && tab === 'export' && workspace.endpoint?.profile_id === 'postgresql-native' &&
        (initialContext.server_catalog || !queryDatabaseTargetId ? <PostgresqlServerCatalog post={post} /> :
          <PostgresqlCatalog key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} />)}
      {workspace && tab === 'mariadb-test-data' && workspace.endpoint?.profile_id === 'mariadb-native' && queryDatabaseTargetId &&
        <MySQLTestData engine="mariadb" post={post} databaseTargetId={queryDatabaseTargetId} />}
      {workspace && tab === 'mysql-test-data' && workspace.endpoint?.profile_id === 'mysql-native' && queryDatabaseTargetId &&
        <MySQLTestData key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} />}
      {workspace && tab === 'duckdb-test-data' && workspace.endpoint?.profile_id === 'duckdb-native' && queryDatabaseTargetId &&
        <DuckDBTestData key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} />}
      {workspace && tab === 'sqlite-test-data' && workspace.endpoint?.profile_id === 'sqlite-native' && queryDatabaseTargetId &&
        <DuckDBTestData engine="sqlite" key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} />}
      {workspace && tab === 'duckdb-copy' && workspace.endpoint?.profile_id === 'duckdb-native' && queryDatabaseTargetId &&
        <DuckDBCopy key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} resourceId={initialContext.resource_id} />}
      {workspace && tab === 'duckdb-attachment' && workspace.endpoint?.profile_id === 'duckdb-native' && queryDatabaseTargetId &&
        <Box aria-label="DuckDB attachment and copy workspace" sx={{overflow: 'auto', flex: 1, minHeight: 0, minWidth: 0}}>
          <DuckDBAttachment key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId}
            ensureSession={ensureSession} sessionId={sessionId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked} onBusyChange={setBusy}
            onBlocked={() => setQuerySessionBlocked(true)} />
          <DuckDBDatabaseCopy key={'copy-' + queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId}
            ensureSession={ensureSession} sessionId={sessionId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked} onBusyChange={setBusy}
            onBlocked={() => setQuerySessionBlocked(true)} />
          <DuckDBOperationReceipts post={post} databaseTargetId={queryDatabaseTargetId} /></Box>}
      {workspace && tab === 'duckdb-extensions' && workspace.endpoint?.profile_id === 'duckdb-native' && queryDatabaseTargetId &&
        <Box sx={{overflow: 'auto', flex: 1, minHeight: 0, minWidth: 0}}>
          <DuckDBSessionSecrets post={post} ensureSession={ensureSession} sessionId={sessionId}
            databaseTargetId={queryDatabaseTargetId} catalog={workspace.visual_admin}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked}
            onBusyChange={setBusy} onBlocked={() => setQuerySessionBlocked(true)}
            renderAdministration={props => <VisualAdministration {...props} />} />
          <DuckDBExtensions key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId}
            ensureSession={ensureSession} sessionId={sessionId}
            disabled={busy || querySessionBlocked || !!occurrenceId || scriptLocked} onBusyChange={setBusy}
            onBlocked={() => setQuerySessionBlocked(true)} />
          <DuckDBOperationReceipts post={post} databaseTargetId={queryDatabaseTargetId} />
        </Box>}
      {workspace && tab === 'export' && workspace.endpoint?.profile_id === 'duckdb-native' &&
        (initialContext.server_catalog || !queryDatabaseTargetId ? <DuckDBServerCatalog post={post} /> :
          <DuckDBCatalog key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} />)}
      {workspace && tab === 'export' && workspace.endpoint?.profile_id === 'sqlite-native' &&
        (initialContext.server_catalog || !queryDatabaseTargetId ? <DuckDBServerCatalog engine="sqlite" post={post} /> :
          <SQLiteCatalog key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId}
            resourceId={initialContext.resource_id} />)}
      {workspace && tab === 'export' && workspace.endpoint?.profile_id === 'mariadb-native' &&
        (!initialContext.server_catalog && queryDatabaseTargetId ? <MariaDBCatalog key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} focusImport={Boolean(initialContext.focus_import)} /> :
          <MySQLServerCatalog engine="mariadb" post={post} />)}
      {workspace && tab === 'export' && workspace.endpoint?.profile_id === 'mysql-native' &&
        (!initialContext.server_catalog && queryDatabaseTargetId ? <MySQLCatalog key={queryDatabaseTargetId} post={post} databaseTargetId={queryDatabaseTargetId} focusImport={Boolean(initialContext.focus_import)} /> :
          <MySQLServerCatalog post={post} />)}
      {workspace && tab === 'export' &&
        ['firebird-native', 'firebird-embedded'].includes(workspace.endpoint?.profile_id) &&
        <FirebirdExport onLoadMore={loadMoreResources} hasMore={Boolean(resourcePage?.next_cursor)} loadingMore={loadingMore}
          focusImport={Boolean(initialContext.focus_import)}
          databaseTargetId={queryDatabaseTargetId} key={queryDatabaseTargetId || 'active'} post={post} generation={resourcePage?.generation}
          selectedResource={selectedResource} resources={resourcePage?.items || []} onCatalogRefresh={reloadResources}
          onOpenAllocation={async (target) => {
            const resource = await post({action: 'resource_inspect', request: {
              resource_id: target.resource_id, generation: resourcePage?.generation,
            }});
            if (resource?.resource_id !== target.resource_id || resource?.resource_kind !== target.resource_kind) {
              throw new Error(gettext('The native allocation object is no longer available. Refresh the catalog.'));
            }
            openResourceAdministration(resource, 'alter');
          }} />}
      {workspace && tab === 'movement' &&
        <DataMovementWorkspace catalog={workspace.visual_admin}
          resources={resourcePage?.items || []}
          post={post} setError={setError} />}
      {workspace && tab === 'connections' &&
        <Box sx={{overflow: 'auto', flex: 1}}>
          <DatabaseTargetWorkspace
            initialCatalog={workspace.database_targets}
            visualCatalog={workspace.visual_admin}
            resources={resourcePage?.items || []}
            post={post} setError={setError}
            onRefresh={reloadResources}
            onTargetCatalogChanged={onTargetCatalogChanged}
            initialMode={initialContext.database_mode}
            initialTargetId={initialContext.resource_id} />
          <ConnectionRouteWorkspace post={post} setError={setError} />
        </Box>}
      {workspace && tab === 'data' && workspace.visual_admin?.model_family === 'document' &&
        <DocumentDataGrid catalog={workspace.visual_admin}
          resources={resourcePage?.items || []}
          post={post} setError={setError}
          initialResource={selectedResource} />}
      {workspace && tab === 'data' && workspace.visual_admin?.model_family === 'graph' &&
        <GraphDataStudio catalog={workspace.visual_admin}
          resources={resourcePage?.items || []}
          post={post} setError={setError}
          initialResource={selectedResource} />}
      {workspace && tab === 'data' && workspace.visual_admin?.model_family ===
        'data-structure-key-value' &&
        <KeyValueDataGrid catalog={workspace.visual_admin}
          resources={resourcePage?.items || []}
          post={post} setError={setError}
          initialResource={selectedResource} />}
      {workspace && tab === 'data' && [
        'time-series-analytic', 'vector-analytic', 'search-analytic',
        'search-document-analytic', 'columnar-analytic', 'wide-column',
        'bitemporal-document-relational',
      ].includes(workspace.visual_admin?.model_family) &&
        <AnalyticDataBrowser
          modelFamily={workspace.visual_admin.model_family}
          resources={resourcePage?.items || []}
          post={post} setError={setError}
          initialResource={selectedResource} />}
      {workspace && tab === 'data' && !isNonRelationalDataModel && (
        isDedicatedDataSurface ? (
          <DataEditSurface
            endpointLabel={
              [
                workspace.endpoint?.display_name || workspace.endpoint?.endpoint_id,
                queryTarget?.display_name || queryDatabaseTargetId,
              ].filter(Boolean).join(' / ')
            }
            engineId={workspace.endpoint?.verified_runtime_family || workspace.endpoint?.profile_id || 'relational'}
            languageProfile={workspace.languages?.[0]?.language_profile || languageProfile}
            databaseTargetId={queryDatabaseTargetId}
            targetResource={dedicatedTargetResource}
            post={post}
            onOpenInSqlEditor={({source: generatedSource, initial_sql, parameters}) => {
              if (busy || occurrenceId || scriptLocked) return;
              setSource(generatedSource || initial_sql || '');
              setParameterSource(JSON.stringify(parameters || {}));
              setTab('studio');
            }}
          />
        ) : (
          <StructuredDataGrid catalog={workspace.visual_admin}
            autoLoad={Boolean(initialContext.auto_load_rows || initialContext.browse_data)}
            browseNonce={initialContext.browse_nonce}
            sqlLoadDisabled={busy || !!occurrenceId || scriptLocked}
            clientSqlDialect={clientSqlDialect}
            onLoadSql={({source: generatedSource, parameters, client_sql_dialect: generatedDialect=3}) => {
              if (busy || occurrenceId || scriptLocked) return;
              setSource(generatedSource); setParameterSource(JSON.stringify(parameters)); setClientSqlDialect(generatedDialect); setTab('studio');
            }}
            resources={resourcePage?.items || []}
            post={post} setError={setError}
            languageProfile={workspace.languages?.[0]?.language_profile}
            databaseTargetId={queryDatabaseTargetId}
            initialResourceId={initialContext.resource_id} />
        )
      )}
      {workspace && tab === 'streams' && workspace.visual_admin?.model_family === 'document' &&
        <ChangeStreamViewer resources={resourcePage?.items || []}
          languageProfile={workspace.languages?.[0]?.language_profile}
          post={post} setError={setError}
          initialResource={selectedResource} />}
      {tab !== 'studio' && !inShell && <ModalFooter sx={{flexShrink: 0}}>
        <Button onClick={closeModal}>{gettext('Close')}</Button></ModalFooter>}
    </ModalContent>
  );
}

ProviderWorkspaceContent.propTypes = {
  closeModal: PropTypes.func,
  endpointUrl: PropTypes.string.isRequired,
  initialTab: PropTypes.oneOf([
    'object',
    'properties', 'resources', 'studio', 'data', 'administration', 'operations',
    'semantic', 'movement', 'streams', 'connections', 'export',
    'metadata-search', 'firebird-server-catalog', 'firebird-events', 'firebird-templates', 'firebird-isql', 'firebird-test-data', 'postgresql-test-data', 'mysql-test-data', 'mariadb-test-data', 'duckdb-test-data', 'duckdb-copy', 'duckdb-attachment', 'duckdb-extensions',
    'firebird-recovery',
    ...FIREBIRD_ADMIN_TABS, ...MYSQL_ADMIN_TABS, ...MARIADB_ADMIN_TABS, ...POSTGRESQL_ADMIN_TABS, ...SQLITE_ADMIN_TABS, ...DUCKDB_ADMIN_TABS,
  ]),
  initialContext: PropTypes.object,
  onOpenSearchResult: PropTypes.func,
  onEndpointRemoved: PropTypes.func,
  onEndpointProfileSaved: PropTypes.func,
  onTargetCatalogChanged: PropTypes.func,
  onCatalogMutated: PropTypes.func,
  onRecreateEmpty: PropTypes.func,
  onCredentialRequired: PropTypes.func,
};
