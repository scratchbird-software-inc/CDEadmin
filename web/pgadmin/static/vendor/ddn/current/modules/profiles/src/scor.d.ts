/**
 * scor.map@1 (catalogue C151): the categories, the sub-processes, the measures, the counts and the checks of one SCOR DS high-level map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: categories (containers with x_scor category, kind, note), the sub-processes written inside them (objects with x_scor owner, link, note) and the measures written
 * inside them (objects with x_scor kind measure, value, unit, target, note). The seven category names are the only fixed words. A map states what was written: the only derived values are the counts of each
 * category (sub-processes and measures) and the caption (categories used, sub-processes, measures). A measure value and its target are written side by side: nothing compares them, judges them, benchmarks them or
 * names a practice, a metric or a formula of SCOR; the map implies no SCOR certification. The rules are in standard/codex/SCOR-MAP-RULES.md.
 */
export declare const SCOR_CATEGORIES: readonly ["orchestrate", "plan", "order", "source", "transform", "fulfill", "return"];
export type ScorCategoryId = (typeof SCOR_CATEGORIES)[number];
/** The fixed labels, one for each category. */
export declare const SCOR_LABELS: Readonly<Record<ScorCategoryId, string>>;
export interface ScorCategoryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly category?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface ScorObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly owner?: unknown;
    readonly link?: unknown;
    readonly value?: unknown;
    readonly unit?: unknown;
    readonly target?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type ScorCode = 'SBN-SCOR-CATEGORY' | 'SBN-SCOR-PROCESS' | 'SBN-SCOR-MEASURE' | 'SBN-SCOR-KIND' | 'SBN-SCOR-OUTSIDE' | 'SBN-SCOR-DUPLICATE' | 'SBN-SCOR-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface ScorIssue {
    readonly code: ScorCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface ScorProcess {
    readonly key: string;
    readonly name: string;
    readonly owner: string;
    readonly link: string;
    readonly note: string;
}
export interface ScorMeasure {
    readonly key: string;
    readonly name: string;
    readonly note: string;
    readonly unit: string;
    /** The value and the target as the cell text: the number written (two decimals at most) and the unit, or a fixed phrase when missing or not read. '' for a target that is not written. */
    readonly valueText: string;
    readonly targetText: string;
}
export interface ScorCategory {
    readonly id: ScorCategoryId;
    readonly label: string;
    /** True when a category element with this category word is read. */
    readonly written: boolean;
    /** The title of the element when it is written and is not the label again (ignoring capital letters); '' otherwise. */
    readonly title: string;
    readonly note: string;
    readonly processes: readonly ScorProcess[];
    readonly measures: readonly ScorMeasure[];
}
export interface ScorResult {
    readonly categories: readonly ScorCategory[];
    /** Categories read that hold at least one sub-process or measure; sub-processes read; measures read. */
    readonly used: number;
    readonly processes: number;
    readonly measures: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly ScorIssue[];
}
/** "2 categories used, 7 sub-processes, 3 measures" ("1 category used", "1 sub-process", "1 measure"). */
export declare const scorCaption: (c: number, s: number, m: number) => string;
/** The counts of one category as drawn in its header ("3 sub-processes, 1 measure"). */
export declare const scorCounts: (p: number, m: number) => string;
/** A number rounded to two decimals, a half rounded up, written without trailing zeros. */
export declare const scorNumber: (n: number) => string;
export declare function computeScor(catsIn: readonly ScorCategoryInput[], objectsIn: readonly ScorObjectInput[]): ScorResult;
