/**
 * attribution.record@1 (catalogue C160): the shares, the credit table and the checks of one multi-touch attribution record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: journeys (containers with x_attribution value and note), touchpoints (objects written inside a journey with channel, day and note) and the view options
 * attribution_models, position_first, position_last, decay_half_life and value_unit. A record states what was written and does only the allocation arithmetic: per journey and listed model the share of each touch
 * (first, last, linear, position, decay), the credit of a touch (its share times the value of the journey), the credit of each channel (the sum over all journeys) with its percent of the column total and the caption
 * "j journeys, t touches, m models". Nothing says which model is right, claims that a channel caused a conversion or defines a tracking method. The rules are in standard/codex/ATTRIBUTION-RULES.md.
 */
export declare const ATTRIBUTION_MODELS: readonly ["first", "last", "linear", "position", "decay"];
export declare const ATTRIBUTION_JOURNEY_KIND = "journey", ATTRIBUTION_TOUCH_KIND = "touch";
export interface AttributionJourneyInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly value?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface AttributionTouchInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly channel?: unknown;
    readonly day?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface AttributionOptions {
    readonly models?: unknown;
    readonly first?: unknown;
    readonly last?: unknown;
    readonly halfLife?: unknown;
}
export type AttributionCode = 'SBN-ATTRIBUTION-MODELS' | 'SBN-ATTRIBUTION-WEIGHTS' | 'SBN-ATTRIBUTION-HALFLIFE' | 'SBN-ATTRIBUTION-DAY' | 'SBN-ATTRIBUTION-VALUE' | 'SBN-ATTRIBUTION-CHANNEL' | 'SBN-ATTRIBUTION-KIND' | 'SBN-ATTRIBUTION-OUTSIDE' | 'SBN-ATTRIBUTION-DUPLICATE' | 'SBN-ATTRIBUTION-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface AttributionIssue {
    readonly code: AttributionCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface AttributionTouch {
    readonly key: string;
    readonly channel: string;
    readonly day: number | undefined;
    readonly dayWritten: string;
    readonly note: string;
}
export interface AttributionJourney {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    /** The kind as written when it is not journey ('' otherwise). */
    readonly badKind: string;
    /** The value (1 when not written); undefined when it is written but not read. */
    readonly value: number | undefined;
    readonly isDefault: boolean;
    readonly valueWritten: string;
    readonly touches: readonly AttributionTouch[];
}
export interface AttributionColumn {
    readonly model: string;
    readonly rule: string;
    /** The credit of each channel (same order as the channels of the result), the total and the number of journeys that gave credit. */
    readonly credit: readonly number[];
    readonly total: number;
    readonly counted: number;
}
export interface AttributionResult {
    readonly journeys: readonly AttributionJourney[];
    readonly touches: number;
    readonly models: readonly string[];
    /** Channels as written, in the order of first appearance ('' stands for a touch with no channel). */
    readonly channels: readonly string[];
    readonly columns: readonly AttributionColumn[];
    /** What is not drawn: model words not read, a model left out and why, a journey left out of a column, and anything outside a journey, as text. */
    readonly notDrawn: readonly string[];
    readonly issues: readonly AttributionIssue[];
}
/** A number rounded to two decimals, a half rounded up, written without trailing zeros. */
export declare const attributionNumber: (n: number) => string;
/** The percent of a column total rounded to the nearest whole percent, a half rounded up; undefined when the total is 0. */
export declare const attributionPercent: (credit: number, total: number) => number | undefined;
/** "5 journeys, 12 touches, 3 models" ("1 journey", "1 touch", "1 model"). */
export declare const attributionCaption: (j: number, t: number, m: number) => string;
/** The shares of the touches of one journey under one model (they add up to 1); undefined when a decay weight cannot be worked out. */
export declare function attributionShares(model: string, touches: readonly {
    readonly day: number | undefined;
}[], first?: number, last?: number, halfLife?: number): number[] | undefined;
export declare function computeAttribution(journeysIn: readonly AttributionJourneyInput[], touchesIn: readonly AttributionTouchInput[], options?: AttributionOptions): AttributionResult;
