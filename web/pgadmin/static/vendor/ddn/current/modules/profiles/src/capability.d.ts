/**
 * capability.plan@1 (catalogue C120): the scale of levels, the capabilities with their current and target levels, the evidence and the development actions of one capability plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the scale (the view option `levels`, 2 to 9 names written in order and separated by `;`), the capabilities (containers, in the order written) and the evidence and the actions (objects inside a capability).
 * The only derived values are the gap of a capability (the position of its target in the scale minus the position of its current level) and the counts of its actions by status, with their sums. The levels, the assessments and the gaps are the
 * author's assessment: nothing is scored, ranked, certified or compared with any standard, and there is no built-in capability name. The rules are in standard/codex/CAPABILITY-PLAN-RULES.md.
 */
export declare const CAPABILITY_STATUSES: readonly ["planned", "in-progress", "done", "dropped"];
export declare const CAPABILITY_MIN_LEVELS = 2;
export declare const CAPABILITY_MAX_LEVELS = 9;
export interface CapabilityInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly current?: unknown;
    readonly target?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface CapabilityObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly source?: unknown;
    readonly owner?: unknown;
    readonly due?: unknown;
    readonly status?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type CapabilityCode = 'SBN-CAPABILITY-LEVELS' | 'SBN-CAPABILITY-CAPABILITY' | 'SBN-CAPABILITY-KIND' | 'SBN-CAPABILITY-EVIDENCE' | 'SBN-CAPABILITY-ACTION' | 'SBN-CAPABILITY-OUTSIDE' | 'SBN-CAPABILITY-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface CapabilityIssue {
    readonly code: CapabilityCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface CapabilityEvidence {
    readonly key: string;
    readonly text: string;
    readonly source: string;
    readonly note: string;
}
/** An action as drawn: every field as written (a missing one is ''), `status` the readable word or '' and `counted` whether it is in the counts. */
export interface CapabilityAction {
    readonly key: string;
    readonly text: string;
    readonly owner: string;
    readonly due: string;
    readonly status: string;
    readonly statusWritten: string;
    readonly counted: boolean;
    readonly note: string;
}
export interface CapabilityRow {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    /** The level as written ('' when not written) and its position in the scale, from 0 (-1 when it is not written or not a level of the scale, or when the scale is not read). */
    readonly current: string;
    readonly currentIndex: number;
    readonly target: string;
    readonly targetIndex: number;
    /** The gap: the position of the target minus the position of the current level (positions counted from 1, so the same as the difference of the indexes); undefined when either is not read. It may be zero or negative and is never judged. */
    readonly gap: number | undefined;
    readonly evidence: readonly CapabilityEvidence[];
    readonly actions: readonly CapabilityAction[];
    /** Counts of the counted actions by status, in the order of CAPABILITY_STATUSES, and the total of them. */
    readonly counts: readonly number[];
    readonly total: number;
}
export interface CapabilityResult {
    /** The names of the scale in the order written; empty when the scale is missing or is not read. */
    readonly levels: readonly string[];
    readonly levelsWritten: string;
    readonly capabilities: readonly CapabilityRow[];
    readonly evidenceCount: number;
    readonly actionCount: number;
    /** The sums over every capability: counts by status and the total of the counted actions. */
    readonly counts: readonly number[];
    readonly total: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly CapabilityIssue[];
}
/** "3 capabilities, 5 evidence items, 7 actions" ("1 capability", "1 evidence item", "1 action"). */
export declare const capabilityCaption: (c: number, e: number, a: number) => string;
/** The line about a gap: `Gap: 2 levels (position 4 minus position 2).` for a gap that is read, a plain statement when it is not. */
export declare const capabilityGapText: (gap: number | undefined, currentIndex: number, targetIndex: number) => string;
export declare function computeCapability(capsIn: readonly CapabilityInput[], objectsIn: readonly CapabilityObjectInput[], levelsOption: unknown): CapabilityResult;
