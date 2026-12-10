/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Schema Comparison adapter over the host. It captures the engine's own catalog, has the host write each change statement for review and
// checks that the target is still what was compared. It has no applyChangePlan: deploying a plan is not built (DD-DEP), so Apply stays refused.

import {SCHEMA_SNAPSHOT_SCHEMA} from '../../schema_compare/contracts';
import {sideOf} from './hostFrameworks';

const NOT_APPLIED = 'A plan made from a comparison is for review and export. Applying it from here is not built.';

function envelope(answer, value) {
  return {supportState: answer.supportState, providerVersion: answer.providerVersion, evidence: answer.evidence ?? {},
    warnings: answer.warnings ?? [], nativeDetails: answer.nativeDetails ?? {}, value};
}

const plain = (value, engine) => ({supportState: 'supported_via_cdeadmin', providerVersion: engine, evidence: {}, warnings: [],
  nativeDetails: {}, value});

export function schemaCompareAdapter(host) {
  const captured = new Map();
  return {
    async captureSchemaSnapshot(reference) {
      const answer = await host.post('schema_compare/capture', {side: sideOf(reference)});
      captured.set(answer.value.snapshotId, answer);
      return envelope(answer, answer.value);
    },

    async normalizeForCompare(value) {
      const answer = captured.get(value.snapshotId);
      return envelope(answer, {schema: SCHEMA_SNAPSHOT_SCHEMA, schemaVersion: 1, snapshotId: value.snapshotId, revision: value.revision,
        capturedAt: new Date().toISOString(), objects: value.objects});
    },

    // The comparison itself uses the normalized facts; there is nothing engine-specific to add per pair.
    async compareNativeProperties(left) {
      return plain({comparable: true}, left.kind);
    },

    async renderChangeOperation(operation, {targetRef, targetSide, leftSnapshot, rightSnapshot}) {
      const source = targetSide === 'right' ? leftSnapshot : rightSnapshot;
      const target = targetSide === 'right' ? rightSnapshot : leftSnapshot;
      const object = operation.action === 'drop'
        ? target.objects.find((item) => item.id === operation.targetObjectId)
        : source.objects.find((item) => item.id === operation.sourceObjectId);
      const parent = object?.parentId ? (operation.action === 'drop' ? target : source).objects.find((item) => item.id === object.parentId) : null;
      const answer = await host.post('schema_compare/render', {
        engine: targetRef.provider, sourceEngine: source.providerId,
        operation: {action: operation.action, kind: operation.kind, qualifiedName: operation.qualifiedName},
        source: object ? {native: object.native} : null,
        parentInTarget: Boolean(parent && target.objects.some((item) => item.kind === parent.kind && item.qualifiedName === parent.qualifiedName)),
      });
      return {...plain({nativeStatement: answer.nativeStatement}, targetRef.provider),
        warnings: answer.warnings, nativeDetails: {...answer.nativeDetails, executable: answer.executable}};
    },

    async validateChangePlan(plan) {
      const answer = await host.post('schema_compare/check_target',
        {side: sideOf(plan.targetRef), revision: plan.comparisonRevisions[plan.targetSide]});
      const written = plan.operations.filter((item) => item.nativeDetails?.executable !== false).map((item) => item.id);
      return {...plain({valid: answer.unchanged, applySupported: false, targetRevision: answer.revision, materializedOperationIds: written,
        errors: answer.unchanged ? [] : ['The target has changed since it was compared. Compare again.'],
        warnings: [NOT_APPLIED], partialSelectionValidated: true}, plan.targetRef.provider), warnings: answer.warnings};
    },
  };
}
