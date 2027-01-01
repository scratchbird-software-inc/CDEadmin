/**
 * olap.cube@1 (catalogue C161): the member trees, the pivot and the checks of one OLAP cube, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: dimensions (containers), members (objects inside a dimension, with an optional parent), measures (objects outside every dimension, with one of the aggregation words),
 * facts (objects with `at` coordinates and `values`) and the view options rows, columns, measures, slice and show_totals. A cube states what was written and rolls up only what is safe to roll up: a cell is the
 * aggregation (sum, count, min or max; none for a measure that cannot be rolled up) over the facts whose coordinates fall in the member of its row (the member and its descendants), the member of its column
 * and the slice. It is no query engine, runs no MDX or DAX and never infers a measure. The rules are in standard/codex/OLAP-RULES.md.
 */
export declare const OLAP_AGGREGATIONS: readonly ["sum", "count", "min", "max", "none"];
export interface OlapDimensionInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface OlapObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly parent?: unknown;
    readonly aggregation?: unknown;
    readonly unit?: unknown;
    readonly note?: unknown;
    readonly at?: unknown;
    readonly values?: unknown;
    readonly members?: readonly string[];
}
export interface OlapOptions {
    readonly rows?: unknown;
    readonly columns?: unknown;
    readonly measures?: unknown;
    readonly slice?: unknown;
    readonly totals?: unknown;
}
export type OlapCode = 'SBN-OLAP-DIMENSION' | 'SBN-OLAP-MEMBER' | 'SBN-OLAP-MEASURE' | 'SBN-OLAP-FACT' | 'SBN-OLAP-VIEW' | 'SBN-OLAP-OUTSIDE' | 'SBN-OLAP-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface OlapIssue {
    readonly code: OlapCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface OlapMember {
    readonly key: string;
    readonly name: string;
    readonly depth: number;
    readonly leaf: boolean;
    readonly note: string;
    readonly set: readonly number[];
}
export interface OlapDimension {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    readonly members: readonly OlapMember[];
}
export interface OlapMeasure {
    readonly key: string;
    readonly name: string;
    readonly aggregation: string;
    readonly unit: string;
    readonly note: string;
}
/** One row or column of the pivot: a member (a subtotal when it has children) or the grand total. */
export interface OlapEntry {
    readonly name: string;
    readonly depth: number;
    readonly subtotal: boolean;
    readonly total: boolean;
}
export interface OlapResult {
    readonly dimensions: readonly OlapDimension[];
    readonly measures: readonly OlapMeasure[];
    readonly facts: number;
    /** The pivot, when rows and columns are both readable: the row entries, the column entries, the measures shown (indexes into measures) and the cell texts [row][column][shown measure] ('' blank, 'n/a', or the number). */
    readonly rowsTitle: string;
    readonly columnsTitle: string;
    readonly rows: readonly OlapEntry[];
    readonly columns: readonly OlapEntry[];
    readonly shown: readonly number[];
    readonly cells: readonly (readonly (readonly string[])[])[];
    /** The slice as written, `Dimension = Member` for each readable part, and the dimensions that are in neither the rows, the columns nor the slice. */
    readonly slice: readonly string[];
    readonly summed: readonly string[];
    /** Lines under the picture: notes of dimensions, members, measures and labelled facts, and everything written but not drawn. */
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly OlapIssue[];
}
/** "3 dimensions, 2 measures, 20 facts" ("1 dimension", "1 measure", "1 fact"). */
export declare const olapCaption: (d: number, m: number, f: number) => string;
/** The aggregation of the values of the facts that match a cell ('' when none match; for none: the value of exactly one fact, otherwise n/a). */
export declare function olapAggregate(aggregation: string, values: readonly number[]): string;
export declare function computeOlap(dimsIn: readonly OlapDimensionInput[], objectsIn: readonly OlapObjectInput[], options?: OlapOptions): OlapResult;
