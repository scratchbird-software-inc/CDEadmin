import { type EventLog } from './eventlog.js';
/**
 * process.conformance@1 (catalogue C146): an event log replayed against an explicitly written, deterministic finite-state model, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: events (objects of kind `event` with a case, an activity and a finish time), states (objects of kind `state`, with the flags `initial` and `final` written as `yes`) and
 * steps (`assoc` connectors from a state to a state with an activity). Each case is replayed from the initial state, one event after the other; the result of a case is `conforms`, `first invalid event` or `incomplete`.
 * Nothing is aligned, repaired, scored or inferred. The reading of the log (cases, order, times) is the shared module eventlog.ts. The rules are in standard/codex/PROCESS-CONFORMANCE-RULES.md.
 */
export declare const PCONF_KINDS: readonly ["event", "state"];
export declare const PCONF_MAX_STATES = 16, PCONF_MAX_STEPS = 40;
export type PconfKind = (typeof PCONF_KINDS)[number];
export interface PconfNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly case?: unknown;
    readonly activity?: unknown;
    readonly at?: unknown;
    readonly start?: unknown;
    readonly initial?: unknown;
    readonly final?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface PconfLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly activity?: unknown;
    readonly note?: unknown;
}
export type PconfCode = 'SBN-PCONFORMANCE-TITLE' | 'SBN-PCONFORMANCE-KIND' | 'SBN-PCONFORMANCE-EVENT' | 'SBN-PCONFORMANCE-STATE' | 'SBN-PCONFORMANCE-MODEL' | 'SBN-PCONFORMANCE-STEP' | 'SBN-PCONFORMANCE-OUTSIDE' | 'SBN-PCONFORMANCE-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface PconfIssue {
    readonly code: PconfCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface PconfState {
    readonly key: string;
    readonly title: string;
    readonly initial: boolean;
    readonly final: boolean;
    readonly note: string;
}
/** A step as read: `from` and `to` are indexes into `states`; there is one step for each state and activity, in the order written. */
export interface PconfStep {
    readonly key: string;
    readonly from: number;
    readonly to: number;
    readonly activity: string;
    readonly note: string;
}
export type PconfVerdict = 'conforms' | 'invalid' | 'incomplete' | 'not-replayed';
export declare const PCONF_WORDS: Readonly<Record<PconfVerdict, string>>;
export interface PconfCase {
    readonly id: string;
    readonly events: number;
    readonly trace: readonly string[];
    readonly verdict: PconfVerdict;
    /** For `invalid`: the 1-based position of the first invalid event in the case, its activity and the title of the state the case was in. */
    readonly position: number;
    readonly activity: string;
    readonly state: string;
    /** The title of the state the replay stopped in (the state of the last valid event; for `invalid` the same as `state`), or '' when it was not replayed. */
    readonly ended: string;
    readonly detail: string;
}
export interface PconfResult {
    readonly title: string;
    readonly states: readonly PconfState[];
    readonly steps: readonly PconfStep[];
    readonly cases: readonly PconfCase[];
    readonly events: number;
    /** Index into `states` of the initial state, or -1 when there is not exactly one. */ readonly initial: number;
    /** The cases with each verdict, in the order conforms, invalid, incomplete, not-replayed. */ readonly counts: readonly number[];
    readonly log: EventLog;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly PconfIssue[];
}
/** "3 states, 5 steps, 12 events in 4 cases: conforms 2, first invalid event 1, incomplete 1" (and ", not replayed n" when a case was not replayed). */
export declare const pconformanceCaption: (s: number, t: number, e: number, c: number, counts: readonly number[]) => string;
export declare function computePconformance(nodesIn: readonly PconfNodeInput[], linksIn: readonly PconfLinkInput[], viewTitle: unknown): PconfResult;
