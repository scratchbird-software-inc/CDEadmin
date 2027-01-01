/**
 * cohort.retention@1 (catalogue C159): the cells, the totals and the checks of one cohort retention record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: cohorts (containers with x_cohort size and note) and period counts (objects written inside a cohort with x_cohort period, count and note).
 * A record states what was written: the only derived values are the percent of each written cell (count / size, rounded to the nearest whole percent, half up), the "all cohorts" total of each column
 * (the sum of the counts divided by the sum of the sizes, over only the cohorts that have that period written), the columns (every whole period number from the smallest to the largest written anywhere)
 * and the caption "c cohorts, p periods". Nothing forecasts, judges a figure good or bad or defines a retention method. The rules are in standard/codex/COHORT-RULES.md.
 */
export declare const COHORT_KIND = "cohort", COHORT_PERIOD_KIND = "period";
export interface CohortInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly size?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface CohortPeriodInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly period?: unknown;
    readonly count?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type CohortCode = 'SBN-COHORT-SIZE' | 'SBN-COHORT-PERIOD' | 'SBN-COHORT-OVER' | 'SBN-COHORT-DUPLICATE-PERIOD' | 'SBN-COHORT-DUPLICATE' | 'SBN-COHORT-KIND' | 'SBN-COHORT-OUTSIDE' | 'SBN-COHORT-EMPTY';
/** `error` marks a wrong value; an issue without it is a warning. An issue with no key belongs to the whole view. */
export interface CohortIssue {
    readonly code: CohortCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface CohortCell {
    readonly count: number;
    readonly percent: number | undefined;
    readonly exact: number | undefined;
}
export interface CohortRow {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    /** The kind as written when it is not cohort ('' otherwise). */
    readonly badKind: string;
    /** The size; undefined when missing or not a whole number that is not negative. */
    readonly size: number | undefined;
    /** The size as written when it is present but not valid; '' otherwise. */
    readonly sizeWritten: string;
    /** The cells by period number (the first period written with a number holds it). */
    readonly cells: ReadonlyMap<number, CohortCell>;
    /** The notes of periods, in the order written: the period number and the text. */
    readonly periodNotes: readonly {
        readonly period: number;
        readonly note: string;
    }[];
    /** Periods that are not drawn as a cell, as text: a number written twice, or a period or count that is not a whole number that is not negative. */
    readonly notDrawn: readonly string[];
}
export interface CohortTotal {
    readonly period: number;
    readonly count: number;
    readonly size: number;
    readonly cohorts: number;
    readonly percent: number | undefined;
    readonly exact: number | undefined;
}
export interface CohortResult {
    readonly cohorts: readonly CohortRow[];
    readonly columns: readonly number[];
    readonly totals: readonly CohortTotal[];
    /** Periods written outside every cohort (not counted): the text as written. */
    readonly outside: readonly string[];
    /** Objects with a kind that is not period (not counted): title and kind as written. */
    readonly other: readonly {
        readonly title: string;
        readonly kind: string;
    }[];
    readonly issues: readonly CohortIssue[];
}
/** count / size as a whole percent, rounded to the nearest, a half rounded up, by whole-number arithmetic; undefined when the size is 0. */
export declare const cohortPercent: (count: number, size: number) => number | undefined;
/** "6 cohorts, 7 periods" ("1 cohort", "1 period"): p counts the columns, every whole number from the smallest to the largest period written. */
export declare const cohortCaption: (cohorts: number, periods: number) => string;
export declare function computeCohort(cohortsIn: readonly CohortInput[], objectsIn: readonly CohortPeriodInput[]): CohortResult;
