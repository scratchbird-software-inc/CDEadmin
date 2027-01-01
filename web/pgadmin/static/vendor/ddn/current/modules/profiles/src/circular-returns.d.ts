/**
 * circular.returns@1 (catalogue C154): the tables, the lists and the checks of one returns record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: reasons (containers with x_returns note) and the products returned for each reason (objects written inside a reason with x_returns quantity, unit, assessment,
 * disposition, recovered, recovered_unit, evidence and note). A record states what was written: the only derived values are the counts per reason and per disposition, the quantity per reason and per disposition
 * in each unit, and the share of each of those quantities in the total of the same unit (a whole percent, a half rounded up, by whole-number arithmetic on thousandths). Units are never converted or added together,
 * the recovery evidence is drawn as written and nothing is derived from it. Nothing decides a credit or a refund, certifies a material, assesses a life cycle or scores circularity. The rules are in standard/codex/CIRCULAR-RETURNS-RULES.md.
 */
export declare const RETURNS_REASON_KIND = "reason", RETURNS_PRODUCT_KIND = "product";
/** The six fixed disposition words, in the order the disposition table draws them. */
export declare const RETURNS_DISPOSITIONS: readonly string[];
export interface ReturnsReasonInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface ReturnsProductInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly quantity?: unknown;
    readonly unit?: unknown;
    readonly assessment?: unknown;
    readonly disposition?: unknown;
    readonly recovered?: unknown;
    readonly recovered_unit?: unknown;
    readonly evidence?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type ReturnsCode = 'SBN-RETURNS-KIND' | 'SBN-RETURNS-REASON' | 'SBN-RETURNS-PRODUCT' | 'SBN-RETURNS-QUANTITY' | 'SBN-RETURNS-DISPOSITION' | 'SBN-RETURNS-RECOVERY' | 'SBN-RETURNS-DUPLICATE' | 'SBN-RETURNS-OUTSIDE' | 'SBN-RETURNS-EMPTY';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface ReturnsIssue {
    readonly code: ReturnsCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
/** One line of a table of quantities: the unit as first written, the quantity, and the share of the total of the same unit ('n/a' when that total is 0). */
export interface ReturnsLine {
    readonly unit: string;
    readonly quantity: string;
    readonly share: string;
}
export interface ReturnsGroup {
    readonly title: string;
    readonly count: number;
    readonly lines: readonly ReturnsLine[];
}
export interface ReturnsRow {
    readonly title: string;
    readonly reason: string;
    readonly quantity: string;
    readonly disposition: string;
}
export interface ReturnsResult {
    readonly products: readonly ReturnsRow[];
    readonly byReason: readonly ReturnsGroup[];
    readonly byDisposition: readonly ReturnsGroup[];
    readonly reasons: number;
    readonly productCount: number;
    readonly dispositions: number;
    readonly assessed: number;
    readonly withEvidence: number;
    /** The lines of the lists under the tables, in the order written. */
    readonly assessments: readonly string[];
    readonly recoveries: readonly string[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly ReturnsIssue[];
}
/** A quantity as whole thousandths: a number or a text of at most 9 digits, a point and at most 3 digits, never negative; undefined otherwise. */
export declare const returnsQuantity: (v: unknown) => bigint | undefined;
/** Thousandths as text, without trailing zeros: 8500n is 8.5, 30000n is 30. */
export declare const returnsFormat: (thousandths: bigint) => string;
/** part / total as a whole percent, rounded to the nearest, a half up, by whole numbers; undefined when the total is 0. */
export declare const returnsPercent: (part: bigint, total: bigint) => number | undefined;
/** "5 products, 3 reasons, 3 dispositions" ("1 product", "1 reason", "1 disposition"). */
export declare const returnsCaption: (products: number, reasons: number, dispositions: number) => string;
export declare function computeReturns(reasonsIn: readonly ReturnsReasonInput[], productsIn: readonly ReturnsProductInput[]): ReturnsResult;
