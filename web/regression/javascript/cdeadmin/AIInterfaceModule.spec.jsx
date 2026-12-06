/////////////////////////////////////////////////////////////
// Activated AI Interface module, permissions and migration gates.
/////////////////////////////////////////////////////////////

import React from 'react';
import {CommandRegistry} from 'sources/cdeadmin_ui/commands/CommandRegistry';
import {
  CapabilityRegistry, ContributionRegistry, PermissionRegistry, ServiceRegistry,
} from 'sources/cdeadmin_ui/platform/PlatformRegistry';
import {
  PLATFORM_SERVICE_IDS, registerCorePlatformServices,
} from 'sources/cdeadmin_ui/platform/PlatformServices';
import {ModuleRegistry} from 'sources/cdeadmin_ui/platform/ModuleRegistry';
import {SurfaceRegistry} from 'sources/cdeadmin_ui/platform/SurfaceRegistry';
import {ToolFactoryRegistry} from 'sources/cdeadmin_ui/workspace/ToolRegistry';
import {noRawSecrets} from 'sources/cdeadmin_ui/platform/serviceUtils';
import {
  AI_COMMAND_CATALOG, AI_INTERFACE_MANIFEST,
  AI_INTERFACE_MODULE_ID, AI_PERMISSION_CATALOG,
} from 'sources/cdeadmin_ui/specifications/ai_discovery_zero_grey';
import {
  AI_INTERFACE_RUNTIME_SERVICE_ID, AI_PRECURSOR_MIGRATION_MODE,
  AI_PRECURSOR_MODULE_ID, AI_SESSION_TURN_TASK, AIHostConnectorService, AIHostEmergencyControl,
  AIHostBackgroundRuns, AIHostPlanLifecycle, AIHostQueryAuthority, AIHostResultHandles, AIHostToolCatalog, AIInterfaceWorkspace,
  adaptAIFormCommandArguments, registerAIInterfaceModule,
  secureAIFormCommandArguments,
} from 'sources/cdeadmin_ui/modules/ai_interface';

function projectAssets() {
  const stored = new Map();
  return {stored,
    saveAsset: jest.fn(async (projectId, assetId, request) => {
      const value = {...request, project_id: projectId, asset_id: assetId,
        version: request.expected_version + 1};
      stored.set(`${projectId}/${assetId}`, value); return value;
    }),
    asset: jest.fn(async (projectId, assetId) => stored.get(
      `${projectId}/${assetId}`)),
    revisions: jest.fn(async () => []),
    deleteAsset: jest.fn(async (_projectId, assetId, version) => ({
      asset_id: assetId, deleted_version: version})),
  };
}

function architecture(options={}) {
  const services = new ServiceRegistry(); registerCorePlatformServices(services);
  const client = projectAssets(); services.register({id: 'project.assets',
    factory: () => client});
  const registries = {services, capabilities: new CapabilityRegistry(),
    surfaces: new SurfaceRegistry(new ToolFactoryRegistry()),
    commands: new CommandRegistry(), permissions: new PermissionRegistry(),
    inspector: new ContributionRegistry('inspector'),
    toolbox: new ContributionRegistry('toolbox'),
    status: new ContributionRegistry('status'),
    activity: new ContributionRegistry('activity'),
    bottom: new ContributionRegistry('bottom')};
  const modules = new ModuleRegistry(registries);
  registerAIInterfaceModule({modules, services, options});
  return {...registries, modules, client};
}

describe('AI Interface host authority', () => {
  it('uses the host for plans and runs only when asked to, and keeps the page authorities otherwise', async () => {
    const hostClient = {validatePlan: jest.fn(), planStatus: jest.fn(), run: jest.fn(), syncConnectors: jest.fn(),
      compileQuery: jest.fn(), resultSlice: jest.fn(), emergencyAction: jest.fn(), tools: jest.fn(), ask: jest.fn(), testModel: jest.fn(), startBackground: jest.fn(),
      emergency: jest.fn(async () => { throw new Error('offline'); })};
    const on = architecture({hostAuthority: true, hostClient});
    const runtimeOn = await on.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    expect(runtimeOn.planExecution).toBeInstanceOf(AIHostPlanLifecycle);
    expect(runtimeOn.plans).toBe(runtimeOn.planExecution);
    expect(runtimeOn.queries).toBeInstanceOf(AIHostQueryAuthority);
    expect(runtimeOn.connectors).toBeInstanceOf(AIHostConnectorService);
    expect(runtimeOn.emergency).toBeInstanceOf(AIHostEmergencyControl);
    expect(runtimeOn.resultHandles).toBeInstanceOf(AIHostResultHandles);
    expect(runtimeOn.toolCatalog).toBeInstanceOf(AIHostToolCatalog);
    expect(runtimeOn.backgroundRuns).toBeInstanceOf(AIHostBackgroundRuns);
    expect(runtimeOn.capabilities()).toMatchObject({sessionTurns: true, modelTesting: true});   // the host calls the model
    const off = architecture();
    const runtimeOff = await off.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    expect(runtimeOff.planExecution).not.toBeInstanceOf(AIHostPlanLifecycle);
    expect(runtimeOff.backgroundRuns).not.toBeInstanceOf(AIHostBackgroundRuns);
    expect(runtimeOff.capabilities()).toMatchObject({sessionTurns: false, modelTesting: false});
  });
});

describe('AI Interface activation', () => {
  it('registers all exact command risk/task/authority metadata and permissions', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    expect(host.commands.list()).toHaveLength(49);
    expect(host.commands.list().map(({id, aiRiskClass: risk, task, authority}) =>
      ({id, risk, task, authority}))).toEqual(
      AI_COMMAND_CATALOG.commands.filter((item) => item.authority === 'CommandRegistry'));
    expect(host.permissions.list({moduleId: AI_INTERFACE_MODULE_ID}).map(
      ({id, description}) => [id, description])).toEqual(
      [...AI_PERMISSION_CATALOG.permissions].sort((left, right) =>
        left[0].localeCompare(right[0])));
    expect(host.commands.list().every((item) => item.macroCallable === false &&
      item.permission.length === 1)).toBe(true);
    const registered = new Set(AI_PERMISSION_CATALOG.permissions.map(([id]) => id));
    expect(host.commands.list().flatMap((item) => item.permission).every((id) =>
      registered.has(id))).toBe(true);
    expect([...registered].filter((id) => !host.commands.list().some((item) =>
      item.permission.includes(id)))).toEqual(['ai.approve_high_risk',
      'ai.approve_production', 'ai.view_sensitive_context']);
  });

  it('activates every screen and the complete shared-shell contribution set', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    expect(host.surfaces.list()).toHaveLength(AI_INTERFACE_MANIFEST.screenCount);
    expect(host.activity.resolve().map((item) => item.id)).toEqual([
      'activity.ai-interface']);
    expect(host.inspector.resolve({surfaceId:
      'cdeadmin.ai_interface.ai_workbench'})).toHaveLength(1);
    expect(host.bottom.resolve({surfaceId:
      'cdeadmin.ai_interface.ai_workbench'})).toHaveLength(1);
    expect(host.status.resolve({surfaceId:
      'cdeadmin.ai_interface.ai_workbench'})).toHaveLength(1);
    for(const surface of host.surfaces.list()) {
      const descriptor = host.surfaces.descriptor(surface.id, {
        toolInstanceId: surface.id});
      const element = await host.surfaces.restore(descriptor, {
        commands: host.commands});
      expect(React.isValidElement(element)).toBe(true);
      expect(element.type).toBe(AIInterfaceWorkspace);
      expect(element.props.screenId).toBe(surface.id);
      expect(element.props.fieldOptions.mode).toEqual([]);
    }
  });

  it('enforces command permissions and model-authority availability', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const args = {sessionId: 'session-one', name: 'Session one',
      agentProfileRef: 'agent-one', mode: 'ASK', connectorRefs: [],
      contextRefs: []};
    await expect(host.commands.execute('ai.session.new', args,
      {aiInterface: runtime, currentUser: {id: 'one', permissions: []}}))
      .rejects.toMatchObject({code: 'permission_denied'});
    await expect(host.commands.execute('ai.session.new', args,
      {aiInterface: runtime, currentUser: {id: 'one', permissions: [
        'ai.manage_own_sessions']}})).resolves.toMatchObject({
      sessionId: 'session-one', owner: 'one'});
    await expect(host.commands.execute('ai.session.ask', {sessionId:
      'session-one'}, {aiInterface: runtime, currentUser: {id: 'one',
      permissions: ['ai.use']}})).rejects.toMatchObject({
      code: 'command_disabled'});
  });

  it('advertises no connector class of its own: the host says which classes it has adapters for', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    expect(runtime.capabilities().connectorClasses).toEqual([]);
    expect(runtime.screenData('cdeadmin.ai_interface.connector_health')).toEqual([]);
  });

  it('converts transient secret controls into canonical references before dispatch', () => {
    const secured = secureAIFormCommandArguments({
      formId: 'ai.database_connector',
      values: {provider: 'firebird', credential: 'cde-secret://vault/one'},
      persistedValues: {provider: 'firebird'},
      secretFieldIds: ['credential'],
    });
    expect(secured).toEqual({formId: 'ai.database_connector', values: {
      provider: 'firebird', credentialRef: 'cde-secret://vault/one'},
    persistedValues: {provider: 'firebird'}});
    expect(JSON.stringify(secured)).not.toContain('"credential"');
    expect(() => noRawSecrets(secured, 'secured form submission')).not.toThrow();
  });

  it('adapts form-native session values to the canonical runtime command', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const submission = {formId: 'ai.new_session', values: {
      name: 'Form session', agent_profile: {id: 'agent-one'}, mode: 'ANALYZE',
      project: {canonical: 'project-one'}, connector_set: [{id: 'connector-one'}],
      initial_context: [{canonical: 'resource://one'}]}, persistedValues: {}};
    await expect(host.commands.execute('ai.session.new', submission, {
      aiInterface: runtime, currentUser: {id: 'one', permissions: [
        'ai.manage_own_sessions']}})).resolves.toMatchObject({name: 'Form session',
      agentProfileRef: 'agent-one', mode: 'ANALYZE', projectId: 'project-one',
      connectorRefs: ['connector-one'], context: [{reference: 'resource://one'}]});
  });

  it('requires canonical editor identity instead of inventing asset context', () => {
    expect(() => adaptAIFormCommandArguments('ai.retention_policy.update', {
      formId: 'ai.retention_policy', values: {retain_messages: true, days: 30,
        retain_tool_results: false, audit_days: 365,
        retain_prompts_in_audit: false}}, {})).toThrow(
      'ai.retention_policy requires explicit content command context.'
    );
  });

  it('refuses a connector lifecycle request without the host, and holds no adapter or credential of its own', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const currentUser = {id: 'connector-admin', permissions: ['ai.manage_connectors', 'ai.delegate_read']};
    await expect(host.commands.execute('ai.connector.enable', {connectorId: 'cdeadmin-tools'},
      {aiInterface: runtime, currentUser})).rejects.toThrow('decided by the host');
    await expect(runtime.invokeMCP({connectorId: 'm', toolId: 't', arguments: {}, approvalEvidence: null},
      {currentUser})).rejects.toThrow('host has no MCP adapter');
  });

  it('opens a session on a conversation the host keeps and continues it by the host conversation id', async () => {
    const asked = [];
    const host = architecture({sessionResponder: async (request) => { asked.push(request.session); return {
      text: 'next', conversationId: request.session.conversationId}; }});
    await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const currentUser = {id: 'session-owner', permissions: ['ai.manage_own_sessions', 'ai.use']};
    const view = runtime.resumeSession({conversationId: 'conv-9', name: 'Earlier', agentProfileRef: 'agent-one',
      mode: 'ASK', projectId: 'project-one', turns: [
        {prompt: 'What tables?', answer: 'Two tables.', outputType: 'text', at: '2026-12-05T10:00:00.000Z'}]}, {currentUser});
    expect(view.conversationId).toBe('conv-9');
    expect(view.messages.map((item) => item.role)).toEqual(['user', 'assistant']);
    expect(view.messages[1].response.output.text).toBe('Two tables.');
    expect(() => runtime.resumeSession({conversationId: '', agentProfileRef: 'a', turns: []}, {currentUser})).toThrow();
    expect(() => runtime.resumeSession({conversationId: 'c', agentProfileRef: 'a', turns: [], secret: 1}, {currentUser}))
      .toThrow();
  });

  it('cancels a host background run through the host and a plan run through the plan lifecycle', async () => {
    const host = architecture({sessionResponder: async () => ({text: 'x'})});
    await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const currentUser = {id: 'session-owner', permissions: ['ai.use']};
    runtime.backgroundRuns = {runs: new Map([['bg-1', {runId: 'bg-1'}]]), cancel: jest.fn(async () => true)};
    runtime.planExecution = {runs: new Map(), cancel: jest.fn(() => false)};
    await expect(host.commands.execute('ai.run.cancel', {runId: 'bg-1', reason: 'stop'}, {aiInterface: runtime, currentUser}))
      .resolves.toBe(true);
    expect(runtime.backgroundRuns.cancel).toHaveBeenCalledWith('bg-1', 'stop', expect.anything());
    expect(runtime.planExecution.cancel).not.toHaveBeenCalled();
    await host.commands.execute('ai.run.cancel', {runId: 'plan-1', reason: 'stop'}, {aiInterface: runtime, currentUser});
    expect(runtime.planExecution.cancel).toHaveBeenCalledWith('plan-1', 'stop', expect.anything());
  });

  it('lists, sets and removes the host column sensitivity rules from the rules screen', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const admin = {id: 'admin', permissions: ['ai.admin']};
    let rules = [];
    runtime.columnRuleHost = {
      columnRules: jest.fn(async () => ({rules})),
      changeColumnRule: jest.fn(async (body) => {
        rules = body.action === 'set' ? [{connectorId: body.connectorId, column: body.column, sensitive: body.sensitive}] : [];
        return {rules};
      })};
    expect(runtime.screenData('cdeadmin.ai_interface.column_rules')).toHaveLength(0);
    const made = await host.commands.execute('ai.column_rule.set', {projectId: 'p', connectorId: '*', column: 'ssn',
      sensitive: true}, {aiInterface: runtime, currentUser: admin});
    expect(runtime.columnRuleHost.changeColumnRule).toHaveBeenCalledWith({projectKey: 'p', action: 'set',
      connectorId: '*', column: 'ssn', sensitive: true});
    expect(made.rules).toHaveLength(1);
    expect(runtime.screenData('cdeadmin.ai_interface.column_rules').map((item) => [item.connectorId, item.column]))
      .toEqual([['*', 'ssn']]);
    await host.commands.execute('ai.column_rule.remove', {projectId: 'p', connectorId: '*', column: 'ssn'},
      {aiInterface: runtime, currentUser: admin});
    expect(runtime.columnRuleHost.changeColumnRule).toHaveBeenLastCalledWith({projectKey: 'p', action: 'remove',
      connectorId: '*', column: 'ssn'});
    expect(runtime.screenData('cdeadmin.ai_interface.column_rules')).toHaveLength(0);
    // the page decides nothing: a person without ai.admin is refused, and without the host nothing is kept here
    await expect(host.commands.execute('ai.column_rule.set', {projectId: 'p', connectorId: '*', column: 'x'},
      {aiInterface: runtime, currentUser: {id: 'u', permissions: ['ai.use']}})).rejects.toThrow();
    runtime.columnRuleHost = null;
    await expect(host.commands.execute('ai.column_rule.set', {projectId: 'p', connectorId: '*', column: 'x'},
      {aiInterface: runtime, currentUser: admin})).rejects.toThrow('host is not available');
  });

  it('stores a key typed into a credential field in the host vault and keeps only its reference', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const putSecret = jest.fn(async () => ({name: 'x'}));
    runtime.secretHost = {putSecret};
    const form = (credential) => ({formId: 'ai.model_provider', secretFieldIds: ['credential'],
      values: {name: 'Main Model!', credential}, persistedValues: {name: 'Main Model!'}});
    const stored = await runtime.secureFormCredentials(form('sk-ant-api03-secret-key-value'));
    expect(putSecret).toHaveBeenCalledWith('model-provider-main-model', 'sk-ant-api03-secret-key-value');
    expect(stored.values.credential).toBe('cde-secret://ai/model-provider-main-model');
    expect(JSON.stringify(stored)).not.toContain('sk-ant');
    // a reference to a secret already in the vault is kept and nothing is sent
    putSecret.mockClear();
    expect((await runtime.secureFormCredentials(form('cde-secret://ai/existing-key'))).values.credential).toBe('cde-secret://ai/existing-key');
    expect(putSecret).not.toHaveBeenCalled();
    // a reference of another scheme cannot be resolved by the host: refused, not saved
    await expect(runtime.secureFormCredentials(form('cde-secret://vault/one'))).rejects.toThrow('Only cde-secret://ai/<name>');
    // an empty field changes nothing, and without the host a key is refused
    expect((await runtime.secureFormCredentials(form(''))).values.credential).toBe('');
    runtime.secretHost = null;
    await expect(runtime.secureFormCredentials(form('a-key-value'))).rejects.toThrow('host is not available');
  });

  it('lists what the host indexed and has the host refresh a connector, only for an administrator', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const admin = {id: 'admin', permissions: ['ai.admin']};
    let indexed = [];
    runtime.discoveryHost = {
      discoveryIndex: jest.fn(async () => ({connectors: indexed})),
      refreshDiscoveryIndex: jest.fn(async (body) => {
        indexed = [{connectorId: body.connectorId, dialectId: 'postgresql', tables: 4, truncated: false}];
        return {projectKey: body.projectKey, connectorId: body.connectorId, tables: 4, truncated: false};
      })};
    expect(runtime.screenData('cdeadmin.ai_interface.discovery_index')).toHaveLength(0);
    const done = await host.commands.execute('ai.discovery.refresh', {projectId: 'p', connectorId: 'c1',
      environment: 'dev'}, {aiInterface: runtime, currentUser: admin});
    expect(runtime.discoveryHost.refreshDiscoveryIndex).toHaveBeenCalledWith({projectKey: 'p', connectorId: 'c1',
      environment: 'dev'});
    expect(done.tables).toBe(4);
    expect(runtime.screenData('cdeadmin.ai_interface.discovery_index').map((item) => [item.connectorId, item.tables]))
      .toEqual([['c1', 4]]);
    await expect(host.commands.execute('ai.discovery.refresh', {projectId: 'p', connectorId: 'c1', environment: 'dev'},
      {aiInterface: runtime, currentUser: {id: 'u', permissions: ['ai.use']}})).rejects.toThrow();
    runtime.discoveryHost = null;
    await expect(host.commands.execute('ai.discovery.refresh', {projectId: 'p', connectorId: 'c1', environment: 'dev'},
      {aiInterface: runtime, currentUser: admin})).rejects.toThrow('host is not available');
  });

  it('lists, reopens and closes the host conversations from the session history', async () => {
    const host = architecture({sessionResponder: async () => ({text: 'x'})});
    await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const currentUser = {id: 'session-owner', permissions: ['ai.manage_own_sessions', 'ai.use']};
    const closed = [];
    const listing = [
      {conversationId: 'c-1', agentProfileId: 'agent-one', title: 'What tables?', turns: 1,
        started: '2026-12-05T10:00:00Z', last: '2026-12-05T10:00:00Z', closed: false},
      {conversationId: 'c-2', agentProfileId: 'agent-one', title: 'Old', turns: 2,
        started: '2026-12-04T10:00:00Z', last: '2026-12-04T11:00:00Z', closed: false}];
    runtime.conversations = {
      conversations: jest.fn(async () => ({conversations: listing.filter((item) => !closed.includes(item.conversationId))
        .concat(closed.map((id) => ({...listing.find((item) => item.conversationId === id), closed: true})))})),
      conversation: jest.fn(async () => ({turns: [{prompt: 'What tables?', answer: 'Two.', outputType: 'text'}]})),
      closeConversation: jest.fn(async (id) => { closed.push(id); return {closed: true}; })};
    // without a project nothing is listed; with one the host's rows appear on the history screen
    await runtime.refreshConversations(null);
    expect(runtime.screenData('cdeadmin.ai_interface.session_history')).toHaveLength(0);
    await runtime.refreshConversations('project-one');
    const rows = runtime.screenData('cdeadmin.ai_interface.session_history');
    expect(rows.map((item) => [item.sessionId, item.state, item.hostConversation])).toEqual([
      ['c-1', 'saved', true], ['c-2', 'saved', true]]);
    // reopening reads the turns from the host; the opened one is no longer listed as a separate saved row
    const view = await host.commands.execute('ai.session.new', {conversationId: 'c-1', projectId: 'project-one'},
      {aiInterface: runtime, currentUser});
    expect(runtime.conversations.conversation).toHaveBeenCalledWith('c-1');
    expect(view).toMatchObject({conversationId: 'c-1', name: 'What tables?', agentProfileRef: 'agent-one'});
    expect(view.messages).toHaveLength(2);
    expect(runtime.screenData('cdeadmin.ai_interface.session_history').filter((item) => item.hostConversation))
      .toHaveLength(1);
    // archiving an open session closes the conversation on the host first
    const archived = await host.commands.execute('ai.session.archive', {sessionId: view.sessionId},
      {aiInterface: runtime, currentUser});
    expect(closed).toEqual(['c-1']);
    expect(archived).toMatchObject({archived: true});
    // a saved conversation the page has not opened is closed on the host alone
    const other = await host.commands.execute('ai.session.archive', {sessionId: 'c-2'}, {aiInterface: runtime, currentUser});
    expect(closed).toEqual(['c-1', 'c-2']);
    expect(other).toMatchObject({conversationId: 'c-2', archived: true});
    expect(runtime.screenData('cdeadmin.ai_interface.session_history').filter((item) => item.hostConversation)
      .map((item) => item.state)).toEqual(['archived']);
    // a refused host close leaves the session open
    runtime.conversations.closeConversation = jest.fn(async () => { throw new Error('refused'); });
    const again = await host.commands.execute('ai.session.new', {conversationId: 'c-2', projectId: 'project-one'},
      {aiInterface: runtime, currentUser});
    await expect(host.commands.execute('ai.session.archive', {sessionId: again.sessionId},
      {aiInterface: runtime, currentUser})).rejects.toThrow('refused');
    expect(runtime.getSession(again.sessionId).archived).toBe(false);
  });

  it('executes governed session turns as cancellable TaskService work with retention', async () => {
    const host = architecture({sessionResponder: async ({prompt}) => ({
      text: `Response to ${prompt}`})});
    await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const currentUser = {id: 'session-owner', permissions: [
      'ai.manage_own_sessions', 'ai.use']};
    await host.commands.execute('ai.session.new', {sessionId: 'session-task',
      agentProfileRef: 'agent-one', mode: 'ASK', connectorRefs: [],
      contextRefs: []}, {aiInterface: runtime, currentUser});
    const task = await host.commands.execute('ai.session.ask', {
      sessionId: 'session-task', prompt: 'Explain the selected object.',
      retentionPolicy: {schemaVersion: 1, policyId: 'retention-one',
        name: 'Test retention', retainMessages: true, conversationDays: 1,
        retainToolResults: false, auditDays: 30,
        retainPromptsInAudit: false}}, {aiInterface: runtime, currentUser});
    const tasks = await host.services.resolve(PLATFORM_SERVICE_IDS.TASKS);
    await expect(tasks.wait(task.id)).resolves.toEqual({
      text: 'Response to Explain the selected object.'});
    await Promise.resolve();
    expect(runtime.getSession('session-task')).toMatchObject({state: 'ready',
      activeTaskRef: null, messages: [{role: 'user'}, {role: 'assistant'}]});
  });

  it('keeps continuing work discoverable after its UI closes and displays unknown cost',
    async () => {
      let complete;
      const host = architecture({sessionResponder: () => new Promise((resolve) => {
        complete = resolve;
      })});
      await host.modules.activate(AI_INTERFACE_MODULE_ID);
      const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
      const currentUser = {id: 'session-owner', permissions: [
        'ai.manage_own_sessions', 'ai.use']};
      runtime.newSession({sessionId: 'session-continuing',
        agentProfileRef: 'agent-one', connectorRefs: [], contextRefs: []},
      {currentUser});
      const task = runtime.ask('session-continuing', {prompt: 'Continue safely.',
        retentionPolicy: {schemaVersion: 1, policyId: 'retention-one',
          name: 'Test retention', retainMessages: false, conversationDays: 1,
          retainToolResults: false, auditDays: 30,
          retainPromptsInAudit: false}}, {currentUser});
      expect(runtime.screenData('cdeadmin.ai_interface.run_monitor'))
        .toContainEqual(expect.objectContaining({id: task.id,
          type: AI_SESSION_TURN_TASK}));
      runtime.audit.append({eventType: 'ai.usage', initiator: 'system',
        usage: {inputTokens: 12, outputTokens: 4, toolCalls: 1}});
      expect(runtime.screenData('cdeadmin.ai_interface.usage_cost'))
        .toContainEqual(expect.objectContaining({usage: expect.objectContaining({
          inputTokens: 12, cost: 'unknown'})}));
      await Promise.resolve();
      complete({text: 'Finished'});
      const tasks = await host.services.resolve(PLATFORM_SERVICE_IDS.TASKS);
      await expect(tasks.wait(task.id)).resolves.toEqual({text: 'Finished'});
    });

  it('owns governed Discovery enrichment and analysis response boundaries', async () => {
    const discoveryResponder = jest.fn(async ({requestType}) =>
      requestType === 'enrichment' ? {proposedValue: 'Governed customer.',
        modelRef: 'model:one', profileRef: 'profile:curation', confidence: 0.9,
        sourceEvidenceRefs: ['evidence:one']} : {summary: 'Use a count aggregate.'});
    const host = architecture({discoveryResponder});
    await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    const context = {currentUser: {id: 'analyst', permissions: [
      'ai.use', 'ai.delegate_draft']}};
    expect(runtime.capabilities().discoveryAssistance).toBe(true);
    await expect(runtime.requestDiscoveryEnrichment({kind: 'description',
      targetRef: 'resource:customer', field: 'description',
      currentValue: 'Customer table', sourceEvidenceRefs: ['evidence:one'],
      permittedContext: {name: 'CUSTOMER'}}, context)).resolves.toMatchObject({
      proposedValue: 'Governed customer.', modelRef: 'model:one'});
    await expect(runtime.requestDiscoveryAnalysis({question: 'Count customers',
      connectorClass: 'database_provider', dialectId: 'firebird',
      accessSurfaceRefs: [], entities: [{canonicalRef: 'resource:customer'}],
      executionAuthorized: false}, context)).resolves.toEqual({
      summary: 'Use a count aggregate.'});
    expect(discoveryResponder.mock.calls.map(([input]) => input.requestType))
      .toEqual(['enrichment', 'analysis_plan']);
    await expect(runtime.requestDiscoveryAnalysis({question: 'Count customers',
      connectorClass: 'database_provider', dialectId: 'firebird',
      accessSurfaceRefs: [], entities: [], executionAuthorized: true}, context))
      .rejects.toThrow(/cannot claim execution authorization/);
  });

  it('keeps AI Discovery assistance explicitly unavailable when not configured', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    expect(runtime.capabilities().discoveryAssistance).toBe(false);
    await expect(runtime.requestDiscoveryEnrichment({kind: 'description'}, {
      currentUser: {id: 'analyst', permissions: ['ai.use',
        'ai.delegate_draft']}})).rejects.toThrow(/No governed AI Interface/);
  });

  it('provides explicit preserve-source precursor migration and no legacy module', async () => {
    const host = architecture(); await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const runtime = await host.services.resolve(AI_INTERFACE_RUNTIME_SERVICE_ID);
    expect(host.modules.has(AI_PRECURSOR_MODULE_ID)).toBe(false);
    expect(runtime.precursor).toMatchObject({moduleId: AI_PRECURSOR_MODULE_ID,
      migrationMode: AI_PRECURSOR_MIGRATION_MODE, automatic: false,
      migrate: expect.any(Function)});
    expect(runtime.migration.prepare).toEqual(expect.any(Function));
  });

  it('registers real task authorities and removes all module contributions atomically', async () => {
    const host = architecture({sessionResponder: async () => ({text: 'answer'})});
    await host.modules.activate(AI_INTERFACE_MODULE_ID);
    const tasks = await host.services.resolve(PLATFORM_SERVICE_IDS.TASKS);
    expect([...tasks.runners.keys()]).toEqual(expect.arrayContaining([
      AI_SESSION_TURN_TASK, 'cdeadmin.ai.background-run.v1']));
    expect([...tasks.runners.keys()]).not.toContain('cdeadmin.ai.plan.execution.v1');   // the host runs plans
    await host.modules.deactivate(AI_INTERFACE_MODULE_ID);
    expect(host.commands.list()).toEqual([]); expect(host.surfaces.list()).toEqual([]);
    expect(host.permissions.list({moduleId: AI_INTERFACE_MODULE_ID})).toEqual([]);
  });
});
