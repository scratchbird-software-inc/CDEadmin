/////////////////////////////////////////////////////////////
// Connectors, direct queries, results and emergency control: the host decides, the page shows.
/////////////////////////////////////////////////////////////

import {
  AIHostBackgroundRuns, AIHostClient, AIHostConnectorService, AIHostEmergencyControl, AIHostQueryAuthority,
  AIHostResultHandles, AIHostToolCatalog, hostModelTester, hostSessionResponder, resumeHostConversation,
} from 'sources/cdeadmin_ui/modules/ai_interface';

const view = (id, connectorClass='database_provider', state='unconfigured') => ({
  profile: {connectorId: id, name: id, connectorClass}, revision: 1, state, descriptor: null,
  identity: null, capabilities: null, health: null, diagnostics: [], preparedCount: 0});
const flush = () => new Promise((resolve) => setImmediate(resolve));

describe('AIHostClient requests', () => {
  it('builds the query, result, connector and emergency requests', async () => {
    const api = {get: jest.fn(async () => ({data: {data: 1}})), post: jest.fn(async () => ({data: {data: 2}})),
      delete: jest.fn(async () => ({data: {data: {revoked: true}}}))};
    const client = new AIHostClient(api); const scope = {projectKey: 'p', agentProfileId: 'a'};
    await client.compileQuery(scope, {queryId: 'q'}); await client.query('q'); await client.executeQuery(scope, 'q', ['a-1']);
    await client.executeQuery(scope, 'q'); await client.cancelQuery('q'); await client.cancelAsk('t-1');
    await client.conversations('p'); await client.conversation('c1'); await client.closeConversation('c1');
    await client.resultDescriptor('h'); await client.resultSlice('h', {offset: 0, limit: 5});
    await client.resultStatistics('h', ['a']); await client.revokeResult('h');
    await client.syncConnectors('p'); await client.connectorAction('enable', 'p', 'c');
    await client.columnRules('p'); await client.changeColumnRule({projectKey: 'p', action: 'remove', connectorId: '*', column: 'c'});
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/column-rules?projectKey=p');
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/column-rules', {projectKey: 'p', action: 'remove', connectorId: '*', column: 'c'});
    await client.emergency(); await client.emergencyAction('disable_all', {reason: 'x'});
    await client.tools(scope); await client.invokeTool(scope, 'ai.query.compile', {source: 's'});
    await client.startBackground(scope, {goal: 'g'}); await client.backgroundRuns('p'); await client.backgroundRun('r1');
    await client.cancelBackground('r1');
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/tools', scope);
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/tools/invoke', {...scope, commandId: 'ai.query.compile', arguments: {source: 's'}});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/queries/compile', {...scope, request: {queryId: 'q'}});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/queries/q/execute', {...scope, approvalIds: ['a-1']});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/queries/q/execute', scope);
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/results/h/slice', {offset: 0, limit: 5});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/results/h/statistics', {fields: ['a']});
    expect(api.delete).toHaveBeenCalledWith('/cdeadmin/ai/results/h');
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/connectors/enable', {projectKey: 'p', connectorId: 'c'});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/connectors/sync', {projectKey: 'p'});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/emergency', {action: 'disable_all', reason: 'x'});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/ask/cancel', {turnId: 't-1'});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/background/start', {...scope, goal: 'g'});
    expect(api.post.mock.calls.map((call) => call[0])).toContain('/cdeadmin/ai/background/r1/cancel');
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/background?projectKey=p');
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/background/r1');
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/conversations?projectKey=p');
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/conversations/c1');
    expect(api.post.mock.calls.map((call) => call[0])).toContain('/cdeadmin/ai/conversations/c1/close');
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/emergency');
  });
});

describe('AIHostConnectorService', () => {
  const make = () => {
    const local = {list: jest.fn(() => [view('mcp-1', 'mcp_generic', 'ready')]), get: jest.fn((id) => view(id, 'mcp_generic')),
      create: jest.fn(async (profile) => view(profile.connectorId, 'mcp_generic')), enable: jest.fn(async () => 'local-enabled'),
      update: jest.fn(async () => 'local-updated'), test: jest.fn(), disable: jest.fn(), revoke: jest.fn(),
      refreshCapabilities: jest.fn(), health: jest.fn(), prepare: jest.fn(async () => 'prepared'), execute: jest.fn(),
      cancel: jest.fn(), close: jest.fn(), adapters: {has: () => true}};
    const host = {syncConnectors: jest.fn(async () => ({connectors: [view('db-1'), view('mcp-2', 'mcp_generic')],
      classes: ['database_provider']})),
    connectorAction: jest.fn(async (action, project, id) => ({...view(id, 'database_provider', action === 'enable' ? 'ready' : 'disabled'),
      ...(action === 'test' ? {testResult: {state: 'ready'}} : {})}))};
    return {service: new AIHostConnectorService({host, local}), host, local};
  };

  it('shows only database connectors from the host and keeps the others in the page service', async () => {
    const {service, host} = make();
    const listed = await service.sync('analytics');
    expect(host.syncConnectors).toHaveBeenCalledWith('analytics');
    expect(listed.map((item) => item.profile.connectorId)).toEqual(['db-1', 'mcp-1']);
    expect(service.get('db-1').profile.connectorClass).toBe('database_provider');
    expect(service.get('mcp-1').profile.connectorClass).toBe('mcp_generic');
  });

  it('sends lifecycle requests for a hosted connector by id and takes the host state', async () => {
    const {service, host, local} = make();
    await service.sync('analytics');
    expect((await service.enable('db-1')).state).toBe('ready');
    expect(host.connectorAction).toHaveBeenCalledWith('enable', 'analytics', 'db-1');
    expect((await service.disable('db-1')).state).toBe('disabled');
    const tested = await service.test('db-1');
    expect(tested.testResult).toEqual({state: 'ready'});
    await service.revoke('db-1'); await service.refreshCapabilities('db-1'); await service.health('db-1');
    expect(host.connectorAction.mock.calls.map((call) => call[0])).toEqual(
      ['enable', 'disable', 'test', 'revoke', 'refresh', 'health']);
    expect(await service.enable('mcp-1')).toBe('local-enabled');
    expect(local.enable).toHaveBeenCalledTimes(1);
    expect(await service.prepare('mcp-1', {})).toBe('prepared');                  // tool operations stay in the page
  });

  it('creates and updates a database connector by letting the host read the stored profile', async () => {
    const {service, host, local} = make();
    const created = await service.create({connectorId: 'db-1', connectorClass: 'database_provider'}, {projectId: 'analytics'});
    expect(created.profile.connectorId).toBe('db-1'); expect(host.syncConnectors).toHaveBeenCalledWith('analytics');
    await service.update('db-1', {connectorId: 'db-1', connectorClass: 'database_provider'}, {projectId: 'analytics'});
    expect(host.connectorAction).toHaveBeenCalledWith('update', 'analytics', 'db-1');
    await service.create({connectorId: 'mcp-9', connectorClass: 'mcp_generic'}, {projectId: 'analytics'});
    expect(local.create).toHaveBeenCalled();
    service.disable('never-synced'); expect(local.disable).toHaveBeenCalledWith('never-synced');   // not hosted: the page service
  });

  it('learns of a project once and refuses a hosted request for an unknown connector', async () => {
    const {service, host} = make();
    service.noteProject('analytics'); service.noteProject('analytics'); service.noteProject(null);
    await flush();
    expect(host.syncConnectors).toHaveBeenCalledTimes(1);
    expect(() => service._project('nope')).toThrow('not known to the host');
    expect(() => new AIHostConnectorService({})).toThrow(TypeError);
    expect(() => new AIHostConnectorService({host})).toThrow(TypeError);
  });

  it('allows a failed sync to be tried again', async () => {
    const {service, host} = make();
    host.syncConnectors.mockRejectedValueOnce(new Error('down'));
    service.noteProject('analytics'); await flush(); await flush();
    service.noteProject('analytics'); await flush();
    expect(host.syncConnectors).toHaveBeenCalledTimes(2);
  });
});

describe('AIHostQueryAuthority and AIHostResultHandles', () => {
  const review = {schema: 'cdeadmin.ai-query-review.v1', queryId: 'q1', queryClassification: 'read_only', riskClass: 'R1'};
  const context = {projectId: 'p', agentProfileId: 'agent'};

  it('compiles through the host, keeps the review for display and executes with approval ids only', async () => {
    const host = {compileQuery: jest.fn(async () => review), executeQuery: jest.fn(async () => ({kind: 'result_handle'})),
      cancelQuery: jest.fn(async () => ({requested: true}))};
    const queries = new AIHostQueryAuthority({host});
    expect((await queries.compile({queryId: 'q1', connectorId: 'c'}, context)).queryId).toBe('q1');
    expect(host.compileQuery).toHaveBeenCalledWith({projectKey: 'p', agentProfileId: 'agent'}, {queryId: 'q1', connectorId: 'c'});
    expect(queries.review('q1').riskClass).toBe('R1');
    await queries.execute('q1', {...context, approvalEvidence: [{approvalId: 'a-1'}, 'a-2']});
    expect(host.executeQuery).toHaveBeenCalledWith({projectKey: 'p', agentProfileId: 'agent'}, 'q1', ['a-1', 'a-2']);
    expect(() => queries.review('q1')).toThrow('Unknown AI query');                // one execution per query
    await queries.compile({queryId: 'q2'}, context);
    expect((await queries.cancel('q2')).requested).toBe(true);
    await expect(queries.execute('nope', context)).rejects.toThrow('Unknown AI query');
  });

  it('needs the project and agent, and drops the review even when the host refuses the execution', async () => {
    const host = {compileQuery: jest.fn(async () => review), executeQuery: jest.fn(async () => { throw new Error('denied'); })};
    const queries = new AIHostQueryAuthority({host});
    await expect(queries.compile({queryId: 'q1'}, {})).rejects.toThrow('needs the project and the agent profile');
    await queries.compile({queryId: 'q1'}, context);
    await expect(queries.execute('q1', context)).rejects.toThrow('denied');
    expect(() => queries.review('q1')).toThrow('Unknown AI query');
    expect(() => new AIHostQueryAuthority({})).toThrow(TypeError);
  });

  it('reads a result only through the host', async () => {
    const host = {resultDescriptor: jest.fn(async () => ({handleId: 'h'})), resultSlice: jest.fn(async () => ({values: []})),
      resultStatistics: jest.fn(async () => ({statistics: {}})), revokeResult: jest.fn(async () => ({revoked: true}))};
    const handles = new AIHostResultHandles({host});
    expect((await handles.descriptor('h')).handleId).toBe('h');
    await handles.slice('h', {offset: 2}); await handles.statistics('h', ['a']);
    expect(host.resultSlice).toHaveBeenCalledWith('h', {offset: 2, limit: 100});
    expect(await handles.revoke('h')).toBe(true);
    expect(() => new AIHostResultHandles({})).toThrow(TypeError);
  });
});

describe('AIHostEmergencyControl', () => {
  const state = (overrides={}) => ({moduleEnabled: true, writesEnabled: true, standingApprovalsEnabled: true,
    disabledModelRefs: [], revokedAgentRefs: [], revokedCredentialRefs: [], disabledCommandIds: [], approvalRevision: 1,
    toolCatalogRevision: 0, reauthorizationRevision: 0, ...overrides});
  const make = (initial=state()) => {
    let current = initial;
    const host = {emergency: jest.fn(async () => current),
      emergencyAction: jest.fn(async (action, body) => {
        if(action === 'disable_all') current = state({moduleEnabled: false, approvalRevision: 2, reauthorizationRevision: 1});
        if(action === 'commands_disabled') current = state({disabledCommandIds: body.refs});
        return action === 'kill_runs' ? {killed: ['r1']} : {};
      })};
    return {control: new AIHostEmergencyControl({host}), host};
  };
  const operation = {commandId: 'ai.query.execute_read', riskClass: 'R1'};

  it('denies until the host state has been read, then mirrors it', async () => {
    const {control} = make();
    expect(control.authorizationCheck({operation, context: {}}).allowed).toBe(false);
    await control.refresh();
    expect(control.authorizationCheck({operation, context: {}}).allowed).toBe(true);
    expect(control.snapshot().approvalRevision).toBe(1);
  });

  it('sends each administrator action to the host and then shows the host state', async () => {
    const {control, host} = make();
    await control.refresh();
    const after = await control.disableAll({reason: 'stop', scope: ['plan']});
    expect(host.emergencyAction).toHaveBeenCalledWith('disable_all', {reason: 'stop', scope: ['plan']});
    expect(after.moduleEnabled).toBe(false); expect(control.approvalEpoch()).toBe(2);
    expect(control.authorizationCheck({operation, context: {}})).toMatchObject({allowed: false, reason: 'The AI module is disabled.'});
    await control.setCommandsDisabled(['ai.query.execute_read'], true, 'why');
    expect(host.emergencyAction).toHaveBeenCalledWith('commands_disabled', {refs: ['ai.query.execute_read'], on: true, reason: 'why'});
    expect(control.snapshot().disabledCommandIds).toEqual(['ai.query.execute_read']);
    expect(await control.killRuns({reason: 'x'})).toEqual(['r1']);
  });

  it('does not change its mirror when the host refuses an action', async () => {
    const {control, host} = make();
    await control.refresh();
    host.emergencyAction.mockRejectedValueOnce(new Error('The current user lacks ai.admin.'));
    await expect(control.disableWrites({reason: 'x'})).rejects.toThrow('lacks ai.admin');
    expect(control.snapshot().writesEnabled).toBe(true);
    expect(() => new AIHostEmergencyControl({})).toThrow(TypeError);
  });
});

describe('AIHostToolCatalog', () => {
  const scope = {projectKey: 'p', agentProfileId: 'agent'};
  const context = {projectId: 'p', agentProfileId: 'agent', currentUser: {id: 7, permissions: []}};
  const hosted = [{toolName: 'cdeadmin__ai__query__compile', commandId: 'ai.query.compile', riskClass: 'R0'},
    {toolName: 'cdeadmin__ai__query__execute_read', commandId: 'ai.query.execute_read', riskClass: 'R1'}];
  const make = () => {
    const host = {tools: jest.fn(async () => ({tools: hosted})), invokeTool: jest.fn(async () => ({kind: 'result_handle'}))};
    const local = {commands: {get: jest.fn()}, invokeReadTool: jest.fn(async () => 'read'),
      readTools: {published: jest.fn(() => [{toolName: 'cdeadmin__discovery__search', kind: 'read_service'}])}};
    return {tools: new AIHostToolCatalog({host, local}), host, local};
  };

  it('offers what the host offers plus the page read tools, with the cautious approval rule for those', async () => {
    const {tools, host, local} = make();
    const offered = await tools.publish(context);
    expect(host.tools).toHaveBeenCalledWith(scope);
    expect(offered.map((item) => item.toolName)).toEqual(['cdeadmin__ai__query__compile',
      'cdeadmin__ai__query__execute_read', 'cdeadmin__discovery__search']);
    expect(local.readTools.published.mock.calls[0][1]).toBe('review');
    await expect(tools.publish({})).rejects.toThrow('for a project and an agent profile');
  });

  it('proposes only a tool the host offers and carries a call out in the host, ignoring any decision the caller holds', async () => {
    const {tools, host} = make();
    const proposal = await tools.propose({commandId: 'ai.query.compile', arguments: {source: 'select 1'}}, context);
    expect(proposal).toMatchObject({commandId: 'ai.query.compile', riskClass: 'R0', authority: 'host'});
    await expect(tools.propose({commandId: 'provider.drop', arguments: {}}, context)).rejects.toThrow('not AI-eligible');
    expect(await tools.invokeCommand('ai.query.execute_read', {queryId: 'q'}, {decisionId: 'forged'}, context)).toEqual({kind: 'result_handle'});
    expect(host.invokeTool).toHaveBeenCalledWith(scope, 'ai.query.execute_read', {queryId: 'q'});
    expect(await tools.invokeReadTool('discovery.search', {}, context)).toBe('read');
    expect(tools.hostBacked).toBe(true);
    expect(() => new AIHostToolCatalog({})).toThrow(TypeError);
  });
});

describe('the host model call', () => {
  const session = {projectId: 'analytics', agentProfileRef: 'agent', mode: 'ASK'};

  it('asks the host to call the model and sends only the prompt, the mode and the scopes the session names', async () => {
    const host = {ask: jest.fn(async () => ({output: {text: 'ok'}, requiresHumanReview: true}))};
    const signal = new AbortController().signal;
    const answer = await hostSessionResponder(host)({session, prompt: 'What tables?',
      context: [{reference: 'scope-db', exposureLevel: 'SCHEMA', classification: 'INTERNAL'}], signal}, {});
    expect(answer.requiresHumanReview).toBe(true);
    expect(host.ask).toHaveBeenCalledWith({projectKey: 'analytics', agentProfileId: 'agent'},
      {prompt: 'What tables?', mode: 'ASK', conversation: true, turnId: expect.any(String),
        contextItems: [{scopeId: 'scope-db'}]}, {signal});
    await expect(hostSessionResponder(host)({session: {...session, projectId: null}, prompt: 'x', context: []}))
      .rejects.toThrow();
    expect(() => hostSessionResponder({})).toThrow(TypeError);
  });

  it('names the host conversation on later turns and sends no history of its own', async () => {
    const host = {ask: jest.fn(async () => ({output: {text: 'ok'}}))};
    await hostSessionResponder(host)({session: {...session, conversationId: 'conv-1', messages: [{role: 'user', text: 'FORGED'}]},
      prompt: 'And the columns?', context: []});
    const body = host.ask.mock.calls[0][1];
    expect(body.conversationId).toBe('conv-1');
    expect(body.conversation).toBeUndefined();
    expect(JSON.stringify(body)).not.toContain('FORGED');
  });

  it('reads a conversation from the host and opens a session on it', async () => {
    const host = {conversation: jest.fn(async () => ({conversationId: 'c1', turns: [{prompt: 'p', answer: 'a'}]}))};
    const runtime = {resumeSession: jest.fn(() => ({sessionId: 's'}))};
    const view = await resumeHostConversation(host, runtime, {conversationId: 'c1', agentProfileRef: 'agent',
      projectId: 'analytics', name: 'Old'}, {currentUser: {id: 1}});
    expect(view).toEqual({sessionId: 's'});
    expect(host.conversation).toHaveBeenCalledWith('c1');
    expect(runtime.resumeSession).toHaveBeenCalledWith({conversationId: 'c1', name: 'Old', agentProfileRef: 'agent',
      mode: 'ASK', projectId: 'analytics', turns: [{prompt: 'p', answer: 'a'}]}, {currentUser: {id: 1}});
    await expect(resumeHostConversation({}, runtime, {conversationId: 'c1'})).rejects.toThrow(TypeError);
  });

  it('tells the host to cancel the turn when the page aborts the question', async () => {
    const controller = new AbortController();
    let release;
    const host = {cancelAsk: jest.fn(async () => ({})),
      ask: jest.fn(() => new Promise((resolve) => { release = resolve; }))};
    const pending = hostSessionResponder(host)({session, prompt: 'x', context: [], signal: controller.signal});
    const turnId = host.ask.mock.calls[0][1].turnId;
    expect(host.cancelAsk).not.toHaveBeenCalled();
    controller.abort();
    expect(host.cancelAsk).toHaveBeenCalledWith(turnId);
    release({output: {text: 'late'}});
    await pending;
    const done = new AbortController();
    await hostSessionResponder({ask: jest.fn(async () => ({})), cancelAsk: host.cancelAsk})(
      {session, prompt: 'y', context: [], signal: done.signal});
    done.abort();
    expect(host.cancelAsk).toHaveBeenCalledTimes(1);                 // a finished turn is not cancelled
  });

  it('tests a stored model profile through the host, never sending the profile', async () => {
    const host = {testModel: jest.fn(async () => ({ok: true, provider: 'acme'}))};
    const tester = hostModelTester(host);
    expect(await tester({profileId: 'model-main', credentialRef: 'cde-secret://ai/key'}, {projectId: 'analytics'}))
      .toEqual({ok: true, provider: 'acme'});
    expect(host.testModel).toHaveBeenCalledWith({projectKey: 'analytics'}, 'model-main');
    await expect(tester({profileId: 'm'}, {})).rejects.toThrow();
    expect(() => hostModelTester({})).toThrow(TypeError);
  });

  it('sends the request path with an abort signal only when there is one', async () => {
    const api = {get: jest.fn(), post: jest.fn(async () => ({data: {data: {}}}))};
    const client = new AIHostClient(api); const signal = new AbortController().signal;
    await client.ask({projectKey: 'p', agentProfileId: 'a'}, {prompt: 'x'}, {signal});
    await client.ask({projectKey: 'p', agentProfileId: 'a'}, {prompt: 'x'});
    await client.testModel({projectKey: 'p'}, 'm');
    expect(api.post).toHaveBeenNthCalledWith(1, '/cdeadmin/ai/ask', {projectKey: 'p', agentProfileId: 'a', prompt: 'x'}, {signal});
    expect(api.post).toHaveBeenNthCalledWith(2, '/cdeadmin/ai/ask', {projectKey: 'p', agentProfileId: 'a', prompt: 'x'});
    expect(api.post).toHaveBeenNthCalledWith(3, '/cdeadmin/ai/models/test', {projectKey: 'p', modelProfileId: 'm'});
  });
});

describe('AIHostBackgroundRuns', () => {
  it('sends only a goal, an agent id and a duration, and follows the run the host goes on with', async () => {
    const states = [{runId: 'r1', state: 'running', turns: 1}, {runId: 'r1', state: 'completed', turns: 2, message: 'done'}];
    const host = {startBackground: jest.fn(async () => ({runId: 'r1', state: 'running', maxTurns: 3})),
      backgroundRun: jest.fn(async () => states.shift())};
    const timers = []; const service = new AIHostBackgroundRuns({host, setTimer: (fn) => { timers.push(fn); return timers.length; },
      clearTimer: jest.fn()});
    const ref = await service.start({projectId: 'p', agentProfile: {profileId: 'agent', secret: 'NO'}, goal: 'Check orders',
      contextRefs: ['db'], maxMinutes: 10, stopOnApproval: true, budgetPolicy: {maxRunMinutes: 9999}}, {});
    expect(ref).toMatchObject({runId: 'r1', state: 'running', agentProfileRef: 'agent'});
    expect(host.startBackground).toHaveBeenCalledWith({projectKey: 'p', agentProfileId: 'agent'},
      {goal: 'Check orders', maxMinutes: 10, stopOnApproval: true, contextItems: [{scopeId: 'db'}]});
    await flush(); expect(service.runs.get('r1').state).toBe('running');
    timers.shift()(); await flush();
    expect(service.runs.get('r1')).toMatchObject({state: 'completed', turns: 2, message: 'done'});
    expect(timers).toHaveLength(0);
  });

  it('lists the host runs after a reload and cancels through the host', async () => {
    const host = {startBackground: jest.fn(), backgroundRuns: jest.fn(async () => ({runs: [{runId: 'r9', state: 'failed', message: 'interrupted'}]})),
      cancelBackground: jest.fn(async () => ({cancelled: true})), backgroundRun: jest.fn(async () => ({runId: 'r9', state: 'cancelled'}))};
    const service = new AIHostBackgroundRuns({host});
    expect((await service.refresh('p')).map((item) => item.runId)).toEqual(['r9']);
    expect(await service.cancel('r9')).toBe(true);
    expect(() => new AIHostBackgroundRuns({host: {}})).toThrow(TypeError);
    service.dispose();
  });
});
