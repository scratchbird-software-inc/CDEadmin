/**
 * flow.metrics@1 (catalogue C048): the figures of a flow picture, shared by the verifier and the renderer.
 * Everything is computed from the dates the author wrote, as of the declared observation cutoff. Nothing is guessed.
 * A date is YYYY-MM-DD, a real calendar day; it is counted as a whole number of days since 1970-01-01 (UTC), so
 * "finished minus started" is a plain difference of whole days and the same day is 0. The rules are in
 * standard/codex/FLOW-METRICS-RULES.md.
 */
export interface FlowInput {
    readonly key: string;
    readonly title: string;
    readonly arrived?: unknown;
    readonly started?: unknown;
    readonly finished?: unknown;
    readonly class?: unknown;
}
export type FlowStatus = 'waiting' | 'progress' | 'done' | 'none' | 'invalid' | 'ignored';
export interface FlowItem {
    readonly key: string;
    readonly title: string;
    readonly cls?: string;
    readonly arrived?: number;
    readonly started?: number;
    readonly finished?: number;
    readonly status: FlowStatus;
}
export interface FlowIssue {
    readonly code: 'DDN-FLOW-CUTOFF' | 'DDN-FLOW-DATES' | 'DDN-FLOW-AFTERCUTOFF';
    readonly message: string;
    readonly key?: string;
}
export interface FlowResult {
    readonly issues: readonly FlowIssue[];
    readonly cutoff?: number;
    readonly windowStart?: number;
    /** Items in the order written, without the ignored ones. */
    readonly items: readonly FlowItem[];
    readonly wip: number;
    readonly throughput: number;
    readonly windowDays: number;
    /** Sum of the cycle times of the items finished in the window, and how many; the average is shown by `average`. */
    readonly cycleSum: number;
    readonly average: string;
    readonly oldest?: {
        readonly item: FlowItem;
        readonly age: number;
    };
}
/** A strict YYYY-MM-DD calendar day as a number of days since 1970-01-01, or undefined. */
export declare function parseDay(value: unknown): number | undefined;
export declare function formatDay(days: number): string;
/** The mean of `sum / count` to one decimal place, half up, by integer arithmetic; "n/a" for no items. */
export declare function oneDecimal(sum: number, count: number): string;
export declare function computeFlow(inputs: readonly FlowInput[], cutoffText: unknown, windowText: unknown): FlowResult;
