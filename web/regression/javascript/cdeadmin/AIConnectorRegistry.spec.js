/////////////////////////////////////////////////////////////
// CDEadmin AI connector runtime tests.
/////////////////////////////////////////////////////////////

import Ajv2020 from 'ajv/dist/2020';
import connectorProfileSchema from 'sources/cdeadmin_ui/specifications/ai_discovery_zero_grey/machine/schemas/ai-connector-profile.schema.json';
import {
  AI_CONNECTOR_CLASSES, createAIConnectorProfile,
} from 'sources/cdeadmin_ui/modules/ai_interface';

function profile(connectorClass='database_provider', changes={}) {
  const id = changes.connectorId ?? `connector-${connectorClass.replaceAll('_', '-')}`;
  const value = {
    schemaVersion: 1, connectorId: id, name: `Test ${connectorClass}`,
    connectorClass, enabled: true, providerId: null,
    connectionProfileRef: null, dialectId: null, workareaSchemaRef: null,
    mcpEndpointRef: null, mcpProtocolProfile: null,
    principalBinding: `principal-${id}`, credentialRef: null,
    policyRef: 'asset:ai-policy/default', resourceScopeRefs: ['resource:test'],
    state: 'unconfigured', capabilitySnapshotRef: null,
  };
  if(['database_provider', 'scratchbird_sbsql',
    'scratchbird_compatibility'].includes(connectorClass)) {
    Object.assign(value, {providerId: `provider.${connectorClass}`,
      connectionProfileRef: `connection:${id}`, credentialRef: `keyring:${id}`});
  }
  if(connectorClass === 'scratchbird_sbsql') value.dialectId = 'sbsql';
  if(connectorClass === 'scratchbird_compatibility') Object.assign(value,
    {dialectId: 'postgresql', workareaSchemaRef: 'scratchbird:workarea/postgresql'});
  if(['scratchbird_mcp', 'mcp_generic'].includes(connectorClass)) Object.assign(value,
    {mcpEndpointRef: `mcp:${id}`, mcpProtocolProfile: 'mcp:2026-06'});
  return {...value, ...changes};
}

describe('AI connector profile contract', () => {
  it('creates schema-valid profiles for every exact connector class', () => {
    const validate = new Ajv2020({strict: false}).compile(connectorProfileSchema);
    expect(AI_CONNECTOR_CLASSES).toEqual(['cdeadmin_capability', 'database_provider',
      'scratchbird_sbsql', 'scratchbird_compatibility', 'scratchbird_mcp',
      'mcp_generic', 'external_service']);
    for(const connectorClass of AI_CONNECTOR_CLASSES) {
      const created = createAIConnectorProfile(profile(connectorClass));
      expect(validate(created)).toBe(true);
    }
  });

  it('rejects invented fields, raw secrets, duplicates and incomplete class contracts', () => {
    expect(() => createAIConnectorProfile({...profile(), invented: true})).toThrow('unsupported field');
    expect(() => createAIConnectorProfile({...profile(), password: 'unsafe'})).toThrow('Raw credential');
    expect(() => createAIConnectorProfile(profile('database_provider', {connectionProfileRef: null})))
      .toThrow('require provider and connection');
    // The connection owns its credentials (owner decision, 2026-12-04): none is required.
    expect(createAIConnectorProfile(profile('database_provider', {credentialRef: null})).credentialRef).toBeNull();
    expect(() => createAIConnectorProfile(profile('scratchbird_sbsql', {dialectId: 'postgresql'})))
      .toThrow('require the SBsql dialect');
    expect(() => createAIConnectorProfile(profile('scratchbird_compatibility',
      {workareaSchemaRef: null}))).toThrow('require dialect and sandboxed workarea');
    expect(() => createAIConnectorProfile(profile('mcp_generic', {mcpEndpointRef: null})))
      .toThrow('require endpoint and protocol');
    expect(() => createAIConnectorProfile(profile('external_service',
      {resourceScopeRefs: ['resource:a', 'resource:a']}))).toThrow('contains duplicates');
  });
});
