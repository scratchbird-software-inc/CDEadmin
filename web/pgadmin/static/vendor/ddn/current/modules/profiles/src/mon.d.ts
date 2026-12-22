export declare const MON_SEVERITIES: readonly ["info", "warning", "critical"];
export interface MonInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly value?: unknown;
    readonly unit?: unknown;
    readonly age?: unknown;
    readonly observed?: unknown;
    readonly warn?: unknown;
    readonly crit?: unknown;
    readonly bad?: unknown;
    readonly min?: unknown;
    readonly max?: unknown;
    readonly note?: unknown;
    readonly time?: unknown;
    readonly source?: unknown;
    readonly severity?: unknown;
}
export type MonCode = 'DDN-MON-BOARD' | 'DDN-MON-KIND' | 'DDN-MON-VALUE' | 'DDN-MON-THRESHOLD' | 'DDN-MON-RANGE' | 'DDN-MON-SEVERITY' | 'DDN-MON-SOURCE' | 'DDN-MON-DUPLICATE' | 'DDN-MON-EMPTY';
/** `incomplete` marks something that is only missing (the name, the as-of): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface MonIssue {
    readonly code: MonCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface MonSource {
    readonly key: string;
    readonly title: string;
    readonly unit: string;
    readonly observed: string;
    readonly note: string;
    /** The value as a number, or undefined when missing or not a finite number; `written` then holds what was written ('' when nothing). */
    readonly value: number | undefined;
    readonly written: string;
    readonly age: number | undefined;
    readonly ageWritten: string;
    readonly warn: number | undefined;
    readonly crit: number | undefined;
    readonly bad: 'above' | 'below';
    /** '' when there is no value, no usable threshold or an unusable bad word. */
    readonly state: '' | 'ok' | 'warning' | 'critical';
    /** '' when mon_stale or age is not usable. */
    readonly fresh: '' | 'fresh' | 'stale';
    /** The gauge range, or undefined when min is not below max. */
    readonly range: {
        readonly min: number;
        readonly max: number;
    } | undefined;
    /** 'low' or 'high' when the value is outside the range (the marker is clamped to the end), '' otherwise. */
    readonly off: '' | 'low' | 'high';
    /** Whether a gauge is drawn: the source has a value, a threshold or a written minimum or maximum. */
    readonly scale: boolean;
}
export interface MonEvent {
    readonly key: string;
    readonly title: string;
    readonly time: string;
    readonly source: string;
    readonly severity: string;
    readonly note: string;
}
export interface MonOther {
    readonly key: string;
    readonly title: string;
    readonly kind: string;
}
export interface MonResult {
    readonly sources: readonly MonSource[];
    readonly events: readonly MonEvent[];
    readonly others: readonly MonOther[];
    readonly stale: number | undefined;
    readonly counts: {
        readonly ok: number;
        readonly warning: number;
        readonly critical: number;
        readonly stale: number;
    };
    readonly issues: readonly MonIssue[];
}
/** A displayed number: at most 4 decimals, trailing zeros removed, never "-0". */
export declare const monNumber: (v: number) => string;
/** The position of a number on a gauge from 0 (the minimum) to 1 (the maximum), clamped. */
export declare const monFraction: (v: number, range: {
    readonly min: number;
    readonly max: number;
}) => number;
export declare function computeMon(inputs: readonly MonInput[], board: unknown, asof: unknown, staleOption: unknown): MonResult;
/** "8 sources: 3 ok, 2 warning, 1 critical, 2 stale; 6 events": zero counts and parts that do not apply are left out ("0 sources" when nothing at all is written). */
export declare function monCaption(result: MonResult): string;
