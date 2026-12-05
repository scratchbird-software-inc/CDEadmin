import {CommandRegistry} from 'sources/cdeadmin_ui/commands/CommandRegistry';
import {
  AIReadToolRegistry, AIToolCatalog,
} from 'sources/cdeadmin_ui/modules/ai_interface';

const approvalPolicy = {schemaVersion: 1, policyId: 'approval-main', name: 'Approval',
  riskRules: {R0: 'auto', R1: 'auto', R2: 'review_diff', R3: 'review',
    R4: 'confirm_each', R5: 'typed_confirm', R6: 'dual_or_typed'},
  expiryMinutes: {R4: 15, R5: 5, R6: 5}};
const toolPolicy = {schemaVersion: 1, policyId: 'tool-main', name: 'Tools',
  moduleIds: [], commandIds: ['metadata.read'], deniedCommandIds: [], maxAutomaticRisk: 'R1',
  allowProjectDrafts: true, allowBackgroundTasks: false};
function commandRegistry(result={rows: [{id: 1}]}) {
  const commands = new CommandRegistry(); const execute = jest.fn(async () => result);
  commands.register({id: 'metadata.read', label: 'Read metadata', description: 'Read bounded metadata.',
    permission: ['ai.use', 'metadata.read'], aiExposure: 'read_only', aiRiskClass: 'R1',
    aiModuleId: 'cdeadmin.discovery_intelligence', aiArgumentSchema: {type: 'object',
      additionalProperties: false, required: ['resource'], properties: {resource: {type: 'string'}}},
    aiResultSchema: {type: 'object', additionalProperties: false, required: ['rows'],
      properties: {rows: {type: 'array'}}}, aiContextCostHint: 64, execute});
  commands.register({id: 'legacy.ai.eligible', aiEligible: true, execute: jest.fn()});
  commands.register({id: 'secret.export', description: 'Forbidden secret operation.',
    aiExposure: 'executable', aiRiskClass: 'R7', aiModuleId: 'cdeadmin.security',
    aiArgumentSchema: {type: 'object'}, aiResultSchema: {type: 'object'}, execute: jest.fn()});
  return {commands, execute};
}

describe('AIToolCatalog', () => {
  it('derives only explicitly exposed, permitted and policy-allowed commands', () => {
    const {commands} = commandRegistry(); const authorization = {assertExecutionDecision: jest.fn()};
    const catalog = new AIToolCatalog({commands, authorization});
    const published = catalog.publish({currentUser: {permissions: ['ai.use', 'metadata.read']},
      toolPolicy, approvalPolicy});
    expect(published).toEqual([expect.objectContaining({kind: 'cdeadmin_command',
      commandId: 'metadata.read', riskClass: 'R1', approvalRule: 'auto', contextCostHint: 64,
      requiredPermissions: ['ai.use', 'metadata.read']})]);
    expect(published[0].toolName).toBe('cdeadmin__metadata__read');
    expect(Object.isFrozen(published[0].inputSchema)).toBe(true);
    expect(catalog.publish({currentUser: {permissions: ['ai.use']}, toolPolicy,
      approvalPolicy})).toEqual([]);
    expect(catalog.publish({currentUser: {permissions: ['ai.use', 'metadata.read']},
      toolPolicy: {...toolPolicy, deniedCommandIds: ['metadata.read']}, approvalPolicy})).toEqual([]);
    expect(catalog.publish({currentUser: {permissions: ['ai.use', 'metadata.read']},
      toolPolicy: {...toolPolicy, maxAutomaticRisk: 'R0'}, approvalPolicy})[0].approvalRule).toBe('review');
  });

  it('requires a genuine final decision and validates arguments and results', async () => {
    const {commands, execute} = commandRegistry();
    const authorization = {assertExecutionDecision: jest.fn(() => true)};
    const catalog = new AIToolCatalog({commands, authorization}); const decision = {allowed: true};
    await expect(catalog.invokeCommand('metadata.read', {resource: 'orders'}, decision,
      {currentUser: {permissions: ['ai.use', 'metadata.read']}})).resolves.toEqual({rows: [{id: 1}]});
    expect(authorization.assertExecutionDecision).toHaveBeenCalledWith(
      decision, 'metadata.read', {resource: 'orders'});
    expect(execute).toHaveBeenCalledTimes(1);
    await expect(catalog.invokeCommand('metadata.read', {resource: 'orders', invented: true}, decision,
      {currentUser: {permissions: ['ai.use', 'metadata.read']}})).rejects.toThrow('JSON Schema');
    expect(execute).toHaveBeenCalledTimes(1);
  });

  it('publishes and invokes bounded read-service tools with repeated access checks', async () => {
    const reads = new AIReadToolRegistry(); const accessCheck = jest.fn((context) => context.scope === 'orders');
    const remove = reads.register({id: 'discovery.sample', moduleId: 'cdeadmin.discovery_intelligence',
      description: 'Read a bounded classified sample.', requiredPermissions: ['ai.use'], maxRows: 2,
      maxBytes: 4096, contextCostHint: 32, inputSchema: {type: 'object', additionalProperties: false,
        required: ['limit'], properties: {limit: {type: 'integer', minimum: 1, maximum: 2}}},
      outputSchema: {type: 'object', additionalProperties: false, required: ['rows'],
        properties: {rows: {type: 'array'}}}, accessCheck,
      execute: async ({limit}) => ({rows: [{id: 1}, {id: 2}].slice(0, limit)}),
      classify: () => 'INTERNAL'});
    const {commands} = commandRegistry(); const catalog = new AIToolCatalog({commands, readTools: reads,
      authorization: {assertExecutionDecision: jest.fn()}});
    const published = catalog.publish({currentUser: {permissions: ['ai.use']}, scope: 'orders',
      toolPolicy: {...toolPolicy, commandIds: []}, approvalPolicy});
    expect(published).toEqual([expect.objectContaining({kind: 'read_service',
      readToolId: 'discovery.sample', maxRows: 2, maxBytes: 4096})]);
    await expect(reads.invoke('discovery.sample', {limit: 2}, {
      currentUser: {permissions: ['ai.use']}, scope: 'orders'})).resolves.toEqual(
      expect.objectContaining({classification: 'INTERNAL', rowCount: 2}));
    await expect(catalog.invokeReadTool('discovery.sample', {limit: 1}, {
      currentUser: {permissions: ['ai.use']}, scope: 'orders'})).resolves.toEqual(
      expect.objectContaining({classification: 'INTERNAL', rowCount: 1}));
    await expect(reads.invoke('discovery.sample', {limit: 2}, {
      currentUser: {permissions: ['ai.use']}, scope: 'other'})).rejects.toThrow('access denied');
    expect(accessCheck).toHaveBeenCalledTimes(4); expect(remove()).toBe(true);
  });

  it('refuses unbounded, schema-invalid and secret-bearing read-service results', async () => {
    const reads = new AIReadToolRegistry();
    const base = {moduleId: 'cdeadmin.discovery_intelligence', description: 'Bounded read.',
      requiredPermissions: ['ai.use'], maxRows: 1, maxBytes: 4096,
      inputSchema: {type: 'object'}, outputSchema: {type: 'object'}, accessCheck: () => true,
      classify: () => 'INTERNAL'};
    reads.register({...base, id: 'read.too_many', execute: async () => ({rows: [{id: 1}, {id: 2}]})});
    await expect(reads.invoke('read.too_many', {}, {currentUser: {permissions: ['ai.use']}}))
      .rejects.toThrow('result bound');
    reads.register({...base, id: 'read.secret', execute: async () => ({accessToken: 'unsafe'})});
    await expect(reads.invoke('read.secret', {}, {currentUser: {permissions: ['ai.use']}}))
      .rejects.toThrow('Raw credential');
    expect(() => reads.register({...base, id: 'read.unbounded', maxRows: 0,
      execute: async () => ({})})).toThrow('positive result bounds');
    expect(() => reads.register({...base, id: 'read.secret_schema', execute: async () => ({}),
      inputSchema: {type: 'object', properties: {accessToken: {type: 'string'}}}}))
      .toThrow('Raw credential');
  });
});
