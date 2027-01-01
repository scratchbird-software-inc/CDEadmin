/**
 * production.flow@1 (catalogue C153): the steps, the constraints, the work records, the handoffs and the checks of one production or fulfilment plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: steps (containers, in the order written), constraints and work records (objects inside a step), observed handoffs between steps (objects outside every step, with a count).
 * The only derived values are the counts of work records by status for each step, the work-in-progress total, and the handoff counts. Nothing is scheduled, sequenced, optimised or controlled, and nothing is judged.
 * The rules are in standard/codex/PRODUCTION-FLOW-RULES.md.
 */
export declare const PRODUCTION_STATUSES: readonly ["planned", "in-progress", "blocked", "done"];
export declare const PRODUCTION_CONSTRAINTS: readonly ["capacity", "material", "time", "other"];
export interface ProductionStepInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface ProductionObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly type?: unknown;
    readonly id?: unknown;
    readonly quantity?: unknown;
    readonly status?: unknown;
    readonly asOf?: unknown;
    readonly from?: unknown;
    readonly to?: unknown;
    readonly count?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type ProductionCode = 'SBN-PRODUCTION-STEP' | 'SBN-PRODUCTION-KIND' | 'SBN-PRODUCTION-CONSTRAINT' | 'SBN-PRODUCTION-WORK' | 'SBN-PRODUCTION-HANDOFF' | 'SBN-PRODUCTION-OUTSIDE' | 'SBN-PRODUCTION-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface ProductionIssue {
    readonly code: ProductionCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface ProductionConstraint {
    readonly key: string;
    readonly type: string;
    readonly text: string;
}
/** A work record as drawn: every field as written (a missing one is ''), `status` the readable word or '' and `counted` whether it is in the counts. */
export interface ProductionWork {
    readonly key: string;
    readonly id: string;
    readonly item: string;
    readonly quantity: string;
    readonly quantityRead: boolean;
    readonly status: string;
    readonly statusWritten: string;
    readonly asOf: string;
    readonly asOfRead: boolean;
    readonly counted: boolean;
    readonly note: string;
}
export interface ProductionStep {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    readonly constraints: readonly ProductionConstraint[];
    readonly work: readonly ProductionWork[];
    /** Counts of the counted work records by status, in the order of PRODUCTION_STATUSES; the total of them, the work in progress (in-progress + blocked), and the handoffs into and out of the step (sums of their counts). */
    readonly counts: readonly number[];
    readonly total: number;
    readonly wip: number;
    readonly handedIn: number;
    readonly handedOut: number;
}
export interface ProductionHandoff {
    readonly key: string;
    readonly from: number;
    readonly to: number;
    readonly count: number;
    readonly note: string;
}
export interface ProductionResult {
    readonly steps: readonly ProductionStep[];
    readonly handoffs: readonly ProductionHandoff[];
    readonly workRecords: number;
    /** The sums over every step: counts by status, total counted records, and the work in progress. */
    readonly counts: readonly number[];
    readonly total: number;
    readonly wip: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly ProductionIssue[];
}
/** "3 steps, 12 work records, 2 handoffs" ("1 step", "1 work record", "1 handoff"). */
export declare const productionCaption: (s: number, w: number, h: number) => string;
/** A date written as YYYY-MM-DD that is a day of the calendar. */
export declare function productionDate(v: string): boolean;
export declare function computeProduction(stepsIn: readonly ProductionStepInput[], objectsIn: readonly ProductionObjectInput[]): ProductionResult;
