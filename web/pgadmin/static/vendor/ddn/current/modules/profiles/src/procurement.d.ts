/**
 * procurement.flow@1 (catalogue C152): the lists, the evaluation matrix, the weighted scores and the checks of one procurement flow, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: needs, sourcing plans, alternatives and criteria (objects with x_procurement kind need, plan, alternative or criterion), supplier handoffs (containers) and the orders
 * written inside a handoff (objects with kind order, a status word and an as-of date). The record states what was written. The only derived values are the weighted score of each alternative
 * (the sum of weight x score divided by the sum of the weights, rounded to two decimals, a half rounded up, by whole-number arithmetic), the total of the weights and the caption "n needs, a alternatives, c criteria, o orders".
 * It never names a winner, never ranks, never places an order and never compares a date with today. The rules are in standard/codex/PROCUREMENT-FLOW-RULES.md.
 */
export declare const PROC_HANDOFF_KIND = "handoff", PROC_OBJECT_KINDS: readonly ["need", "plan", "alternative", "criterion", "order"];
export declare const PROC_STATUSES: readonly ["planned", "requested", "ordered", "shipped", "received", "closed", "cancelled"];
export type ProcStatus = (typeof PROC_STATUSES)[number];
export interface ProcHandoffInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly alternative?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface ProcObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly need?: unknown;
    readonly weight?: unknown;
    readonly scores?: unknown;
    readonly status?: unknown;
    readonly as_of?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type ProcCode = 'SBN-PROCUREMENT-KIND' | 'SBN-PROCUREMENT-OUTSIDE' | 'SBN-PROCUREMENT-TITLE' | 'SBN-PROCUREMENT-DUPLICATE' | 'SBN-PROCUREMENT-LINK' | 'SBN-PROCUREMENT-WEIGHT' | 'SBN-PROCUREMENT-SCORE' | 'SBN-PROCUREMENT-STATUS' | 'SBN-PROCUREMENT-ASOF' | 'SBN-PROCUREMENT-EMPTY';
/** `error` marks a wrong value; `incomplete` a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface ProcIssue {
    readonly code: ProcCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface ProcItem {
    readonly key: string;
    readonly title: string;
    readonly note: string;
}
export interface ProcPlan extends ProcItem {
    readonly need: string;
}
/** A score cell: `value` is in hundredths (undefined when blank or not read); `text` is what is drawn. */
export interface ProcScore {
    readonly value: number | undefined;
    readonly text: string;
}
export interface ProcCriterion extends ProcItem {
    readonly weight: number | undefined;
    readonly weightText: string;
    readonly scores: readonly ProcScore[];
}
export interface ProcOrder extends ProcItem {
    readonly status: ProcStatus | undefined;
    readonly statusText: string;
    readonly asOf: string;
    readonly asOfText: string;
}
export interface ProcHandoff extends ProcItem {
    readonly alternative: string;
    readonly orders: readonly ProcOrder[];
}
export interface ProcResult {
    readonly needs: readonly ProcItem[];
    readonly plans: readonly ProcPlan[];
    readonly alternatives: readonly ProcItem[];
    readonly criteria: readonly ProcCriterion[];
    readonly handoffs: readonly ProcHandoff[];
    /** The sum of the weights as text, only when every criterion has a weight that reads; '' otherwise. */
    readonly totalWeight: string;
    /** For each alternative, the weighted score as text with two decimals, or n/a. */
    readonly weighted: readonly string[];
    /** The lists of what is written but not drawn in a place of its own: text lines. */
    readonly notDrawn: readonly string[];
    /** The notes of the items, as text lines. */
    readonly notes: readonly string[];
    readonly orderCount: number;
    readonly issues: readonly ProcIssue[];
}
/** A number written with at most four digits before the point and two after, 0 to 1000, as whole hundredths; undefined when it does not read. */
export declare const procHundredths: (v: unknown) => number | undefined;
/** Hundredths as text with the trailing zeros left off (350 is 3.5, 300 is 3, 25 is 0.25). */
export declare const procNumber: (h: number) => string;
/** The weighted score in hundredths: floor((2 N + D) / (2 D)) with N the sum of weight x score (in ten-thousandths) and D the sum of the weights (in hundredths); undefined when D is 0. */
export declare const procWeighted: (weights: readonly number[], scores: readonly number[]) => number | undefined;
export declare const procFixed: (h: number) => string;
/** A calendar date written YYYY-MM-DD that exists (leap years included). */
export declare const procDate: (v: unknown) => boolean;
/** "2 needs, 3 alternatives, 4 criteria, 3 orders" ("1 need", "1 alternative", "1 criterion", "1 order"). */
export declare const procCaption: (needs: number, alternatives: number, criteria: number, orders: number) => string;
export declare function computeProcurement(handoffsIn: readonly ProcHandoffInput[], objectsIn: readonly ProcObjectInput[]): ProcResult;
