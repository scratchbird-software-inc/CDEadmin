/**
 * process.performance@1 (catalogue C147): the times of an event log. Everything comes from what the author wrote: events (objects of kind `event`) with a case, an activity, a finish time `at` and optionally a `start` time.
 * The only derived values are, for each case, the elapsed time (first start-or-finish to last finish), for each variant (distinct activity sequence) the count of cases and the minimum, mean and maximum elapsed time, and, for each
 * activity, the count of events and of events that carry both `start` and `at` (measured) with the minimum, mean and maximum of finish minus start. An activity with no start evidence is "not measured": nothing is estimated, no waiting
 * or service time is inferred from events that only record a completion, and no bottleneck is named. Reading the log is the shared eventlog.ts. The rules are in standard/codex/PROCESS-PERFORMANCE-RULES.md.
 */
export declare const PPERF_KIND = "event";
export type PPerfCode = 'SBN-PPERF-KIND' | 'SBN-PPERF-OUTSIDE' | 'SBN-PPERF-CASE' | 'SBN-PPERF-ACTIVITY' | 'SBN-PPERF-TIME' | 'SBN-PPERF-TIE' | 'SBN-PPERF-LIMIT' | 'SBN-PPERF-EMPTY';
export interface PPerfInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly case?: unknown;
    readonly activity?: unknown;
    readonly at?: unknown;
    readonly start?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface PPerfIssue {
    readonly code: PPerfCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface PPerfCase {
    readonly id: string;
    readonly variant: number;
    readonly events: number;
    readonly from: string;
    readonly to: string;
    readonly elapsed: number;
}
export interface PPerfVariant {
    readonly label: string;
    readonly trace: readonly string[];
    readonly cases: number;
    readonly min: number;
    readonly mean: number;
    readonly max: number;
}
export interface PPerfActivity {
    readonly name: string;
    readonly events: number;
    readonly measured: number;
    readonly min?: number;
    readonly mean?: number;
    readonly max?: number;
}
export interface PPerfEvent {
    readonly key: string;
    readonly caseId: string;
    readonly activity: string;
    readonly start: string;
    readonly finish: string;
    readonly duration?: number;
}
export interface PPerfResult {
    readonly events: number;
    readonly cases: readonly PPerfCase[];
    readonly variants: readonly PPerfVariant[];
    readonly all: {
        readonly cases: number;
        readonly min: number;
        readonly mean: number;
        readonly max: number;
    } | undefined;
    readonly activities: readonly PPerfActivity[];
    readonly rows: readonly PPerfEvent[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly PPerfIssue[];
}
/** "12 events, 5 cases, 3 variants" ("1 event", "1 case", "1 variant"). */
export declare const pperfCaption: (events: number, cases: number, variants: number) => string;
export declare function computePerformance(inputs: readonly PPerfInput[]): PPerfResult;
