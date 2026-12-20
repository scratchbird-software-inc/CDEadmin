/**
 * spc.chart@1 (catalogue C066, initial statistical-control pack): the statistics of one individuals and moving-range chart, shared by the verifier and the renderer.
 * Everything comes from numbers the author wrote (objects with x_spc label, value, note; the view options unit and spc_baseline). The only computed values are X-bar,
 * the moving ranges, MR-bar, UCL, LCL and the flags: the formulas are in standard/codex/SPC-RULES.md. The axis ranges are drawing code and live in the presentation package.
 */
export interface SpcInput {
    readonly key: string;
    readonly title: string;
    readonly label?: unknown;
    readonly value?: unknown;
    readonly note?: unknown;
}
/** `incomplete` marks something only missing (a value, a baseline): a warning while the file is a draft, an error in a review. `error` marks a wrong value. */
export interface SpcIssue {
    readonly code: 'DDN-SPC-VALUE' | 'DDN-SPC-BASELINE' | 'DDN-SPC-EMPTY' | 'DDN-SPC-DUPLICATE';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface SpcPoint {
    readonly key: string;
    readonly label: string;
    readonly note: string;
    /** The written value; undefined when absent or not a finite number (the point is not plotted). */
    readonly value: number | undefined;
    /** The moving range to the previous valid point (undefined for the first valid point and for a point not plotted). */
    readonly mr: number | undefined;
    readonly inBaseline: boolean;
    readonly flagged: boolean;
    /** What was written when the value is present but not a finite number (drawn under the charts); '' otherwise. */
    readonly written: string;
}
export interface SpcResult {
    readonly unit: string;
    readonly points: readonly SpcPoint[];
    /** Valid points, baseline points and flagged points. */
    readonly valid: number;
    readonly baseline: number;
    readonly flagged: number;
    /** X-bar, MR-bar, UCL and LCL; all undefined when no limits can be computed. */
    readonly xbar?: number | undefined;
    readonly mrbar?: number | undefined;
    readonly ucl?: number | undefined;
    readonly lcl?: number | undefined;
    /** The text of a spc_baseline that is not usable, as written; '' when none. */
    readonly badBaseline: string;
    readonly issues: readonly SpcIssue[];
}
/** A displayed number: at most 4 decimals, trailing zeros removed, never "-0". */
export declare const spcNumber: (v: number) => string;
export declare const spcCaption: (n: number, b: number, k: number) => string;
export declare const spcLabel: (v: unknown) => string;
export declare function computeSpc(inputs: readonly SpcInput[], unit: unknown, baselineOption: unknown): SpcResult;
