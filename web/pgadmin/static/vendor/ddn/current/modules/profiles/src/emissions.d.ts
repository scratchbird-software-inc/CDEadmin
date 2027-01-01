/**
 * emissions.inventory@1 (catalogue C157): the boundary, the activities, the factors, the multiplications, the totals and the checks of one emissions inventory, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: factors (objects with x_emissions kind factor, value, per, source and year), activities (objects with kind activity, scope, amount, unit and evidence), the use link
 * (an assoc with kind uses from an activity to a factor) and four view options (organisation, period_start, period_end, approach). Every derived number is exact decimal arithmetic on the numbers written:
 * emissions = amount x factor value in kg CO2e, shown in t CO2e (kg divided by 1000, rounded half away from zero to three decimals); a total adds the UNROUNDED kg CO2e and rounds once.
 * Nothing is converted between units, no factor is supplied, nothing is judged, certified or reported. The rules, the order of the lists and the bounds are in standard/codex/EMISSIONS-INVENTORY-RULES.md.
 */
export declare const EMISSIONS_FACTOR_KIND = "factor", EMISSIONS_ACTIVITY_KIND = "activity", EMISSIONS_USE_KIND = "uses";
/** At most this many activities and this many factors are counted; the others are listed and not counted. */
export declare const EMISSIONS_MAX_ACTIVITIES = 40, EMISSIONS_MAX_FACTORS = 20;
/** The widths of a number: an amount has at most 12 digits before the point and 3 after it; a factor value at most 6 before and 6 after. */
export declare const EMISSIONS_AMOUNT_DIGITS: readonly [12, 3], EMISSIONS_FACTOR_DIGITS: readonly [6, 6];
export interface EmissionsObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly value?: unknown;
    readonly per?: unknown;
    readonly source?: unknown;
    readonly year?: unknown;
    readonly scope?: unknown;
    readonly amount?: unknown;
    readonly unit?: unknown;
    readonly evidence?: unknown;
    readonly members?: readonly string[];
}
export interface EmissionsUseInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
}
export interface EmissionsOptions {
    readonly organisation?: unknown;
    readonly period_start?: unknown;
    readonly period_end?: unknown;
    readonly approach?: unknown;
}
export type EmissionsCode = 'SBN-EMISSIONS-KIND' | 'SBN-EMISSIONS-NAME' | 'SBN-EMISSIONS-SCOPE' | 'SBN-EMISSIONS-AMOUNT' | 'SBN-EMISSIONS-UNIT' | 'SBN-EMISSIONS-EVIDENCE' | 'SBN-EMISSIONS-FACTOR' | 'SBN-EMISSIONS-NOFACTOR' | 'SBN-EMISSIONS-MISMATCH' | 'SBN-EMISSIONS-LINK' | 'SBN-EMISSIONS-BOUNDARY' | 'SBN-EMISSIONS-PERIOD' | 'SBN-EMISSIONS-DUPLICATE' | 'SBN-EMISSIONS-LIMIT' | 'SBN-EMISSIONS-OUTSIDE' | 'SBN-EMISSIONS-EMPTY';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface EmissionsIssue {
    readonly code: EmissionsCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface EmissionsFactorRow {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly per: string;
    readonly source: string;
    /** The value as written back (digits without trailing zeros), `not written` or `not read: text`; the year likewise. */
    readonly valueText: string;
    readonly yearText: string;
    /** The value in millionths (a whole number) when it is read; undefined otherwise. */
    readonly value: bigint | undefined;
    /** The number of counted activities that use this factor. */
    readonly usedBy: number;
}
export interface EmissionsActivityRow {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly unit: string;
    readonly evidence: string;
    /** `1`, `2`, `3`, `not written` or `not read: text`; scope is the number when it is read. */
    readonly scopeText: string;
    readonly scope: 1 | 2 | 3 | undefined;
    readonly amountText: string;
    readonly amount: bigint | undefined;
    /** The index of the factor the activity uses (in `factors`), or -1. */
    readonly factor: number;
    /** What the three result columns say: the factor cell, the kg CO2e cell and the t CO2e cell. */
    readonly factorText: string;
    readonly kgText: string;
    readonly tText: string;
    /** True when amount x factor was computed (the amount and the factor value are read, the units agree). */
    readonly computed: boolean;
    /** The unrounded kg CO2e in billionths when computed. */
    readonly kg: bigint | undefined;
}
export interface EmissionsTotalRow {
    readonly label: string;
    readonly activities: number;
    readonly computed: number;
    readonly kgText: string;
    readonly tText: string;
    readonly total: boolean;
}
export interface EmissionsResult {
    readonly organisation: string;
    readonly period: string;
    readonly approach: string;
    readonly activities: readonly EmissionsActivityRow[];
    readonly factors: readonly EmissionsFactorRow[];
    readonly totals: readonly EmissionsTotalRow[];
    /** The lines of the lists under the tables, in the order written. */
    readonly notComputed: readonly string[];
    readonly notCounted: readonly string[];
    readonly issues: readonly EmissionsIssue[];
}
/** "12 activities, 5 factors" ("1 activity", "1 factor"). */
export declare const emissionsCaption: (activities: number, factors: number) => string;
/** A non-negative decimal as a whole number of 10^-decimals: a number or a text of digits with an optional point, at most `ints` digits before it and `decimals` after it; undefined otherwise. */
export declare const emissionsDecimal: (v: unknown, ints: number, decimals: number) => bigint | undefined;
/** A whole number of 10^-scale as text without trailing zeros: (1234500, 3) is 1234.5, (4000, 3) is 4. */
export declare const emissionsFormat: (n: bigint, scale: number) => string;
/** Billionths of kg as tonnes at three decimals, rounded half away from zero (the values are never negative): 2912500000000 / 10^9 = 2912.5 kg is 2.913 t. Always three decimals. */
export declare const emissionsTonnes: (kg: bigint) => string;
/** A date as year-month-day with a real calendar day; the text is returned as written (trimmed); undefined otherwise. */
export declare const emissionsDate: (v: unknown) => string | undefined;
export declare function computeEmissions(objectsIn: readonly EmissionsObjectInput[], usesIn: readonly EmissionsUseInput[], options: EmissionsOptions): EmissionsResult;
