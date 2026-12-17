/**
 * okr.tree@1 (catalogue C014): the kinds, the checks, the progress of each key result and the counts of one OKR tree (objectives and key results), shared by the
 * verifier and the renderer. Everything comes from what the author wrote: nodes (objects with x_okr kind, owner, note, start, current, target, unit and status),
 * links (assoc connectors, written from the parent to the child: objective to key result, key result to initiative, and an initiative may hang directly under an
 * objective) and the view option period. The only computed value is the progress of a key result by ONE explicit formula, the linear formula
 * (current - start) / (target - start), shown as a whole-number percentage; the other derived values are the caption counts. Nothing scores the merit of an
 * objective, nothing rolls key results up into an objective, and no universal OKR scoring convention is used. The rules are in standard/codex/OKR-RULES.md.
 */
export type OkrKind = 'objective' | 'result' | 'initiative';
export declare const OKR_KINDS: readonly OkrKind[];
/** The kinds a parent may have, for each kind (the objective has none). An initiative may hang under a key result or directly under an objective. */
export declare const OKR_PARENT_KINDS: Readonly<Record<OkrKind, readonly OkrKind[]>>;
export interface OkrNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly owner?: unknown;
    readonly note?: unknown;
    readonly start?: unknown;
    readonly current?: unknown;
    readonly target?: unknown;
    readonly unit?: unknown;
    readonly status?: unknown;
}
export interface OkrLinkInput {
    readonly from: string;
    readonly to: string;
}
export type OkrCode = 'DDN-OKR-KIND' | 'DDN-OKR-PARENT' | 'DDN-OKR-CYCLE' | 'DDN-OKR-NUMBER' | 'DDN-OKR-TARGET' | 'DDN-OKR-MEASURE' | 'DDN-OKR-OWNER' | 'DDN-OKR-ORPHAN' | 'DDN-OKR-PERIOD';
/** `incomplete` marks something that is only missing (a kind, the period): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface OkrIssue {
    readonly code: OkrCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface OkrNode {
    readonly key: string;
    readonly title: string;
    /** The kind used for drawing and checking: the written kind, or `result` when it is missing or unknown. */
    readonly kind: OkrKind;
    readonly owner: string;
    readonly note: string;
    /** An initiative: the status as written; '' for any other kind. */
    readonly status: string;
    /** A key result: the unit as written; '' for any other kind. */
    readonly unit: string;
    /** A key result: the written numbers; undefined when absent or not a finite number. */
    readonly start: number | undefined;
    readonly current: number | undefined;
    readonly target: number | undefined;
    /** A key result: the numbers line, for example "start 40, now 25, target 10 errors"; '' when no number is valid. */
    readonly numbers: string;
    /** A key result: the whole-number percentage by the linear formula; undefined unless start, current and target are valid and the target differs from the start. */
    readonly progress: number | undefined;
    /** The distinct nodes this one is linked from, in the order the links are written. */
    readonly parents: readonly string[];
    /** The distinct nodes this one is linked to, in the order the links are written. */
    readonly children: readonly string[];
}
export interface OkrResult {
    readonly period: string;
    /** In the order written. */
    readonly nodes: readonly OkrNode[];
    readonly objectives: number;
    readonly results: number;
    readonly initiatives: number;
    readonly issues: readonly OkrIssue[];
}
/** "2 objectives, 5 key results, 6 initiatives" ("1 objective", "1 key result", "1 initiative" when the number is 1). */
export declare const okrCaption: (objectives: number, results: number, initiatives: number) => string;
/** The band above the objectives: "Review period: 2026 Q1". */
export declare const okrPeriodText: (period: string) => string;
export declare const okrOwnerText: (owner: string) => string;
export declare const okrStatusText: (status: string) => string;
export declare const okrProgressText: (percent: number) => string;
/**
 * The progress of a key result by the linear formula: (current - start) / (target - start) times 100, taken to 12 significant digits (so 0.145 is not 14.499999999999998)
 * and rounded to the nearest whole number, a half rounding up (towards the larger number). Not clamped: below 0 and above 100 are returned as they come. Undefined unless
 * the three numbers are finite and the target differs from the start.
 */
export declare function okrProgress(start: unknown, current: unknown, target: unknown): number | undefined;
export declare function computeOkr(inputs: readonly OkrNodeInput[], links: readonly OkrLinkInput[], period: unknown): OkrResult;
