/////////////////////////////////////////////////////////////
// CDEadmin AI connector profiles: the shape a connector profile asset may have.
//
// The connector itself (its state, session, preparation and execution) is held by the host; see AIHostConnectorService.
/////////////////////////////////////////////////////////////

import {immutable, noRawSecrets, plainObject, platformValue} from '../../platform/serviceUtils';
import {stablePlatformId} from '../../platform/PlatformRegistry';
import {AI_CONNECTOR_TYPES, AI_DISCOVERY_STATE_MACHINES} from '../../specifications/ai_discovery_zero_grey';

export const AI_CONNECTOR_STATES = AI_DISCOVERY_STATE_MACHINES.ai_connector;
export const AI_CONNECTOR_CLASSES = Object.freeze(AI_CONNECTOR_TYPES.types.map((item) => item.id));
const DATABASE = new Set(['database_provider', 'scratchbird_sbsql', 'scratchbird_compatibility']);
const FIELDS = new Set(['schemaVersion', 'connectorId', 'name', 'connectorClass', 'enabled',
  'providerId', 'connectionProfileRef', 'dialectId', 'workareaSchemaRef', 'mcpEndpointRef',
  'mcpProtocolProfile', 'principalBinding', 'credentialRef', 'policyRef', 'resourceScopeRefs',
  'state', 'capabilitySnapshotRef']);
const optional = (value, label) => value == null ? null : platformValue(value, label);
function list(value, label) { if(!Array.isArray(value)) throw new TypeError(`${label} must be an array.`);
  const result = value.map((item) => platformValue(item, label)); if(new Set(result).size !== result.length)
    throw new TypeError(`${label} contains duplicates.`); return result; }

export function createAIConnectorProfile(input) {
  plainObject(input, 'AI connector profile'); noRawSecrets(input, 'AI connector profile');
  const unknown = Object.keys(input).filter((field) => !FIELDS.has(field)); if(unknown.length)
    throw new TypeError(`AI connector profile contains unsupported field ${unknown[0]}.`);
  if(input.schemaVersion !== 1) throw new TypeError('AI connector profile schema version is invalid.');
  if(!AI_CONNECTOR_CLASSES.includes(input.connectorClass)) throw new TypeError('AI connector class is invalid.');
  if(typeof input.enabled !== 'boolean') throw new TypeError('AI connector enabled state must be boolean.');
  if(!AI_CONNECTOR_STATES.includes(input.state)) throw new TypeError('AI connector state is invalid.');
  const value = immutable({schemaVersion: 1, connectorId: stablePlatformId(input.connectorId,
    'AI connector ID'), name: platformValue(input.name, 'AI connector name'),
  connectorClass: input.connectorClass, enabled: input.enabled, providerId: optional(input.providerId,
    'AI connector provider'), connectionProfileRef: optional(input.connectionProfileRef,
    'AI connection profile'), dialectId: optional(input.dialectId, 'AI connector dialect'),
  workareaSchemaRef: optional(input.workareaSchemaRef, 'AI connector workarea'),
  mcpEndpointRef: optional(input.mcpEndpointRef, 'AI MCP endpoint'),
  mcpProtocolProfile: optional(input.mcpProtocolProfile, 'AI MCP protocol profile'),
  principalBinding: platformValue(input.principalBinding, 'AI principal binding'),
  credentialRef: optional(input.credentialRef, 'AI credential reference'),
  policyRef: platformValue(input.policyRef, 'AI policy reference'),
  resourceScopeRefs: list(input.resourceScopeRefs ?? [], 'AI resource scopes'), state: input.state,
  capabilitySnapshotRef: optional(input.capabilitySnapshotRef, 'AI capability snapshot')});
  if(DATABASE.has(value.connectorClass) && (!value.providerId || !value.connectionProfileRef))
    throw new TypeError('Database AI connectors require provider and connection references.');
  // A credential is not required: the connection owns its credentials and the account's rights are the boundary
  // (owner decision, 2026-12-04). The host refuses one on save; the page stays tolerant of older saved profiles.
  if(value.connectorClass === 'scratchbird_sbsql' && value.dialectId !== 'sbsql')
    throw new TypeError('ScratchBird native connectors require the SBsql dialect.');
  if(value.connectorClass === 'scratchbird_compatibility' && (!value.dialectId || !value.workareaSchemaRef))
    throw new TypeError('ScratchBird compatibility connectors require dialect and sandboxed workarea.');
  if(['scratchbird_mcp', 'mcp_generic'].includes(value.connectorClass) &&
      (!value.mcpEndpointRef || !value.mcpProtocolProfile)) throw new TypeError(
    'MCP connectors require endpoint and protocol profile references.'); return value;
}
