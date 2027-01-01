/////////////////////////////////////////////////////////////
// Activated AI Interface command authority and session runtime.
/////////////////////////////////////////////////////////////

import {immutable, noRawSecrets, plainObject, platformValue} from
  '../../platform/serviceUtils';
import {validateAIAsset} from './AIAssetContracts';
import {aiActor, exactLifecycleObject} from './AILifecycleContracts';
import {adaptAIFormCommandArguments} from './AIFormCommandAdapter';

export const AI_INTERFACE_RUNTIME_SERVICE_ID =
  'cdeadmin.ai_interface.runtime';
export const AI_SESSION_TURN_TASK = 'cdeadmin.ai-interface.session-turn';

function actor(context, permission) { return aiActor(context, permission); }
function required(value, label) { return platformValue(value, label, 2048); }
function referenceArray(value, label, {empty=false}={}) {
  if(!Array.isArray(value) || (!empty && !value.length)) throw new TypeError(
    `${label} must be ${empty ? 'an' : 'a non-empty'} array.`
  );
  const result = value.map((item) => required(item, `${label} reference`));
  if(new Set(result).size !== result.length) throw new TypeError(
    `${label} contains duplicate references.`
  );
  return result;
}
function exact(input, fields, label) {
  exactLifecycleObject(input, fields, label);
  return input;
}
function sessionView(record) {
  return immutable({...record, context: record.context.map((item) => immutable({...item})),
    messages: record.messages.map((item) => immutable({...item}))});
}
function retention(input) {
  return validateAIAsset('AIRetentionPolicy', input);
}

function usageCostView(record) {
  if(record.usage == null) return null;
  const usage = {...record.usage};
  if(usage.cost == null) usage.cost = usage.actualCost ??
    usage.estimatedCost ?? 'unknown';
  return immutable({...record, usage: immutable(usage)});
}

export class AIInterfaceRuntimeService {
  constructor({assets, connectors, plans, planExecution, queries, audit,
    emergency, backgroundRuns, tasks, toolCatalog=null,
    modelTester=null, sessionResponder=null, discoveryResponder=null, conversations=null, columnRules=null, discoveryIndex=null, secrets=null}={}) {
    const requiredAuthorities = {assets: ['save'], connectors: ['create', 'get'],
      plans: ['create', 'get'], planExecution: ['execute', 'cancel'],
      queries: ['compile', 'review', 'execute'], audit: ['append', 'export'],
      emergency: ['snapshot', 'disableAll'], backgroundRuns: ['start', 'cancel'],
      tasks: ['register', 'submit', 'wait', 'cancel', 'list']};
    const supplied = {assets, connectors, plans, planExecution, queries, audit,
      emergency, backgroundRuns, tasks};
    for(const [name, methods] of Object.entries(requiredAuthorities)) {
      const authority = supplied[name];
      if(!authority || methods.some((method) =>
        typeof authority[method] !== 'function')) throw new TypeError(
        `AI Interface runtime requires complete ${name} authority.`
      );
    }
    if(toolCatalog && (typeof toolCatalog.publish !== 'function' ||
        typeof toolCatalog.propose !== 'function' ||
        typeof toolCatalog.invokeCommand !== 'function')) throw new TypeError(
      'AI Interface tool-catalog authority is incomplete.'
    );
    if(modelTester !== null && typeof modelTester !== 'function') throw new TypeError(
      'AI model test authority must be callable.'
    );
    if(sessionResponder !== null && typeof sessionResponder !== 'function') throw new TypeError(
      'AI session response authority must be callable.'
    );
    if(discoveryResponder !== null && typeof discoveryResponder !== 'function') {
      throw new TypeError('AI Discovery response authority must be callable.');
    }
    this.assets = assets; this.connectors = connectors; this.plans = plans;
    this.planExecution = planExecution; this.queries = queries; this.audit = audit;
    this.emergency = emergency; this.backgroundRuns = backgroundRuns;
    this.tasks = tasks; this.toolCatalog = toolCatalog;
    this.modelTester = modelTester; this.sessionResponder = sessionResponder;
    this.discoveryResponder = discoveryResponder;
    // the host's record of this person's conversations (null without the host): listed, reopened and closed there
    this.conversations = conversations; this.hostConversations = [];
    // the host's column sensitivity rules for the project on screen (null without the host)
    this.columnRuleHost = columnRules; this.hostColumnRules = [];
    // the host's index of table and column names a model may search (null without the host)
    this.discoveryHost = discoveryIndex; this.hostDiscoveryIndex = [];
    // the host's vault: a key typed into a credential field goes there once and only a reference is kept (null without the host)
    this.secretHost = secrets;
    this.sessions = new Map(); this.savedAssets = new Map(); this.sequence = 0;
    this.unregisterTurn = tasks.register(AI_SESSION_TURN_TASK,
      (request, taskContext) => this._runTurn(request, taskContext));
  }

  dispose() { this.unregisterTurn?.(); this.unregisterTurn = null; }

  capabilities() {
    return immutable({modelTesting: this.modelTester !== null,
      sessionTurns: this.sessionResponder !== null,
      discoveryAssistance: this.discoveryResponder !== null,
      toolCatalog: this.toolCatalog !== null,
      connectorClasses: this.connectors.adapters.list().map((item) =>
        item.connectorClass)});
  }

  screenData(screenId) {
    const name = String(screenId).replace('cdeadmin.ai_interface.', '');
    const values = {
      ai_workbench: this.listSessions(), session_history: this._historyRows(),
      database_connectors: this.connectors.list(),
      connector_health: this.connectors.list(), mcp_connectors: this.connectors.list()
        .filter((item) => ['scratchbird_mcp', 'mcp_generic'].includes(
          item.profile.connectorClass)),
      agent_profiles: [...this.savedAssets.values()].filter((item) =>
        item.assetKind === 'AIAgentProfile'),
      model_providers: [...this.savedAssets.values()].filter((item) =>
        item.assetKind === 'AIModelProfile'),
      plan_review: this.plans.list(), run_monitor: [...this.tasks.list(),
        ...this.planExecution.runs.values(), ...this.backgroundRuns.runs.values()],
      audit: this.audit.list(), usage_cost: this.audit.list()
        .map(usageCostView).filter(Boolean),
      ai_admin: [this.emergency.snapshot()], column_rules: this.hostColumnRules, discovery_index: this.hostDiscoveryIndex,
    };
    return immutable(values[name] ?? []);
  }

  listSessions() {
    return immutable([...this.sessions.values()].map(sessionView).sort((left, right) =>
      right.updatedAt.localeCompare(left.updatedAt)));
  }

  // The host's conversations that are not open as a session here, as rows beside the open sessions. A row is the host's
  // listing, a display copy; opening one reads its turns from the host again.
  _historyRows() {
    const open = new Set([...this.sessions.values()].map((item) => item.conversationId).filter(Boolean));
    const saved = this.hostConversations.filter((item) => !open.has(item.conversationId)).map((item) => immutable({
      sessionId: item.conversationId, conversationId: item.conversationId, name: item.title,
      agentProfileRef: item.agentProfileId, projectId: item.projectId ?? null, mode: 'ASK', turns: item.turns,
      state: item.closed ? 'archived' : 'saved', archived: item.closed, hostConversation: true,
      createdAt: item.started, updatedAt: item.last}));
    return immutable([...this.listSessions(), ...saved]);
  }

  // Read the host's list of this person's conversations in a project, for the history screen.
  async refreshConversations(projectId) {
    if(!this.conversations || !projectId) { this.hostConversations = []; return this.hostConversations; }
    const answer = await this.conversations.conversations(projectId);
    this.hostConversations = (answer.conversations ?? []).map((item) => ({...item, projectId}));
    return this.hostConversations;
  }

  // Read the host's column sensitivity rules for a project, for the rules screen.
  async refreshColumnRules(projectId) {
    if(!this.columnRuleHost || !projectId) { this.hostColumnRules = []; return this.hostColumnRules; }
    const answer = await this.columnRuleHost.columnRules(projectId);
    this.hostColumnRules = (answer.rules ?? []).map((item) => immutable({...item, projectId,
      id: `${item.connectorId}::${item.column}`}));
    return this.hostColumnRules;
  }

  /**
   * A form's credential field: a reference (`cde-secret://ai/<name>`) is kept as it is; anything else is a key, and it is sent once to
   * the host's vault under a name made from the form and the profile name, and replaced by the reference. The key is in no returned
   * value. A reference the host does not resolve (another scheme) is refused rather than saved.
   */
  async secureFormCredentials(args) {
    if(!args?.formId || !args.values || !Array.isArray(args.secretFieldIds) || !args.secretFieldIds.length) return args;
    const values = {...args.values};
    for(const fieldId of args.secretFieldIds) {
      const raw = values[fieldId];
      if(raw === null || raw === undefined || raw === '') continue;
      const text = String(raw);
      if(/^cde-secret:\/\/ai\/[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/.test(text)) continue;
      if(/^[A-Za-z][A-Za-z0-9+.-]*:\/\//.test(text)) throw new Error(
        'Only cde-secret://ai/<name> references are resolved by the host. Type the key itself to store it in the host vault.');
      if(!this.secretHost) throw new Error('A key is stored by the host, and the host is not available.');
      const slug = String(values.name ?? fieldId).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 48) || fieldId;
      const name = `${args.formId.replace(/^ai\./, '').replace(/_/g, '-')}-${slug}`;
      await this.secretHost.putSecret(name, text);
      values[fieldId] = `cde-secret://ai/${name}`;
    }
    return {...args, values};
  }

  // Read what the host has indexed for a project, for the index screen.
  async refreshDiscoveryIndex(projectId) {
    if(!this.discoveryHost || !projectId) { this.hostDiscoveryIndex = []; return this.hostDiscoveryIndex; }
    const answer = await this.discoveryHost.discoveryIndex(projectId);
    this.hostDiscoveryIndex = (answer.connectors ?? []).map((item) => immutable({...item, projectId,
      id: item.connectorId}));
    return this.hostDiscoveryIndex;
  }

  // An administrator has the host read one connector's catalogue; the host checks ai.admin, runs the read through its
  // query service and keeps the names. The page keeps only the list the host answered.
  async refreshDiscoveryConnector(args, context={}) {
    actor(context, 'ai.admin');
    if(!this.discoveryHost) throw new Error('The Discovery index is kept by the host, and the host is not available.');
    const projectKey = required(args.projectId, 'AI project');
    const answer = await this.discoveryHost.refreshDiscoveryIndex({projectKey,
      connectorId: required(args.connectorId, 'AI connector'), environment: required(args.environment, 'AI environment')});
    await this.refreshDiscoveryIndex(projectKey).catch(() => null);
    return immutable(answer);
  }

  // An administrator's rule goes to the host, which checks ai.admin, keeps it and decides every read from it; the page
  // keeps only the list the host answered.
  async changeColumnRule(action, args, context={}) {
    actor(context, 'ai.admin');
    if(!this.columnRuleHost) throw new Error('Column sensitivity rules are decided by the host, and the host is not available.');
    const projectKey = required(args.projectId, 'AI project');
    const answer = await this.columnRuleHost.changeColumnRule({projectKey, action,
      connectorId: required(args.connectorId, 'AI connector'), column: required(args.column, 'AI column'),
      ...(action === 'set' ? {sensitive: args.sensitive !== false} : {})});
    await this.refreshColumnRules(projectKey).catch(() => null);
    return immutable({projectId: projectKey, rules: answer.rules ?? []});
  }

  getSession(sessionId) { return sessionView(this._session(sessionId)); }

  newSession(input, context={}) {
    exact(input, ['sessionId', 'name', 'agentProfileRef', 'mode', 'projectId',
      'connectorRefs', 'contextRefs'], 'AI session creation');
    const owner = actor(context, 'ai.manage_own_sessions');
    const mode = String(input.mode ?? 'ASK');
    if(!['ASK', 'DISCOVER', 'ANALYZE', 'DRAFT', 'PLAN', 'OPERATE'].includes(mode)) {
      throw new TypeError('AI session mode is invalid.');
    }
    const sessionId = input.sessionId ?? `ai-session-${++this.sequence}`;
    if(this.sessions.has(sessionId)) throw new Error(
      `AI session already exists: ${sessionId}`
    );
    const now = new Date().toISOString();
    const record = {schema: 'cdeadmin.ai-interface-session.v1', sessionId,
      name: String(input.name ?? sessionId), owner: owner.id,
      agentProfileRef: required(input.agentProfileRef, 'AI agent profile reference'),
      mode, projectId: input.projectId == null ? null : required(
        input.projectId, 'AI session project'), connectorRefs: [...new Set(
        (input.connectorRefs ?? []).map((item) => required(item,
          'AI session connector reference')))], context: (input.contextRefs ?? []).map(
        (reference) => ({reference: required(reference, 'AI session context reference'),
          exposureLevel: 'IDENTITY_ONLY', classification: 'INTERNAL'})),
      messages: [], activeTaskRef: null, state: 'ready', archived: false,
      createdAt: now, updatedAt: now};
    noRawSecrets(record, 'AI session'); this.sessions.set(sessionId, record);
    this.audit.append({eventType: 'ai.session.new', sessionId, initiator: owner.id,
      agentProfileRef: record.agentProfileRef, resourceRefs: record.context.map(
        (item) => item.reference)});
    return sessionView(record);
  }

  // Open a session on a conversation the host keeps. The turns are shown as a display copy only: the host supplies the
  // earlier turns to the model itself, from its own record, and refuses a conversation that is not this user's.
  resumeSession(input, context={}) {
    exact(input, ['conversationId', 'name', 'agentProfileRef', 'mode', 'projectId', 'turns'],
      'AI session resume');
    const turns = Array.isArray(input.turns) ? input.turns : [];
    const view = this.newSession({name: input.name, agentProfileRef: input.agentProfileRef, mode: input.mode,
      projectId: input.projectId}, context);
    const record = this._session(view.sessionId);
    record.conversationId = required(input.conversationId, 'AI conversation');
    record.messages = turns.flatMap((turn) => [
      immutable({role: 'user', text: String(turn.prompt ?? ''), at: turn.at ?? record.createdAt}),
      immutable({role: 'assistant', at: turn.at ?? record.createdAt, response: immutable({
        output: {type: String(turn.outputType ?? 'text'), text: String(turn.answer ?? '')},
        conversationId: record.conversationId, resumed: true})})]);
    noRawSecrets(record, 'AI session');
    return sessionView(record);
  }

  // Open a saved host conversation as a session: its turns come from the host, which also checks it is this person's.
  async reopenConversation(input, context={}) {
    if(!this.conversations) throw new Error('Reopening a conversation requires the host.');
    const {conversationId, agentProfileRef, projectId, name, mode} = input;
    const known = this.hostConversations.find((item) => item.conversationId === conversationId);
    const {turns} = await this.conversations.conversation(required(conversationId, 'AI conversation'));
    const view = this.resumeSession({conversationId, name: name ?? known?.title, mode: mode ?? 'ASK', turns,
      agentProfileRef: agentProfileRef ?? known?.agentProfileId, projectId: projectId ?? known?.projectId}, context);
    await this.refreshConversations(projectId ?? known?.projectId).catch(() => null);
    return view;
  }

  // Archive ends the conversation on the host first (the host's record is the one that counts), then here. A saved
  // conversation the page has not opened is closed on the host alone.
  async closeAndArchive(sessionId, context={}) {
    const local = this.sessions.get(sessionId);
    const hostId = local ? local.conversationId : this.hostConversations.find(
      (item) => item.conversationId === sessionId)?.conversationId;
    if(hostId) {
      if(!this.conversations) throw new Error('Closing a conversation requires the host.');
      if(local) this._owned(sessionId, context);
      const project = local?.projectId ?? this.hostConversations.find((item) => item.conversationId === hostId)?.projectId;
      await this.conversations.closeConversation(hostId);
      await this.refreshConversations(project).catch(() => null);
    }
    if(local) return this.archiveSession(sessionId, context);
    if(!hostId) return this.archiveSession(sessionId, context);
    return immutable({sessionId: hostId, conversationId: hostId, state: 'archived', archived: true, hostConversation: true});
  }

  archiveSession(sessionId, context={}) {
    const record = this._owned(sessionId, context); record.archived = true;
    record.state = 'archived'; record.updatedAt = new Date().toISOString();
    this.audit.append({eventType: 'ai.session.archived', sessionId: record.sessionId,
      initiator: actor(context, 'ai.manage_own_sessions').id});
    return sessionView(record);
  }

  addContext(sessionId, input, context={}) {
    const record = this._owned(sessionId, context);
    exact(input, ['reference', 'exposureLevel', 'classification', 'source',
      'freshness', 'sizeEstimate'], 'AI session context');
    const reference = required(input.reference, 'AI context reference');
    if(record.context.some((item) => item.reference === reference)) throw new Error(
      `AI context already exists: ${reference}`
    );
    const item = this._contextItem(input); record.context.push(item);
    this._touch(record); this.audit.append({eventType: 'ai.context.added',
      sessionId, initiator: actor(context, 'ai.use').id,
      resourceRefs: [reference], redactedArguments: {exposureLevel: item.exposureLevel,
        classification: item.classification}});
    return sessionView(record);
  }

  removeContext(sessionId, reference, context={}) {
    const record = this._owned(sessionId, context); reference = required(
      reference, 'AI context reference');
    if(!record.context.some((item) => item.reference === reference)) throw new Error(
      `Unknown AI context: ${reference}`
    );
    record.context = record.context.filter((item) => item.reference !== reference);
    this._touch(record); this.audit.append({eventType: 'ai.context.removed',
      sessionId, initiator: actor(context, 'ai.use').id, resourceRefs: [reference]});
    return sessionView(record);
  }

  setContextExposure(sessionId, input, context={}) {
    const record = this._owned(sessionId, context);
    exact(input, ['reference', 'exposureLevel', 'classification', 'reason'],
      'AI context exposure change');
    const reference = required(input.reference, 'AI context reference');
    const prior = record.context.find((item) => item.reference === reference);
    if(!prior) throw new Error(`Unknown AI context: ${reference}`);
    const next = this._contextItem({...prior, ...input});
    if(['CONFIDENTIAL', 'RESTRICTED', 'REGULATED'].includes(next.classification) &&
        !context.currentUser?.permissions?.includes('ai.view_sensitive_context')) {
      throw new Error('The current user lacks ai.view_sensitive_context.');
    }
    record.context = record.context.map((item) => item.reference === reference ?
      next : item); this._touch(record);
    this.audit.append({eventType: 'ai.context.exposure_changed', sessionId,
      initiator: actor(context, 'ai.use').id, resourceRefs: [reference],
      diagnostics: [{message: required(input.reason,
        'AI context exposure reason')}], redactedArguments: {
        exposureLevel: next.exposureLevel, classification: next.classification}});
    return sessionView(record);
  }

  ask(sessionId, input, context={}) {
    if(!this.sessionResponder) throw new Error(
      'No governed AI model/session responder is configured.'
    );
    const record = this._owned(sessionId, context);
    exact(input, ['prompt', 'retentionPolicy'], 'AI session request');
    if(record.archived) throw new Error('Archived AI sessions cannot run requests.');
    if(record.activeTaskRef) throw new Error('The AI session already has an active request.');
    const policy = retention(input.retentionPolicy);
    const prompt = required(input.prompt, 'AI session prompt');
    const task = this.tasks.submit({id: `${sessionId}:turn:${++this.sequence}`,
      type: AI_SESSION_TURN_TASK, label: `AI session ${record.name}`,
      sessionId, prompt, retentionPolicy: policy, cancelable: true,
      resumable: false, retry: {maximum: 0}, audit: {sessionId}},
    {owner: actor(context, 'ai.use').id, executionContext: context});
    record.activeTaskRef = task.id; record.state = 'running'; this._touch(record);
    this.tasks.wait(task.id).then(() => this._finishTurn(record),
      () => this._finishTurn(record));
    return task;
  }

  cancelSession(sessionId, reason, context={}) {
    const record = this._owned(sessionId, context);
    reason = required(reason, 'AI cancellation reason');
    const cancelled = record.activeTaskRef ? this.tasks.cancel(record.activeTaskRef) : false;
    this.audit.append({eventType: 'ai.session.cancel_requested', sessionId,
      initiator: actor(context, 'ai.use').id,
      taskRefs: record.activeTaskRef ? [record.activeTaskRef] : [],
      diagnostics: [{message: reason, cancelled}]});
    return cancelled;
  }

  async saveAsset(projectId, kind, content, options={}, context={}) {
    const saved = await this.assets.save(required(projectId, 'AI asset project'),
      kind, content, options);
    this.savedAssets.set(`${projectId}/${saved.asset_id}`, saved);
    this.audit.append({eventType: 'ai.asset.saved', initiator: actor(
      context, this._assetPermission(kind)).id, assetRefs: [saved.asset_id],
    backendResult: {kind, version: saved.version}});
    return saved;
  }

  async createConnector(projectId, profile, options={}, context={}) {
    actor(context, 'ai.manage_connectors');
    const canonical = validateAIAsset('AIConnectorProfile', profile);
    const saved = await this.saveAsset(projectId, 'AIConnectorProfile', canonical,
      options, context);
    const runtime = await this.connectors.create(canonical, {projectId});
    return immutable({asset: saved, runtime});
  }

  async updateConnector(projectId, connectorId, profile, options={}, context={}) {
    actor(context, 'ai.manage_connectors');
    const canonical = validateAIAsset('AIConnectorProfile', profile);
    if(canonical.connectorId !== connectorId) throw new TypeError(
      'AI connector identity cannot change during update.'
    );
    const saved = await this.saveAsset(projectId, 'AIConnectorProfile', canonical,
      options, context);
    const runtime = await this.connectors.update(connectorId, canonical, {...context, projectId});
    return immutable({asset: saved, runtime});
  }

  async testModel(profile, context={}) {
    actor(context, 'ai.manage_model_profiles');
    if(!this.modelTester) throw new Error('No AI model test authority is configured.');
    const canonical = validateAIAsset('AIModelProfile', profile);
    const result = await this.modelTester(canonical, context);
    plainObject(result, 'AI model test result'); noRawSecrets(result,
      'AI model test result');
    return immutable({...result});
  }

  async requestDiscoveryEnrichment(input, context={}) {
    const currentUser = actor(context, 'ai.use');
    actor(context, 'ai.delegate_draft');
    if(!this.discoveryResponder) throw new Error(
      'No governed AI Interface Discovery responder is configured.'
    );
    exact(input, ['kind', 'targetRef', 'field', 'currentValue',
      'sourceEvidenceRefs', 'permittedContext'],
    'AI Interface Discovery enrichment request');
    noRawSecrets(input, 'AI Interface Discovery enrichment request');
    required(input.kind, 'AI Discovery enrichment kind');
    required(input.targetRef, 'AI Discovery enrichment target');
    required(input.field, 'AI Discovery enrichment field');
    if(!Object.hasOwn(input, 'currentValue')) throw new TypeError(
      'AI Discovery enrichment current value is required.'
    );
    const sourceEvidenceRefs = referenceArray(input.sourceEvidenceRefs,
      'AI Discovery enrichment evidence');
    plainObject(input.permittedContext,
      'AI Discovery permitted enrichment context');
    const request = immutable({...input, sourceEvidenceRefs});
    const result = await this.discoveryResponder({requestType: 'enrichment',
      request}, context);
    plainObject(result, 'AI Interface Discovery enrichment response');
    noRawSecrets(result, 'AI Interface Discovery enrichment response');
    exact(result, ['proposedValue', 'modelRef', 'profileRef', 'confidence',
      'sourceEvidenceRefs'], 'AI Interface Discovery enrichment response');
    if(!Object.hasOwn(result, 'proposedValue')) throw new TypeError(
      'AI Discovery enrichment response requires a proposed value.'
    );
    required(result.modelRef, 'AI Discovery enrichment model reference');
    required(result.profileRef, 'AI Discovery enrichment profile reference');
    referenceArray(result.sourceEvidenceRefs,
      'AI Discovery enrichment response evidence');
    if(result.confidence !== undefined && result.confidence !== null &&
        (!Number.isFinite(result.confidence) || result.confidence < 0 ||
          result.confidence > 1)) throw new TypeError(
      'AI Discovery enrichment confidence must be between 0 and 1.'
    );
    this.audit.append({eventType: 'ai.discovery.enrichment_suggested',
      initiator: currentUser.id, resourceRefs: [input.targetRef],
      backendResult: {modelRef: result.modelRef,
        profileRef: result.profileRef, kind: input.kind},
      diagnostics: [{message: 'Suggestion requires explicit Discovery curation.'}]});
    return immutable({...result});
  }

  async requestDiscoveryAnalysis(input, context={}) {
    const currentUser = actor(context, 'ai.use');
    actor(context, 'ai.delegate_draft');
    if(!this.discoveryResponder) throw new Error(
      'No governed AI Interface Discovery responder is configured.'
    );
    exact(input, ['question', 'connectorClass', 'dialectId',
      'accessSurfaceRefs', 'entities', 'executionAuthorized'],
    'AI Interface Discovery analysis request');
    noRawSecrets(input, 'AI Interface Discovery analysis request');
    if(input.executionAuthorized !== false) throw new TypeError(
      'Discovery analysis assistance cannot claim execution authorization.'
    );
    required(input.question, 'AI Discovery analysis question');
    required(input.connectorClass, 'AI Discovery analysis connector class');
    referenceArray(input.accessSurfaceRefs,
      'AI Discovery analysis access surfaces', {empty: true});
    if(!Array.isArray(input.entities) || !input.entities.length) throw new TypeError(
      'AI Discovery analysis requires visible entities.'
    );
    for(const entity of input.entities) plainObject(entity,
      'AI Discovery analysis entity');
    const result = await this.discoveryResponder({requestType: 'analysis_plan',
      request: immutable({...input})}, context);
    plainObject(result, 'AI Interface Discovery analysis response');
    noRawSecrets(result, 'AI Interface Discovery analysis response');
    this.audit.append({eventType: 'ai.discovery.analysis_drafted',
      initiator: currentUser.id,
      resourceRefs: input.entities.map((entity) => entity.canonicalRef)
        .filter(Boolean), backendResult: {connectorClass: input.connectorClass,
        dialectId: input.dialectId}, diagnostics: [{message:
        'Draft requires query or BI validation before execution.'}]});
    return immutable({...result});
  }

  toolProposal(input, context={}) {
    actor(context, 'ai.delegate_draft');
    exact(input, ['commandId', 'arguments'], 'AI ScratchBird Studio command proposal');
    if(!this.toolCatalog) throw new Error('AI Tool Catalog is unavailable.');
    noRawSecrets(input.arguments ?? {}, 'AI proposed command arguments');
    return this.toolCatalog.propose({commandId: required(input.commandId,
      'AI proposed command'), arguments: input.arguments ?? {}}, context);
  }

  executeTool(input, context={}) {
    actor(context, 'ai.delegate_write');
    exact(input, ['commandId', 'arguments', 'decision'],
      'AI ScratchBird Studio command execution');
    if(!this.toolCatalog) throw new Error('AI Tool Catalog is unavailable.');
    return this.toolCatalog.invokeCommand(input.commandId, input.arguments,
      input.decision, context);
  }

  async invokeMCP(input, context={}) {
    actor(context, 'ai.delegate_read');
    exact(input, ['connectorId', 'toolId', 'arguments', 'approvalEvidence'],
      'AI MCP invocation');
    // Tool calls on a connector are carried out by the host, and the host has no MCP adapter yet.
    throw new Error('An MCP tool call is carried out by the host, and the host has no MCP adapter.');
  }

  async execute(commandId, args={}, context={}) {
    args = adaptAIFormCommandArguments(commandId, args, context);
    const {screenId: _screenId, ...commandArgs} = args;
    args = commandArgs;
    if(args.projectId) this.connectors.noteProject?.(args.projectId);
    const scoped = {...context, projectId: args.projectId ?? context.projectId,
      agentProfileId: args.agentProfileId ?? context.agentProfileId};
    const asset = (kind) => this.saveAsset(args.projectId, kind,
      args.content, args.options ?? {}, context);
    switch(commandId) {
    case 'ai.session.new': return args.conversationId == null ? this.newSession(args, context) :
      this.reopenConversation(args, context);
    case 'ai.session.archive': return this.closeAndArchive(args.sessionId, context);
    case 'ai.session.ask': return this.ask(args.sessionId,
      {prompt: args.prompt, retentionPolicy: args.retentionPolicy}, context);
    case 'ai.session.cancel': return this.cancelSession(args.sessionId,
      args.reason, context);
    case 'ai.context.add': return this.addContext(args.sessionId, args.context, context);
    case 'ai.context.remove': return this.removeContext(args.sessionId,
      args.reference, context);
    case 'ai.context.set_exposure': return this.setContextExposure(args.sessionId,
      args.exposure, context);
    case 'ai.plan.create': return this.plans.create(args.plan, {projectId: args.projectId, ...context});
    case 'ai.plan.validate': return this.plans.validate(args.planId,
      {approvalPolicy: args.approvalPolicy, budgetPolicy: args.budgetPolicy,
        ...context});
    case 'ai.plan.approve': return this.plans.approve(args.planId,
      args.approval, context);
    case 'ai.plan.reject': return this.plans.reject(args.planId,
      args.reason, context);
    case 'ai.plan.execute': return this.planExecution.execute(args.planId,
      args.options ?? {}, context);
    case 'ai.connector.create': return this.createConnector(args.projectId,
      args.profile, args.options, context);
    case 'ai.connector.update': return this.updateConnector(args.projectId,
      args.connectorId, args.profile, args.options, context);
    case 'ai.connector.test': return this.connectors.test(args.connectorId, context);
    case 'ai.connector.enable': return this.connectors.enable(args.connectorId, context);
    case 'ai.connector.disable': return this.connectors.disable(args.connectorId);
    case 'ai.connector.revoke': return this.connectors.revoke(args.connectorId);
    case 'ai.connector.refresh_capabilities': return this.connectors
      .refreshCapabilities(args.connectorId);
    case 'ai.agent_profile.create': return asset('AIAgentProfile');
    case 'ai.agent_profile.update': return asset('AIAgentProfile');
    case 'ai.agent_profile.clone': return asset('AIAgentProfile');
    case 'ai.agent_profile.enable': return asset('AIAgentProfile');
    case 'ai.agent_profile.disable': return asset('AIAgentProfile');
    case 'ai.model_profile.create': return asset('AIModelProfile');
    case 'ai.model_profile.update': return asset('AIModelProfile');
    case 'ai.model_profile.test': return this.testModel(args.profile, scoped);
    case 'ai.model_profile.disable': return asset('AIModelProfile');
    case 'ai.tool_policy.update': return asset('AIToolPolicy');
    case 'ai.data_policy.update': return asset('AIDataPolicy');
    case 'ai.approval_policy.update': return asset('AIApprovalPolicy');
    case 'ai.budget_policy.update': return asset('AIBudgetPolicy');
    case 'ai.retention_policy.update': return asset('AIRetentionPolicy');
    case 'ai.query.compile': return this.queries.compile({...args.request,
      requestExplain: false}, scoped);
    case 'ai.query.explain': return this.queries.compile({...args.request,
      requestExplain: true}, scoped);
    case 'ai.query.execute_read': return this._executeQuery(args.queryId,
      'read_only', scoped);
    case 'ai.query.execute_mutation': return this._executeQuery(args.queryId,
      'mutation', scoped);
    case 'ai.cdeadmin.command.propose': return this.toolProposal(args, scoped);
    case 'ai.cdeadmin.command.execute': return this.executeTool(args, scoped);
    case 'ai.mcp.tools.refresh': return this.connectors.refreshCapabilities(
      args.connectorId);
    case 'ai.mcp.tool.invoke': return this.invokeMCP(args, context);
    case 'ai.audit.export': return this.audit.export(args, context);
    case 'ai.run.cancel': return this.backgroundRuns.runs.has(args.runId) ?
      this.backgroundRuns.cancel(args.runId, args.reason, context) :
      this.planExecution.cancel(args.runId, args.reason, context) || this.backgroundRuns.cancel(args.runId,
        args.reason, context);
    case 'ai.emergency.disable_writes': return this.emergency.disableWrites(args, context);
    case 'ai.emergency.disable_all': return this.emergency.disableAll(args, context);
    case 'ai.emergency.invalidate_approvals': return this.emergency
      .invalidateApprovals(args, context);
    case 'ai.discovery.refresh': return this.refreshDiscoveryConnector(args, context);
    case 'ai.column_rule.set': return this.changeColumnRule('set', args, context);
    case 'ai.column_rule.remove': return this.changeColumnRule('remove', args, context);
    default: throw new Error(`Unsupported AI Interface command: ${commandId}`);
    }
  }

  _assetPermission(kind) {
    if(kind === 'AIModelProfile') return 'ai.manage_model_profiles';
    if(kind === 'AIConnectorProfile') return 'ai.manage_connectors';
    if(kind === 'AIAgentProfile') return 'ai.manage_agent_profiles';
    return 'ai.admin';
  }

  _session(sessionId) {
    const record = this.sessions.get(String(sessionId));
    if(!record) throw new Error(`Unknown AI session: ${sessionId}`);
    return record;
  }

  _owned(sessionId, context) {
    const record = this._session(sessionId); const current = actor(context,
      'ai.use');
    if(record.owner !== current.id && !current.permissions.includes('ai.admin')) {
      throw new Error('AI session belongs to another user.');
    }
    return record;
  }

  _contextItem(input) {
    const exposureLevel = String(input.exposureLevel ?? 'IDENTITY_ONLY');
    const classification = String(input.classification ?? 'INTERNAL');
    if(!['IDENTITY_ONLY', 'METADATA_SUMMARY', 'SCHEMA', 'STATISTICS',
      'SAFE_SAMPLE', 'FULL_ALLOWED_CONTENT'].includes(exposureLevel)) throw new TypeError(
      'AI context exposure level is invalid.'
    );
    if(!['PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED', 'REGULATED',
      'SECRET_REFERENCE_ONLY'].includes(classification)) throw new TypeError(
      'AI context classification is invalid.'
    );
    return immutable({reference: required(input.reference, 'AI context reference'),
      exposureLevel, classification, source: String(input.source ?? ''),
      freshness: String(input.freshness ?? ''),
      sizeEstimate: Number.isFinite(input.sizeEstimate) ? input.sizeEstimate : null});
  }

  _touch(record) { record.updatedAt = new Date().toISOString(); }

  _finishTurn(record) {
    record.activeTaskRef = null;
    if(!record.archived) record.state = 'ready';
    this._touch(record);
  }

  async _runTurn(request, taskContext) {
    const record = this._session(request.sessionId);
    const result = await this.sessionResponder({session: sessionView(record),
      prompt: request.prompt, context: record.context, signal: taskContext.signal},
    taskContext.executionContext ?? {});
    plainObject(result, 'AI session response'); noRawSecrets(result,
      'AI session response');
    const response = immutable({...result});
    if(typeof result.conversationId === 'string') record.conversationId = result.conversationId;
    if(request.retentionPolicy.retainMessages) record.messages.push(
      immutable({role: 'user', text: request.prompt, at: new Date().toISOString()}),
      immutable({role: 'assistant', response, at: new Date().toISOString()}));
    this.audit.append({eventType: 'ai.session.response', sessionId: record.sessionId,
      initiator: record.owner, agentProfileRef: record.agentProfileRef,
      taskRefs: [request.id], content: request.retentionPolicy.retainPromptsInAudit ?
        {prompt: request.prompt} : null, backendResult: {status: 'success'}});
    return response;
  }

  _executeQuery(queryId, expected, context) {
    const review = this.queries.review(queryId);
    const actual = review.queryClassification === 'read_only' ? 'read_only' : 'mutation';
    if(actual !== expected) throw new Error(
      `AI query classification is ${review.queryClassification}, not ${expected}.`
    );
    return this.queries.execute(queryId, context);
  }
}
