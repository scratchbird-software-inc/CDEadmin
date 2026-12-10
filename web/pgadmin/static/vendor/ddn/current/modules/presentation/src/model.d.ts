import type { Json, ModelSnapshot, Ref } from '@ddn/types';
export type DataRecord = Record<string, unknown>;
export interface LocatedRecord {
    readonly file: string;
    readonly record: DataRecord;
    readonly owner: string;
    readonly ref: Ref;
}
export declare const object: (value: unknown) => DataRecord;
export declare const array: (value: unknown) => unknown[];
export declare const str: (value: unknown, fallback?: string) => string;
export declare const num: (value: unknown, fallback?: number) => number;
export declare function pathValue(value: unknown, path: string): unknown;
export declare function refKey(ref: Ref): string;
export declare function records(snapshot: ModelSnapshot): LocatedRecord[];
export declare function resolveRecord(all: readonly LocatedRecord[], reference: unknown, declaringFile: string): LocatedRecord | undefined;
export declare function findRecord(snapshot: ModelSnapshot, ref: Ref): LocatedRecord | undefined;
/** The name of a record for lists, search, accessible names and other places that are not drawing: its title, else its name, else a placeholder naming its role. */
export declare function nameOf(record: DataRecord): string;
/**
 * The text a diagram draws for a record. An explicit title wins, even an empty one, and an empty title means no text; the name is drawn
 * only when no title is given at all (owner decision 2026-12-07: an element with an empty title draws no text).
 */
export declare function titleOf(record: DataRecord): string;
/** The text drawn for a record in a view: the occurrence's own title when it has one (even an empty one), else the record's. */
export declare function displayTitle(appearance: LocatedRecord | undefined, definition: LocatedRecord): string;
export declare function tableData(snapshot: ModelSnapshot, item: LocatedRecord): {
    columns: DataRecord[];
    rows: unknown[][];
};
export declare function asJson(value: unknown): Json;
