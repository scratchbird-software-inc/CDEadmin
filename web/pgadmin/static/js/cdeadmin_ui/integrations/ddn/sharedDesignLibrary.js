/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import getApiInstance from 'sources/api_instance';
import {validateDDNSnapshot} from './contracts.js';

const ROOT = '/cdeadmin/api/projects';

export const DESIGN_SAVE_POINTS = Object.freeze([
  'draft',
  'in_progress',
  'in_review',
  'accepted',
]);

export const DESIGN_KINDS = Object.freeze([
  'erd',
  'cube',
  'question',
  'dashboard',
  'screen_mesh',
  'monitoring',
]);

export const ERD_MODELLING_LEVELS = Object.freeze([
  'conceptual',
  'logical',
  'physical',
  'deployment',
]);

function segment(value) {
  return encodeURIComponent(String(value));
}

function unwrap(response) {
  return response?.data?.data;
}

// A save route answers with the saved design directly, or nested under `saved`
// (the BI routes: {saved: {design}, question}); either way the new version is
// the one to reload. Reading only `res.design` left the session on the old head
// version after a BI save, so the next save was refused as stale.
export function savedVersionOf(res) {
  const candidates = [
    res?.design?.version?.version,
    res?.saved?.design?.version?.version,
    res?.saved?.version?.version,
    res?.version?.version,
    res?.design?.head_version,
    res?.saved?.design?.head_version,
    res?.head_version,
  ];
  const found = candidates.find((v) => Number.isInteger(v) && v > 0);
  return found ?? null;
}

export class DesignStoreClientError extends Error {
  constructor(error) {
    const response = error?.response?.data;
    super(
      response?.errormsg || error?.message || 'Design store request failed.'
    );
    this.name = 'DesignStoreClientError';
    this.code = response?.code || 'design_store_request_failed';
    this.status = error?.response?.status ?? 0;
    this.cause = error;
  }
}

async function callApi(fn) {
  try {
    return unwrap(await fn());
  } catch (error) {
    throw new DesignStoreClientError(error);
  }
}

/**
 * Shared client-side transport for the server-side DesignStore and
 * StoreDDNProcess (owner direction 2026-11-09 & 2026-11-10).
 */
export class DesignStoreClient {
  constructor(api = getApiInstance()) {
    this.api = api;
  }

  listDesigns(projectId, {kind = null, query = null} = {}) {
    const params = new URLSearchParams();
    if (kind) params.set('kind', kind);
    if (query) params.set('q', query);
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(`${ROOT}/${segment(projectId)}/designs${suffix}`)
    );
  }

  // Every type of diagram the notation has: [{id, label, method, kind, catalog}]. `catalog` types can be filled from a database.
  diagramTypes() {
    return callApi(() => this.api.get('/cdeadmin/api/ddn/types'));
  }

  // The first text of a new diagram, as a workspace snapshot
  newDiagram({type, title}) {
    return callApi(() => this.api.post('/cdeadmin/api/ddn/new', {type, title}));
  }

  listAllDesigns({kind = null} = {}) {
    const params = new URLSearchParams();
    if (Array.isArray(kind)) {
      if (kind.length) params.set('kind', kind.join(','));
    } else if (kind) {
      params.set('kind', String(kind));
    }
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() => this.api.get(`/cdeadmin/api/designs${suffix}`));
  }

  fetchDesignTiles(
    projectId,
    designId,
    {version = null, view = null, tileSize = 1024, coords = null} = {}
  ) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    if (view) params.set('view', String(view));
    if (tileSize) params.set('tile_size', String(tileSize));
    if (Array.isArray(coords) && coords.length) {
      params.set('coords', coords.join(','));
    } else if (typeof coords === 'string' && coords) {
      params.set('coords', coords);
    }
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/tiles${suffix}`
      )
    );
  }

  fetchDesignSvg(projectId, designId, {version = null, view = null} = {}) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    if (view) params.set('view', String(view));
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/svg${suffix}`
      )
    );
  }

  // A ranking, trend, list or map made from data the screen already shows; `workspace` is null when there is nothing to draw
  makeFigure(name, data) {
    return callApi(() => this.api.post('/cdeadmin/api/ddn/figure', {name, data}));
  }

  compileDdnScene({
    workspace = null,
    files = null,
    ddnText = null,
    entry = null,
    view = null,
    tileSize = 1024,
    coords = null,
    includeSvg = false,
    // The name the host gave a scene: more of its tiles are asked for with it, without sending the files again
    scene = null,
    // An element the person moved: {target, dx, dy}. The host changes the text and answers with the files and the new drawing
    place = null,
  } = {}) {
    if (scene) {
      return callApi(() => this.api.post('/cdeadmin/api/ddn/scene', {scene, coords, include_svg: Boolean(includeSvg)}));
    }
    return callApi(() =>
      this.api.post('/cdeadmin/api/ddn/scene', {
        place,
        workspace,
        files,
        ddn_text: ddnText,
        entry,
        view,
        tile_size: tileSize,
        coords: Array.isArray(coords) ? coords.join(',') : coords,
        include_svg: Boolean(includeSvg),
      })
    );
  }

  createDesign(projectId, payload) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, payload)
    );
  }

  importPhysicalErd(projectId, {key, title, workspace, note = ''}) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'import_physical_erd',
        key,
        title,
        workspace,
        note,
      })
    );
  }

  openSession(
    projectId,
    designId,
    {version = null, activeOnly = false, view = null, tileSize = 1024} = {}
  ) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    if (activeOnly) params.set('active_only', '1');
    if (view) params.set('view', view);
    if (tileSize) params.set('tile_size', String(tileSize));
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}${suffix}`
      )
    );
  }

  saveVersion(projectId, designId, payload) {
    return callApi(() =>
      this.api.put(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}`,
        payload
      )
    );
  }

  deleteDesign(projectId, designId, expectedHeadVersion = null) {
    return callApi(() =>
      this.api.delete(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}`,
        {data: {expected_head_version: expectedHeadVersion}}
      )
    );
  }

  listVersions(projectId, designId) {
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/versions`
      )
    );
  }

  advanceStatus(projectId, designId, version, status) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/versions/${segment(version)}/status`,
        {status}
      )
    );
  }

  acceptVersion(
    projectId,
    designId,
    version,
    {
      requireGitReview = false,
      gitReviewRef = null,
      endpointId = null,
      targetEngine = null,
      comment = '',
      materializationReviewed = false,
    } = {}
  ) {
    const body = {
      require_git_review: Boolean(requireGitReview),
      git_review_ref: gitReviewRef,
      comment,
      materialization_reviewed: Boolean(materializationReviewed),
    };
    if (endpointId !== null && endpointId !== undefined) {
      body.endpoint_id = endpointId;
    }
    if (targetEngine !== null && targetEngine !== undefined) {
      body.target_engine = targetEngine;
    }
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/versions/${segment(version)}/accept`,
        body
      )
    );
  }

  // What accepting a cube version would change in the database, without accepting or applying anything (a cube cannot be accepted until this was reviewed).
  acceptPreview(projectId, designId, version, {targetEngine = null} = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/versions/${segment(version)}/accept-preview`,
        targetEngine ? {target_engine: targetEngine} : {}
      )
    );
  }

  rollbackVersion(projectId, designId, version, {comment = ''} = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/versions/${segment(version)}/rollback`,
        {comment}
      )
    );
  }

  branchDraftFromAccepted(projectId, designId, {note = ''} = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/branch`,
        {note}
      )
    );
  }

  confirmBinding(projectId, designId, bindingId, {newTargetRef = null} = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/bindings/${segment(bindingId)}/confirm`,
        {new_target_ref: newTargetRef}
      )
    );
  }

  includeDesign(
    projectId,
    designId,
    {
      version = 1,
      dependsOnDesignId,
      pinVersion = true,
      explicitVersion = null,
    }
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/includes`,
        {
          version,
          depends_on_design_id: dependsOnDesignId,
          pin_version: Boolean(pinVersion),
          explicit_version: explicitVersion,
        }
      )
    );
  }

  computeLayout(
    projectId,
    designId,
    {
      ddnText = null,
      version = null,
      viewId = null,
      pinnedPositions = null,
      tileSize = 1024,
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/layout`,
        {
          ddn_text: ddnText,
          version,
          view_id: viewId,
          pinned_positions: pinnedPositions,
          tile_size: tileSize,
        }
      )
    );
  }

  exportDDN(projectId, designId, {version = null, entry = null, view = null} = {}) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    if (entry) params.set('entry', entry);
    if (view) params.set('view', view);
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/export${suffix}`
      )
    );
  }

  convertErdEngine(
    projectId,
    designId,
    {
      version = null,
      sourceEngine,
      targetEngine,
      customTypeMap = null,
      lossChoices = null,
      strict = true,
      saveVersion = false,
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/convert`,
        {
          version,
          source_engine: sourceEngine,
          target_engine: targetEngine,
          custom_type_map: customTypeMap,
          loss_choices: lossChoices,
          strict,
          save_version: saveVersion,
          note,
        }
      )
    );
  }

  computeErdDrift(projectId, designId, {version = null, liveNodes = []} = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/drift`,
        {
          version,
          live_nodes: liveNodes,
        }
      )
    );
  }

  createErdDesign(
    projectId,
    {
      key,
      title,
      conceptualEntities = [],
      logicalEntities = [],
      physicalTables = [],
      deploymentNodes = [],
      levelLinks = [],
      extensions = null,
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'create_erd',
        key,
        title,
        conceptual_entities: conceptualEntities,
        logical_entities: logicalEntities,
        physical_tables: physicalTables,
        deployment_nodes: deploymentNodes,
        level_links: levelLinks,
        extensions,
        note,
      })
    );
  }

  saveErdModel(
    projectId,
    designId,
    {
      title = null,
      expectedHeadVersion = null,
      conceptualEntities = [],
      logicalEntities = [],
      physicalTables = [],
      deploymentNodes = [],
      levelLinks = [],
      extensions = null,
      pinnedPositions = null,
      status = 'draft',
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/model`,
        {
          title,
          expected_head_version: expectedHeadVersion,
          conceptual_entities: conceptualEntities,
          logical_entities: logicalEntities,
          physical_tables: physicalTables,
          deployment_nodes: deploymentNodes,
          level_links: levelLinks,
          extensions,
          pinned_positions: pinnedPositions,
          status,
          note,
        }
      )
    );
  }

  previewErdAlterPlan(
    projectId,
    designId,
    {
      baseVersion = null,
      desiredVersion = null,
      selectedDifferenceIds = null,
      targetEngine = 'sqlite',
      catalogSnapshot = null,
      handoffOptions = null,
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/erd/alter-plan',
        {
          base_version: baseVersion,
          desired_version: desiredVersion,
          selected_difference_ids: selectedDifferenceIds,
          target_engine: targetEngine,
          catalog_snapshot: catalogSnapshot,
          handoff_options: handoffOptions,
        }
      )
    );
  }

  proposeErdDiagramChange(
    projectId,
    designId,
    {version = null, elementId, action, parameters = {}}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/drift`,
        {
          version,
          propose_change: true,
          element_id: elementId,
          action,
          parameters,
        }
      )
    );
  }

  createCubeDesign(
    projectId,
    {key, title, model = null, endpointId = null, note = ''}
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'create_cube',
        key,
        title,
        model,
        endpoint_id: endpointId,
        note,
      })
    );
  }

  importCubeFromStore(
    projectId,
    {key, endpointId, modelId, note = ''}
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'import_cube_store',
        key,
        endpoint_id: endpointId,
        model_id: modelId,
        note,
      })
    );
  }

  getCubeModel(projectId, designId, {version = null, locale = null} = {}) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    if (locale) {
      params.set('locale', String(locale));
    }
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/cube/model${suffix}`
      )
    );
  }

  saveCubeModel(
    projectId,
    designId,
    {
      expectedHeadVersion = null,
      model = null,
      ddnText = null,
      cubeNotes = null,
      pinnedPositions = null,
      status = 'draft',
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/cube/model`,
        {
          expected_head_version: expectedHeadVersion,
          model,
          ddn_text: ddnText,
          cube_notes: cubeNotes,
          pinned_positions: pinnedPositions,
          status,
          note,
        }
      )
    );
  }

  syncCubeActive(projectId, designId, {note = ''} = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/cube/sync-active',
        {note}
      )
    );
  }

  leaveCubeAccepted(
    projectId,
    designId,
    {
      mode = 'branch_minor_draft',
      targetVersion = null,
      endpointId = null,
      targetEngine = 'postgresql',
      note = '',
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/cube/leave-accepted',
        {
          mode,
          target_version: targetVersion,
          endpoint_id: endpointId,
          target_engine: targetEngine,
          note,
        }
      )
    );
  }

  previewCubeMaterializationPlan(
    projectId,
    designId,
    {
      baseVersion = null,
      desiredVersion = null,
      targetEngine = 'postgresql',
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/cube/materialization-plan',
        {
          base_version: baseVersion,
          desired_version: desiredVersion,
          target_engine: targetEngine,
        }
      )
    );
  }

  exportCubeInterchange(
    projectId,
    designId,
    {
      format = 'sml',
      version = null,
      includeCustomExtensions = true,
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/cube/export',
        {
          format,
          version,
          include_custom_extensions: Boolean(includeCustomExtensions),
        }
      )
    );
  }

  createBiQuestion(
    projectId,
    {
      key,
      title,
      question = null,
      endpointId = 'default-endpoint',
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'create_question',
        key,
        title,
        question,
        endpoint_id: endpointId,
        note,
      })
    );
  }

  createBiDashboard(projectId, {key, title, dashboard = null, note = ''}) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'create_dashboard',
        key,
        title,
        dashboard,
        note,
      })
    );
  }

  importBiSuperset(
    projectId,
    {
      bundle = null,
      zipBase64 = null,
      endpointId = 'default-endpoint',
      keyPrefix = 'superset',
    }
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'import_superset',
        bundle,
        zip_base64: zipBase64,
        endpoint_id: endpointId,
        key_prefix: keyPrefix,
      })
    );
  }

  importBiMetabase(
    projectId,
    {
      bundle = null,
      bundleBase64 = null,
      endpointId = 'default-endpoint',
      keyPrefix = 'metabase',
    }
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'import_metabase',
        bundle,
        bundle_base64: bundleBase64,
        endpoint_id: endpointId,
        key_prefix: keyPrefix,
      })
    );
  }

  importBiLegacy(
    projectId,
    {
      bundle = null,
      endpointId = 'default-endpoint',
      keyPrefix = 'legacy_bi',
    } = {}
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'import_legacy_bi',
        bundle,
        endpoint_id: endpointId,
        key_prefix: keyPrefix,
      })
    );
  }

  getBiModel(projectId, designId, {version = null} = {}) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/bi/model${suffix}`
      )
    );
  }

  saveBiModel(
    projectId,
    designId,
    {
      expectedHeadVersion = null,
      question = null,
      dashboard = null,
      ddnText = null,
      questionNotes = null,
      dashboardNotes = null,
      pinnedPositions = null,
      status = 'draft',
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/bi/model`,
        {
          expected_head_version: expectedHeadVersion,
          question,
          dashboard,
          ddn_text: ddnText,
          question_notes: questionNotes,
          dashboard_notes: dashboardNotes,
          pinned_positions: pinnedPositions,
          status,
          note,
        }
      )
    );
  }

  biSqlBridge(
    projectId,
    designId,
    {
      action = 'compile_sql',
      version = null,
      sbsql = null,
      question = null,
      dashboard = null,
      dialect = 'sqlite',
      parameterValues = null,
      sql = '',
      name = '',
      endpointId = 'default-endpoint',
      parameterTypes = null,
      saveVersion = false,
      note = '',
      cardId = '',
      activeFilters = null,
      crossFilters = null,
      clickedRow = null,
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/bi/sql-bridge',
        {
          action,
          version,
          sbsql,
          question,
          dashboard,
          dialect,
          parameter_values: parameterValues,
          sql,
          name,
          endpoint_id: endpointId,
          parameter_types: parameterTypes,
          save_version: saveVersion,
          note,
          card_id: cardId,
          active_filters: activeFilters,
          cross_filters: crossFilters,
          clicked_row: clickedRow,
        }
      )
    );
  }

  listBiOutwardEffects(projectId, designId) {
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/bi/outward-review'
      )
    );
  }

  reviewBiOutwardEffect(
    projectId,
    designId,
    {
      effectKind,
      enabled = false,
      config = null,
      publisherUserId = null,
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/bi/outward-review',
        {
          action: 'review',
          effect_kind: effectKind,
          enabled: Boolean(enabled),
          config,
          publisher_user_id: publisherUserId,
        }
      )
    );
  }

  mintBiDeviceToken(
    projectId,
    designId,
    {
      publicationId,
      deviceLabel = 'kiosk',
      lockedFilters = null,
      expiresAt = null,
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/bi/outward-review',
        {
          action: 'mint_token',
          publication_id: publicationId,
          device_label: deviceLabel,
          locked_filters: lockedFilters,
          expires_at: expiresAt,
        }
      )
    );
  }

  submitBiActionReview(
    projectId,
    designId,
    {
      actionButtonId,
      parameterValues = {},
      dialect = 'postgresql',
      version = null,
      dryRun = false,
      approvers = [],
      idempotencyKey = null,
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/bi/action-review',
        {
          action_button_id: actionButtonId,
          parameter_values: parameterValues,
          dialect,
          version,
          dry_run: Boolean(dryRun),
          approvers,
          idempotency_key: idempotencyKey,
        }
      )
    );
  }

  readBiCollectorPanel(
    projectId,
    designId,
    {cardId, version = null, nowIso = null} = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/bi/collector-panel',
        {
          card_id: cardId,
          version,
          now_iso: nowIso,
        }
      )
    );
  }

  proposeBiAiDraft(
    projectId,
    {
      prompt,
      endpointId = 'default-endpoint',
      schemaHint = null,
      targetDesignId = null,
      byokApiKey = null,
    }
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/bi/ai-draft`, {
        prompt,
        endpoint_id: endpointId,
        schema_hint: schemaHint,
        target_design_id: targetDesignId,
        byok_api_key: byokApiKey,
      })
    );
  }

  listDescriptorForms(engine = '') {
    const params = new URLSearchParams();
    if (engine) params.set('engine', String(engine));
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(`/cdeadmin/api/ui/descriptor-forms${suffix}`)
    );
  }

  createScreenMesh(
    projectId,
    {key, title, mesh = null, formReference = null, note = ''}
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'create_screen_mesh',
        key,
        title,
        mesh,
        form_reference: formReference,
        note,
      })
    );
  }

  importDescriptorMesh(
    projectId,
    {
      key = null,
      engine = null,
      formKey = null,
      formReference = null,
      qaManifest = null,
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/designs`, {
        mode: 'import_descriptor_mesh',
        key,
        engine,
        form_key: formKey,
        form_reference: formReference,
        qa_manifest: qaManifest,
        note,
      })
    );
  }

  getScreenMeshModel(projectId, designId, {version = null} = {}) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/screen-mesh/model${suffix}`
      )
    );
  }

  saveScreenMeshModel(
    projectId,
    designId,
    {
      expectedHeadVersion = null,
      mesh = null,
      ddnText = null,
      pinnedPositions = null,
      status = 'draft',
      note = '',
    }
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/screen-mesh/model',
        {
          expected_head_version: expectedHeadVersion,
          mesh,
          ddn_text: ddnText,
          pinned_positions: pinnedPositions,
          status,
          note,
        }
      )
    );
  }

  uploadScreenMeshScreenshot(
    projectId,
    designId,
    {imageBase64, mediaType = 'image/png', screenId = null, note = ''}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/screen-mesh/screenshot',
        {
          image_base64: imageBase64,
          media_type: mediaType,
          screen_id: screenId,
          note,
        }
      )
    );
  }

  redactScreenMeshScreenshot(
    projectId,
    designId,
    {regions, screenId = null, note = ''}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/screen-mesh/redact',
        {
          regions,
          screen_id: screenId,
          note,
        }
      )
    );
  }

  queryScreenMeshUsage(
    projectId,
    {targetRef = '', targetKind = '', includeSuspect = true} = {}
  ) {
    const params = new URLSearchParams();
    if (targetRef) params.set('target_ref', String(targetRef));
    if (targetKind) params.set('target_kind', String(targetKind));
    params.set('include_suspect', includeSuspect ? '1' : '0');
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/screen-mesh/usage?${params.toString()}`
      )
    );
  }

  screenMeshBlobUrl(projectId, designId, sha256) {
    return (
      `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
      `/blobs/${segment(sha256)}`
    );
  }

  gitOperation(
    projectId,
    designId,
    {
      action = 'drift',
      repository = '',
      repoRoot = '',
      path = '',
      branch = 'main',
      version = null,
      commit = false,
      note = '',
    } = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/git`,
        {
          action,
          repository,
          repo_root: repoRoot || repository,
          path,
          branch,
          version,
          commit,
          note,
        }
      )
    );
  }

  queryWhereUsed(
    projectId,
    {targetRef = '', targetKind = '', designId = '', includeSuspect = true} = {}
  ) {
    const params = new URLSearchParams();
    if (targetRef) params.set('target_ref', String(targetRef));
    if (targetKind) params.set('target_kind', String(targetKind));
    if (designId) params.set('design_id', String(designId));
    params.set('include_suspect', includeSuspect ? '1' : '0');
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/where-used?${params.toString()}`
      )
    );
  }

  diffDesignVersions(projectId, designId, {baseVersion, targetVersion} = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/diff`,
        {
          base_version: Number(baseVersion),
          target_version: Number(targetVersion),
        }
      )
    );
  }

  importErdExternal(projectId, payload = {}) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/erd/import`, payload)
    );
  }

  inspectErdElements(projectId, designId, {version = null} = {}) {
    const params = new URLSearchParams();
    if (version !== null && version !== undefined) {
      params.set('version', String(version));
    }
    const suffix = params.toString() ? `?${params.toString()}` : '';
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          `/erd/elements${suffix}`
      )
    );
  }

  mutateErdElements(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/elements`,
        payload
      )
    );
  }

  promoteErdWhiteboard(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/erd/promote-whiteboard',
        payload
      )
    );
  }

  evaluateErdStandards(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/standards`,
        payload
      )
    );
  }

  // Markdown documents of a project (DP-DOC-04, 05, 07): the text as blocks with its links resolved, a file in one format, and a search.
  documentsPreview(projectId, payload = {}) {
    return callApi(() => this.api.post(`${ROOT}/${segment(projectId)}/documents/preview`, payload));
  }

  documentsPublish(projectId, payload = {}) {
    return callApi(() => this.api.post(`${ROOT}/${segment(projectId)}/documents/publish`, payload));
  }

  documentsSearch(projectId, payload = {}) {
    return callApi(() => this.api.post(`${ROOT}/${segment(projectId)}/documents/search`, payload));
  }

  // The data dictionary of a model (DP-DOC): action read, save, history, compare, plan or submit_review.
  erdDictionary(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/dictionary`,
        payload
      )
    );
  }

  deployErdPlan(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/erd/deploy`,
        payload
      )
    );
  }

  checkCubeConnection(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/cube/check-connection',
        payload
      )
    );
  }

  reduceCubeAggregations(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/cube/reduce-aggregations',
        payload
      )
    );
  }

  tryCubeQuery(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/cube/try-query',
        payload
      )
    );
  }

  proposeCubeAiDraft(projectId, payload = {}) {
    return callApi(() =>
      this.api.post(`${ROOT}/${segment(projectId)}/cube/ai-draft`, payload)
    );
  }

  listBiDeviceTokens(projectId, designId) {
    return callApi(() =>
      this.api.get(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/bi/devices`
      )
    );
  }

  manageBiDeviceTokens(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}/bi/devices`,
        payload
      )
    );
  }

  biKioskUrl(publicationId, token = '') {
    const base = `/cdeadmin/designs/kiosk/${segment(publicationId)}`;
    return token ? `${base}#token=${encodeURIComponent(String(token))}` : base;
  }

  traceScreenMeshScreenshot(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/screen-mesh/trace',
        payload
      )
    );
  }

  getScreenMeshFieldSpec(
    projectId,
    designId,
    {format = 'json', version = null, catalogMetadata = null} = {}
  ) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/screen-mesh/field-spec',
        {
          format,
          version,
          catalog_metadata: catalogMetadata,
        }
      )
    );
  }

  compareScreenMeshScreenshots(projectId, designId, payload = {}) {
    return callApi(() =>
      this.api.post(
        `${ROOT}/${segment(projectId)}/designs/${segment(designId)}` +
          '/screen-mesh/compare-screenshot',
        payload
      )
    );
  }
}

/**
 * Shared task-designer session controller used by the ERD, cube, BI and
 * screen-mesh designers. Delegates calculation, layered layout and tiling
 * to the server while exposing validated SBN snapshots for the single
 * shared DDNViewerSurface.
 */
export class SharedDDNTaskController {
  constructor({
    client = new DesignStoreClient(),
    projectId,
    designId,
    kind = 'erd',
    tileSize = 1024,
  }) {
    if (!projectId || !designId) {
      throw new Error('projectId and designId are required.');
    }
    this.client = client;
    this.projectId = projectId;
    this.designId = designId;
    this.kind = kind;
    this.tileSize = tileSize;
    this.session = null;
    this.pinnedPositions = {};
    this.listeners = new Set();
  }

  subscribe(listener) {
    if (typeof listener !== 'function') {
      throw new TypeError('Listener must be a function.');
    }
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  _emit(event) {
    for (const listener of this.listeners) {
      listener(this.state(), event);
    }
  }

  state() {
    if (!this.session) {
      return Object.freeze({
        loaded: false,
        projectId: this.projectId,
        designId: this.designId,
        kind: this.kind,
      });
    }
    const {
      design,
      workspace,
      layout,
      scene,
      resolved_includes,
      binding_summary,
    } = this.session;
    return Object.freeze({
      loaded: true,
      projectId: this.projectId,
      designId: this.designId,
      kind: design.kind,
      title: design.title,
      headVersion: design.head_version,
      activeVersion: design.active_version,
      currentVersion: design.version.version,
      status: design.version.status,
      workspace: validateDDNSnapshot(workspace),
      layout,
      scene: scene || null,
      tiles: scene?.tiles || layout?.tiles || [],
      resolvedIncludes: resolved_includes || [],
      bindings: design.bindings || [],
      bindingSummary: binding_summary || {
        total: 0,
        valid: 0,
        suspect: 0,
        unknown: 0,
      },
      pinnedPositions: {...this.pinnedPositions},
    });
  }

  async load({version = null, activeOnly = false, view = null} = {}) {
    this.session = await this.client.openSession(this.projectId, this.designId, {
      version,
      activeOnly,
      view,
      tileSize: this.tileSize,
    });
    this._emit({type: 'loaded'});
    return this.state();
  }

  pinNode(nodeId, x, y, pinned = true) {
    this.pinnedPositions[nodeId] = {
      x: Number(x),
      y: Number(y),
      pinned: Boolean(pinned),
    };
    this._emit({type: 'pin-changed', nodeId});
  }

  visibleTiles(viewportBounds) {
    const tiles = this.session?.layout?.tiles || [];
    if (!viewportBounds) return tiles;
    const {min_x, min_y, max_x, max_y} = viewportBounds;
    return tiles.filter(
      (t) =>
        !(
          t.bounds.max_x < min_x ||
          t.bounds.min_x > max_x ||
          t.bounds.max_y < min_y ||
          t.bounds.min_y > max_y
        )
    );
  }

  async save({
    ddnOrWorkspace = null,
    status = 'draft',
    note = '',
    allowConflictNote = false,
  } = {}) {
    if (!this.session) {
      throw new Error('Load the design session before saving.');
    }
    const source = ddnOrWorkspace || this.session.workspace;
    const res = await this.client.saveVersion(this.projectId, this.designId, {
      expected_head_version: this.session.design.head_version,
      workspace: typeof source === 'object' ? source : undefined,
      ddn_text: typeof source === 'string' ? source : undefined,
      pinned_positions: this.pinnedPositions,
      status,
      note,
      allow_conflict_note: allowConflictNote,
    });
    const savedVersion = savedVersionOf(res);
    await this.load(savedVersion ? {version: savedVersion} : {});
    this._emit({type: 'saved', version: savedVersion});
    return this.state();
  }

  async advanceStatus(targetStatus) {
    if (!this.session) throw new Error('Design session is not loaded.');
    await this.client.advanceStatus(
      this.projectId,
      this.designId,
      this.session.design.version.version,
      targetStatus
    );
    return this.load({version: this.session.design.version.version});
  }

  async acceptPreview({targetEngine = null} = {}) {
    if (!this.session) throw new Error('Design session is not loaded.');
    return this.client.acceptPreview(this.projectId, this.designId, this.session.design.version.version, {targetEngine});
  }

  async accept({
    requireGitReview = false,
    gitReviewRef = null,
    endpointId = null,
    targetEngine = null,
    comment = '',
    materializationReviewed = false,
  } = {}) {
    if (!this.session) throw new Error('Design session is not loaded.');
    const accepted = await this.client.acceptVersion(
      this.projectId,
      this.designId,
      this.session.design.version.version,
      {requireGitReview, gitReviewRef, endpointId, targetEngine, comment, materializationReviewed}
    );
    await this.load({version: this.session.design.version.version});
    return accepted;
  }

  async confirmSuspectBinding(bindingId, newTargetRef = null) {
    await this.client.confirmBinding(this.projectId, this.designId, bindingId, {
      newTargetRef,
    });
    return this.load({version: this.session?.design?.version?.version});
  }

  async branchDraft({note = ''} = {}) {
    const branched = await this.client.branchDraftFromAccepted(
      this.projectId,
      this.designId,
      {note}
    );
    return this.load({version: branched.head_version});
  }

  async rollback(version, {comment = ''} = {}) {
    await this.client.rollbackVersion(
      this.projectId,
      this.designId,
      version,
      {comment}
    );
    return this.load({version});
  }

  async convertErdEngine(options) {
    const result = await this.client.convertErdEngine(
      this.projectId,
      this.designId,
      {
        version: this.session?.design?.version?.version ?? null,
        ...options,
      }
    );
    if (options?.saveVersion) {
      const nextVer =
        result?.saved?.design?.version?.version ??
        result?.saved?.head_version ??
        null;
      await this.load(nextVer ? {version: nextVer} : {});
    }
    return result;
  }

  inspectErdElements({version = null} = {}) {
    return this.client.inspectErdElements(this.projectId, this.designId, {
      version: version ?? this.session?.design?.version?.version ?? null,
    });
  }

  async mutateErdElements(payload = {}) {
    const res = await this.client.mutateErdElements(
      this.projectId,
      this.designId,
      {
        expected_head_version: this.session?.design?.head_version ?? null,
        ...payload,
      }
    );
    const nextVer =
      res?.design?.version?.version ?? res?.head_version ?? null;
    await this.load(nextVer ? {version: nextVer} : {});
    return res;
  }

  async promoteErdWhiteboard(payload = {}) {
    const res = await this.client.promoteErdWhiteboard(
      this.projectId,
      this.designId,
      {
        expected_head_version: this.session?.design?.head_version ?? null,
        ...payload,
      }
    );
    if (payload?.save_version !== false) {
      const nextVer =
        res?.design?.version?.version ?? res?.head_version ?? null;
      await this.load(nextVer ? {version: nextVer} : {});
    }
    return res;
  }

  async evaluateErdStandards(payload = {}) {
    const res = await this.client.evaluateErdStandards(
      this.projectId,
      this.designId,
      {
        version: this.session?.design?.version?.version ?? null,
        expected_head_version: this.session?.design?.head_version ?? null,
        ...payload,
      }
    );
    if (
      payload?.action === 'apply_fixes' ||
      payload?.action === 'save_waivers'
    ) {
      const nextVer =
        res?.design?.version?.version ?? res?.head_version ?? null;
      await this.load(nextVer ? {version: nextVer} : {});
    }
    return res;
  }

  deployErdPlan(payload = {}) {
    return this.client.deployErdPlan(this.projectId, this.designId, {
      desired_version: this.session?.design?.version?.version ?? null,
      ...payload,
    });
  }

  checkCubeConnection(payload = {}) {
    return this.client.checkCubeConnection(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      ...payload,
    });
  }

  async reduceCubeAggregations(payload = {}) {
    const res = await this.client.reduceCubeAggregations(
      this.projectId,
      this.designId,
      {
        version: this.session?.design?.version?.version ?? null,
        expected_head_version: this.session?.design?.head_version ?? null,
        ...payload,
      }
    );
    if (payload?.save_version) {
      const nextVer =
        res?.design?.version?.version ?? res?.head_version ?? null;
      await this.load(nextVer ? {version: nextVer} : {});
    }
    return res;
  }

  tryCubeQuery(payload = {}) {
    return this.client.tryCubeQuery(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      ...payload,
    });
  }

  listBiDeviceTokens() {
    return this.client.listBiDeviceTokens(this.projectId, this.designId);
  }

  manageBiDeviceTokens(payload = {}) {
    return this.client.manageBiDeviceTokens(
      this.projectId,
      this.designId,
      payload
    );
  }

  async traceScreenMeshScreenshot(payload = {}) {
    const res = await this.client.traceScreenMeshScreenshot(
      this.projectId,
      this.designId,
      {
        expected_head_version: this.session?.design?.head_version ?? null,
        ...payload,
      }
    );
    const nextVer =
      res?.design?.version?.version ?? res?.head_version ?? null;
    await this.load(nextVer ? {version: nextVer} : {});
    return res;
  }

  getScreenMeshFieldSpec(options = {}) {
    return this.client.getScreenMeshFieldSpec(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      ...options,
    });
  }

  async compareScreenMeshScreenshots(payload = {}) {
    const res = await this.client.compareScreenMeshScreenshots(
      this.projectId,
      this.designId,
      payload
    );
    if (payload?.replace_screenshot) {
      const nextVer =
        res?.design?.version?.version ?? res?.head_version ?? null;
      await this.load(nextVer ? {version: nextVer} : {});
    }
    return res;
  }

  queryWhereUsed(options = {}) {
    return this.client.queryWhereUsed(this.projectId, {
      designId: this.designId,
      ...options,
    });
  }

  diffDesignVersions(options = {}) {
    return this.client.diffDesignVersions(
      this.projectId,
      this.designId,
      options
    );
  }

  previewErdAlterPlan(options = {}) {
    return this.client.previewErdAlterPlan(this.projectId, this.designId, {
      desiredVersion: this.session?.design?.version?.version ?? null,
      ...options,
    });
  }

  computeErdDrift({liveNodes = []} = {}) {
    return this.client.computeErdDrift(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      liveNodes,
    });
  }

  proposeErdDiagramChange({elementId, action, parameters = {}}) {
    return this.client.proposeErdDiagramChange(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      elementId,
      action,
      parameters,
    });
  }

  getCubeModel({version = null, locale = null} = {}) {
    return this.client.getCubeModel(this.projectId, this.designId, {
      version: version ?? this.session?.design?.version?.version ?? null,
      locale,
    });
  }

  async saveCubeModel({
    model = null,
    ddnText = null,
    cubeNotes = null,
    status = 'draft',
    note = '',
  } = {}) {
    if (!this.session) {
      throw new Error('Load the cube session before saving.');
    }
    const res = await this.client.saveCubeModel(
      this.projectId,
      this.designId,
      {
        expectedHeadVersion: this.session.design.head_version,
        model,
        ddnText,
        cubeNotes,
        pinnedPositions: this.pinnedPositions,
        status,
        note,
      }
    );
    const savedVersion = savedVersionOf(res);
    await this.load(savedVersion ? {version: savedVersion} : {});
    this._emit({type: 'saved', version: savedVersion});
    return res;
  }

  async syncCubeActive({note = ''} = {}) {
    const res = await this.client.syncCubeActive(this.projectId, this.designId, {
      note,
    });
    if (res?.merged && res?.design?.version?.version) {
      await this.load({version: res.design.version.version});
    }
    return res;
  }

  async leaveCubeAccepted(options = {}) {
    const res = await this.client.leaveCubeAccepted(
      this.projectId,
      this.designId,
      options
    );
    const nextVer =
      res?.design?.version?.version ?? res?.design?.head_version ?? null;
    if (nextVer) {
      await this.load({version: nextVer});
    }
    return res;
  }

  previewCubeMaterializationPlan(options = {}) {
    return this.client.previewCubeMaterializationPlan(
      this.projectId,
      this.designId,
      {
        desiredVersion: this.session?.design?.version?.version ?? null,
        ...options,
      }
    );
  }

  exportCubeInterchange(options = {}) {
    return this.client.exportCubeInterchange(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      ...options,
    });
  }

  getBiModel({version = null} = {}) {
    return this.client.getBiModel(this.projectId, this.designId, {
      version: version ?? this.session?.design?.version?.version ?? null,
    });
  }

  async saveBiModel({
    question = null,
    dashboard = null,
    ddnText = null,
    questionNotes = null,
    dashboardNotes = null,
    status = 'draft',
    note = '',
  } = {}) {
    if (!this.session) {
      throw new Error('Load the BI design session before saving.');
    }
    const res = await this.client.saveBiModel(this.projectId, this.designId, {
      expectedHeadVersion: this.session.design.head_version,
      question,
      dashboard,
      ddnText,
      questionNotes,
      dashboardNotes,
      pinnedPositions: this.pinnedPositions,
      status,
      note,
    });
    const savedVersion = savedVersionOf(res);
    await this.load(savedVersion ? {version: savedVersion} : {});
    this._emit({type: 'saved', version: savedVersion});
    return res;
  }

  async biSqlBridge(options = {}) {
    const res = await this.client.biSqlBridge(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      ...options,
    });
    if (options?.saveVersion && res?.saved?.design?.version?.version) {
      await this.load({version: res.saved.design.version.version});
    }
    return res;
  }

  listBiOutwardEffects() {
    return this.client.listBiOutwardEffects(this.projectId, this.designId);
  }

  reviewBiOutwardEffect(options = {}) {
    return this.client.reviewBiOutwardEffect(
      this.projectId,
      this.designId,
      options
    );
  }

  mintBiDeviceToken(options = {}) {
    return this.client.mintBiDeviceToken(
      this.projectId,
      this.designId,
      options
    );
  }

  submitBiActionReview(options = {}) {
    return this.client.submitBiActionReview(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      ...options,
    });
  }

  readBiCollectorPanel(options = {}) {
    return this.client.readBiCollectorPanel(this.projectId, this.designId, {
      version: this.session?.design?.version?.version ?? null,
      ...options,
    });
  }

  getScreenMeshModel({version = null} = {}) {
    return this.client.getScreenMeshModel(this.projectId, this.designId, {
      version: version ?? this.session?.design?.version?.version ?? null,
    });
  }

  async saveScreenMeshModel({
    mesh = null,
    ddnText = null,
    status = 'draft',
    note = '',
  } = {}) {
    if (!this.session) {
      throw new Error('Load the Screen Mesh session before saving.');
    }
    const res = await this.client.saveScreenMeshModel(
      this.projectId,
      this.designId,
      {
        expectedHeadVersion: this.session.design.head_version,
        mesh,
        ddnText,
        pinnedPositions: this.pinnedPositions,
        status,
        note,
      }
    );
    const savedVersion = savedVersionOf(res);
    await this.load(savedVersion ? {version: savedVersion} : {});
    this._emit({type: 'saved', version: savedVersion});
    return res;
  }

  async uploadScreenMeshScreenshot(options = {}) {
    const res = await this.client.uploadScreenMeshScreenshot(
      this.projectId,
      this.designId,
      options
    );
    if (res?.design?.version?.version) {
      await this.load({version: res.design.version.version});
    }
    return res;
  }

  async redactScreenMeshScreenshot(options = {}) {
    const res = await this.client.redactScreenMeshScreenshot(
      this.projectId,
      this.designId,
      options
    );
    if (res?.design?.version?.version) {
      await this.load({version: res.design.version.version});
    }
    return res;
  }

  queryScreenMeshUsage(options = {}) {
    return this.client.queryScreenMeshUsage(this.projectId, options);
  }

  screenMeshBlobUrl(sha256) {
    return this.client.screenMeshBlobUrl(
      this.projectId,
      this.designId,
      sha256
    );
  }

  async gitOperation(options = {}) {
    const res = await this.client.gitOperation(
      this.projectId,
      this.designId,
      options
    );
    if (options?.action === 'load' && res?.head_version) {
      await this.load({version: res.head_version});
    }
    return res;
  }
}
