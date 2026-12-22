/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Hosts the family ObjectEditor for one provider resource: loads the
 * engine's descriptor bundle, inspects the resource for its current values,
 * and wires plan/apply to the workspace's visual-administration actions.
 * Transport details stop here; ObjectEditor sees only a form, a record and
 * two callbacks.
 */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {EmptyState} from '../feedback/EmptyState';
import {Banner, ValidationMessage} from '../feedback/Indicators';
import {ProgressOverlay} from '../feedback/ProgressOverlay';
import ObjectEditor from './ObjectEditor';
import ObjectPermissionsMatrix from '../security/ObjectGrantsSurface';
import {DescriptorClient, visualAdminCalls} from './DescriptorClient';
import {refusalMessage, refusalOf} from './refusals';
import {buildOptionContext, kindForm, editorAvailable, versionSupportNotice, nativeEditorForm, nativeInitialValues} from './descriptors';
import {Stack} from '../primitives/Layout';

const DATABASE_SCOPED = new Set(['resource_inspect', 'resource_page', 'native_forms', 'visual_admin_validate',
  'visual_admin_plan', 'visual_admin_apply']);

/** First provider-native block of a resource, as the workspace reads it. */
export function resourceNative(resource) {
  const extensions = resource?.extensions || {};
  for(const [key, value] of Object.entries(extensions)) {
    if(key !== 'cdeadmin' && value && typeof value === 'object' && value.native) return value.native;
  }
  // Providers yield `native` directly; the workspace wraps it under extensions.
  return resource?.native && typeof resource.native === 'object' ? resource.native : {};
}

/** Flatten a resource into the record the editor pre-fills from. */
export function isChildOf(row, resource) {
  if(!row || !resource) return false;
  return row.parent_resource_id === resource.resource_id ||
    resourceNative(row).navigator_parent_resource_id === resource.resource_id ||
    (row.display_path || []).slice(0, -1).join('.') === (resource.display_path || []).join('.');
}

/**
 * The editor record for an inspected resource: its native facts plus, for a
 * form that declares record_children, one row per child resource of the
 * declared kind (engines that list columns/indexes as separate resources).
 */
export function recordFromResource(resource, {form=null, resources=[]}={}) {
  if(!resource) return {};
  const native = resourceNative(resource);
  const kindFactsKey = `${String(resource.resource_kind || '').replace(/-/g, '_')}_facts`;
  const kindFacts = (
    (native[kindFactsKey] && typeof native[kindFactsKey] === 'object' ? native[kindFactsKey] : null) ||
    // A partitioned table is edited with the table's facts (it has no facts of its own).
    (resource.resource_kind === 'partitioned-table' && native.table_facts && typeof native.table_facts === 'object'
      ? native.table_facts : null) ||
    (native.routine_facts && typeof native.routine_facts === 'object' ? native.routine_facts : null) ||
    (native.view_facts && typeof native.view_facts === 'object' ? native.view_facts : null) ||
    (native.text_search_facts && typeof native.text_search_facts === 'object' ? native.text_search_facts : null) ||
    {}
  );
  const record = {
    ...native,
    ...kindFacts,
    name: kindFacts.name ?? native.name ?? resource.display_name,
    display_name: resource.display_name,
    resource_id: resource.resource_id,
    resource_kind: resource.resource_kind,
    parent: native.parent ?? native.schema ?? ((resource.display_path || []).slice(0, -1).join('.') || undefined),
  };
  for(const [fieldId, rule] of Object.entries(form?.record_children || {})) {
    record[fieldId] = (resources || []).filter((row) => row.resource_kind === rule.resource_kind && isChildOf(row, resource))
      .map((row) => ({name: row.display_name, ...resourceNative(row)}));
  }
  return record;
}

function isCredentialRequiredResponse(errorOrEnvelope) {
  const status = errorOrEnvelope?.response?.status ?? errorOrEnvelope?.status;
  const code =
    errorOrEnvelope?.response?.data?.data?.code ??
    errorOrEnvelope?.data?.code ??
    errorOrEnvelope?.code;
  const message = String(
    errorOrEnvelope?.response?.data?.errormsg ||
      errorOrEnvelope?.errormsg ||
      errorOrEnvelope?.message ||
      ''
  );
  return (
    code === 'CREDENTIAL_REQUIRED' ||
    (status === 401 && /credential|verify|password|session/i.test(message))
  );
}

export function makePost(api, endpointUrl, databaseTargetId, {onAuthRequired} = {}) {
  return async (payload) => {
    const request = {...(payload.request || {})};
    if(databaseTargetId && DATABASE_SCOPED.has(payload.action) && request.database_target_id === undefined) {
      request.database_target_id = databaseTargetId;
    }
    const send = async () => {
      const response = await api.post(endpointUrl, {...payload, request});
      const envelope = response?.data;
      if(envelope && envelope.success === 0) {
        const err = new Error(envelope.errormsg || 'Provider request failed');
        err.data = envelope.data;
        err.status = response?.status;
        throw err;
      }
      return envelope?.data ?? envelope;
    };
    try {
      return await send();
    } catch (error) {
      if (typeof onAuthRequired === 'function' && isCredentialRequiredResponse(error)) {
        const verified = await onAuthRequired(error);
        if (verified) {
          return send();
        }
      }
      const respData = error?.response?.data;
      if (respData && typeof respData === 'object') {
        const fieldMsgs = Array.isArray(respData.data?.errors)
          ? respData.data.errors.map((e) => e?.message).filter(Boolean)
          : [];
        const baseMsg = respData.errormsg || respData.error;
        const refusal = refusalOf({data: respData.data});
        const combined = refusal ? refusalMessage(refusal, baseMsg)
          : fieldMsgs.length
            ? `${baseMsg ? baseMsg + ': ' : ''}${fieldMsgs.join('; ')}`
            : baseMsg;
        if (combined) {
          const enriched = new Error(combined);
          enriched.data = respData.data;
          enriched.status = error?.response?.status ?? error?.status;
          enriched.response = error?.response;
          throw enriched;
        }
      }
      throw error;
    }
  };
}

const HIDDEN_NATIVE_KEYS = new Set(['columns', 'constraints', 'indexes', 'triggers', 'dependencies', 'dependents',
  'navigator_parent_resource_id', 'system_object']);

function formatValue(value) {
  if(value === null || value === undefined) return '—';
  if(typeof value === 'boolean') return value ? 'Yes' : 'No';
  if(typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

/** Read-only property groups from the provider's native block (Statistics tab). */
export function NativeProperties({resource}) {
  const native = resourceNative(resource);
  const rows = Object.entries(native).filter(([key, value]) =>
    !HIDDEN_NATIVE_KEYS.has(key) && (typeof value !== 'object' || value === null || Array.isArray(value) && value.every((item) => typeof item !== 'object')));
  if(!rows.length) return <EmptyState message="The provider reported no statistics for this object." />;
  return <Box component="dl" sx={{display: 'grid', gridTemplateColumns: 'max-content 1fr', columnGap: 2, rowGap: 0.5, m: 0,
    fontSize: '0.8125rem'}} data-cdeadmin-qa-key="object-editor.statistics">
    {rows.map(([key, value]) => <Box key={key} sx={{display: 'contents'}}>
      <Box component="dt" sx={{color: 'text.secondary'}}>{key.replace(/_/g, ' ')}</Box>
      <Box component="dd" sx={{m: 0, fontFamily: 'monospace', wordBreak: 'break-all'}}>{formatValue(value)}</Box>
    </Box>)}
  </Box>;
}
NativeProperties.propTypes = {resource: PropTypes.object};

function NativeDependencies({resource}) {
  const native = resourceNative(resource);
  const dependsOn = native.dependencies || native.depends_on || [];
  const dependents = native.dependents || [];
  if(!dependsOn.length && !dependents.length) {
    return <EmptyState message="The provider reported no dependency information for this object." />;
  }
  const list = (title, items) => <Box>
    <Box component="h4" sx={{m: 0, mb: 0.5, fontSize: '0.75rem', fontWeight: 600, color: 'text.secondary'}}>{title}</Box>
    <Box component="ul" sx={{m: 0, pl: 2, fontSize: '0.8125rem'}}>
      {items.map((item, index) => <li key={index}>{typeof item === 'object' ? `${item.kind || item.resource_kind || ''} ${item.name || item.display_name || ''}`.trim() : String(item)}</li>)}
    </Box>
  </Box>;
  return <Stack gap="comfortable">{list('Depends on', dependsOn)}{list('Dependents', dependents)}</Stack>;
}
NativeDependencies.propTypes = {resource: PropTypes.object};

const RESOURCE_PAGE_LIMIT = 20;

/** Read the endpoint's resource pages (bounded); a failed read yields none. */
export async function loadEndpointResources(post) {
  const items = [];
  let request = {};
  for(let page = 0; page < RESOURCE_PAGE_LIMIT; page++) {
    const result = await post({action: 'resource_page', request}).catch(() => null);
    if(!result) break;
    items.push(...(result.items || []));
    if(!result.next_cursor) break;
    request = {continuation: result.next_cursor, generation: result.generation};
  }
  return items;
}

function NativeChildList({resource, resources, kind}) {
  const children = (resources || []).filter((row) => row.resource_kind === kind && isChildOf(row, resource));
  if(!children.length) return <EmptyState message={`No ${kind}s on this object.`} />;
  return <Box component="ul" sx={{m: 0, pl: 2, fontSize: '0.8125rem'}} data-cdeadmin-qa-key={`object-editor.children.${kind}`}>
    {children.map((row) => <li key={row.resource_id}>{row.display_name}</li>)}
  </Box>;
}
NativeChildList.propTypes = {resource: PropTypes.object, resources: PropTypes.array, kind: PropTypes.string};

export default function ProviderObjectEditorHost({api, endpointUrl, engine, version, versionSupport, resourceId, resourceKind,
  databaseTargetId, mode='alter', displayName, initialRecord={}, context={}, tabRenderers: tabRenderersProp={}, onClose, onApplied,
  onOpenData, onAuthRequired, descriptorClient}) {
  const client = useMemo(() => descriptorClient || new DescriptorClient(api), [api, descriptorClient]);
  const post = useMemo(() => makePost(api, endpointUrl, databaseTargetId, {onAuthRequired}),
    [api, endpointUrl, databaseTargetId, onAuthRequired]);
  const [state, setState] = useState({status: 'loading', bundle: null, resource: null, resources: [], error: null});

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const bundle = await client.bundle(engine, {version});
        const [resource, resources, nativeForms] = await Promise.all([
          (mode === 'alter' || mode === 'inspect') && resourceId
            ? post({action: 'resource_inspect', request: {resource_id: resourceId}})
            : null,
          // The endpoint's resources feed catalog lists, reference pickers
          // and options offered only where the engine reports a resource.
          loadEndpointResources(post),
          // A kind without a bundle form is edited with its provider's own
          // form (owner decision 2026-11-11, option 1).
          editorAvailable(bundle, resourceKind) ? null :
            post({action: 'native_forms', request: {resource_kind: resourceKind}}).catch(() => null),
        ]);
        if(!cancelled) setState({status: 'ready', bundle, resource, resources, nativeForms, error: null});
      } catch(error) {
        if(!cancelled) setState({status: 'error', bundle: null, resource: null, resources: [], error: error?.message || String(error)});
      }
    })();
    return () => { cancelled = true; };
  }, [client, engine, version, resourceId, mode, post]);

  if(state.status === 'loading') {
    return <Box sx={{position: 'relative', minHeight: 160}}>
      <ProgressOverlay message="Loading object editor" />
    </Box>;
  }
  if(state.status === 'error') {
    return <Box sx={{p: 2}}>
      <ValidationMessage status="error">{state.error}</ValidationMessage>
      <Box sx={{mt: 1}}><Button intent="neutral" onClick={onClose}>Close</Button></Box>
    </Box>;
  }
  const {bundle, resource, resources, nativeForms} = state;
  const nativeOperation = editorAvailable(bundle, resourceKind) ? null :
    (nativeForms?.operations || []).find((op) => op.operation_id === (mode === 'create' ? 'create' : 'alter'));
  const nativeForm = nativeOperation ? nativeEditorForm(resourceKind, nativeOperation,
    {title: bundle?.kinds?.[resourceKind]?.title}) : null;
  if(!nativeForm && !editorAvailable(bundle, resourceKind)) {
    return <EmptyState message={`No ${resourceKind} editor is declared for ${engine} yet.`}
      actionLabel="Close" onAction={onClose} />;
  }
  const {form, fixed, variant} = nativeForm ? {form: nativeForm, fixed: [], variant: null} : kindForm(bundle, resourceKind);
  const calls = visualAdminCalls(post, {resourceKind, operationId: mode === 'create' ? 'create' : 'alter',
    target: resource});
  const optionContext = buildOptionContext(bundle, resources);
  const target = resource ? {columns: (resourceNative(resource).columns || []).map((column) => column?.name ?? column)} : {};
  const isPrincipalKind = resourceKind === 'role' || resourceKind === 'user';
  const boundResourceNode = {
    _type: 'cde_resource',
    cde_engine_id: engine,
    cde_database_target_id: databaseTargetId,
    cde_resource_id: resourceId || resource?.resource_id,
    cde_resource_kind: resourceKind,
    cde_workspace_url: endpointUrl,
    verified_runtime_version: version,
    _id: resourceId || resource?.resource_id,
    label: displayName || resource?.display_name || resourceKind,
  };
  const renderPermissionsTab = !isPrincipalKind && mode !== 'create'
    ? () => <ObjectPermissionsMatrix boundNodeData={boundResourceNode} resource={resource} compact />
    : undefined;
  const tabRenderers = {
    Statistics: () => <NativeProperties resource={resource} />,
    Dependencies: () => <NativeDependencies resource={resource} />,
    Data: () => <EmptyState message="Row data opens in the data grid." actionLabel={onOpenData ? 'Open data grid' : undefined}
      onAction={onOpenData ? () => onOpenData({resourceId, resourceKind, databaseTargetId}) : undefined} />,
    Indexes: () => <NativeChildList resource={resource} resources={resources} kind="index" />,
    Triggers: () => <NativeChildList resource={resource} resources={resources} kind="trigger" />,
    ...(renderPermissionsTab ? {Security: renderPermissionsTab, Privileges: renderPermissionsTab} : {}),
    ...tabRenderersProp,
  };
  const inspectedRecord = recordFromResource(resource, {form, resources});
  const resolvedVariant = variant || (typeof inspectedRecord.kind === 'string' && inspectedRecord.kind !== 'other'
    ? inspectedRecord.kind : null);
  const record = {
    ...(mode === 'create' ? initialRecord : {}),
    ...inspectedRecord,
    ...(nativeForm ? nativeInitialValues(nativeForm, resourceNative(resource)) : {}),
    ...(resolvedVariant ? {variant: resolvedVariant} : {}),
  };
  const notice = versionSupportNotice(versionSupport);
  const modeTitleVerb = mode === 'create' ? 'Create' : mode === 'inspect' ? 'Inspect' : 'Edit';
  const editor = <ObjectEditor form={form} mode={mode} resourceKind={resourceKind}
    readOnly={mode === 'inspect'}
    record={record} context={{...context, ...optionContext, target, target_resource: resource}}
    fixedFields={fixed}
    tabRenderers={tabRenderers}
    title={displayName ? `${modeTitleVerb} ${form.family_title.toLowerCase()} — ${displayName}` : undefined}
    plan={({draft}) => calls.plan({draft})}
    apply={({plan}) => calls.apply({plan})}
    onClose={onClose} onApplied={onApplied} />;
  return notice ? <Box><Banner status="info">{notice}</Banner>{editor}</Box> : editor;
}

ProviderObjectEditorHost.propTypes = {
  api: PropTypes.object.isRequired,
  endpointUrl: PropTypes.string.isRequired,
  engine: PropTypes.string.isRequired,
  version: PropTypes.string,
  resourceId: PropTypes.string,
  resourceKind: PropTypes.string.isRequired,
  databaseTargetId: PropTypes.string,
  mode: PropTypes.oneOf(['create', 'alter', 'inspect']),
  versionSupport: PropTypes.object,
  displayName: PropTypes.string,
  initialRecord: PropTypes.object,
  context: PropTypes.object,
  onClose: PropTypes.func,
  onApplied: PropTypes.func,
  tabRenderers: PropTypes.object,
  onOpenData: PropTypes.func,
  onAuthRequired: PropTypes.func,
  descriptorClient: PropTypes.object,
};
