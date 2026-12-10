import { type GraphProjectionResult, type GraphProjectionOptions } from './graph-common.js';
export type { GraphProjectionResult, GraphProjectionOptions } from './graph-common.js';
import type { ModelSnapshot } from '@ddn/types';
import type { ProjectedRecord } from './project-core.js';
import { type LocatedRecord } from './model.js';
export declare const graphProfileIds: readonly string[];
/** A dimension's hierarchy: `part` connectors between two of its own fields, fine to coarse.
 * `ok` is false when the levels form a cycle; they are then drawn as ordinary arrows. */
export declare function dimensionLevels(entry: ProjectedRecord, all: readonly LocatedRecord[]): {
    links: [string, string][];
    depth: Map<string, number>;
    ok: boolean;
};
export declare function projectGraphProfile(snapshot: ModelSnapshot, view: LocatedRecord, entries: readonly ProjectedRecord[], options?: GraphProjectionOptions): GraphProjectionResult;
