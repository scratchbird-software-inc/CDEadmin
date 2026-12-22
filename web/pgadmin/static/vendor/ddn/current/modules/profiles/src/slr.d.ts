export declare const SLR_KIND = "objective";
export declare const SLR_GOALS: readonly ["atleast", "atmost"];
export interface SlrInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly service?: unknown;
    readonly window?: unknown;
    readonly measure?: unknown;
    readonly unit?: unknown;
    readonly target?: unknown;
    readonly goal?: unknown;
    readonly observed?: unknown;
    readonly good?: unknown;
    readonly total?: unknown;
    readonly min?: unknown;
    readonly max?: unknown;
    readonly note?: unknown;
}
export type SlrCode = 'DDN-SLR-REVIEW' | 'DDN-SLR-KIND' | 'DDN-SLR-VALUE' | 'DDN-SLR-GOAL' | 'DDN-SLR-OBSERVATION' | 'DDN-SLR-RANGE' | 'DDN-SLR-WINDOW' | 'DDN-SLR-GOOD' | 'DDN-SLR-DUPLICATE' | 'DDN-SLR-EMPTY';
/** `incomplete` marks something that is only missing (the review name): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface SlrIssue {
    readonly code: SlrCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface SlrRow {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly service: string;
    readonly window: string;
    readonly measure: string;
    readonly note: string;
    /** The unit as written; "%" when the observation is computed and no unit is written. */
    readonly unit: string;
    /** The target as a number, or undefined when missing or not a finite number; `targetWritten` then holds what was written ('' when nothing). */
    readonly target: number | undefined;
    readonly targetWritten: string;
    /** The goal word as written; `goalKnown` is true when it is atleast or atmost. */
    readonly goal: string;
    readonly goalKnown: boolean;
    /** The observation used (observed, or good / total x 100), or undefined when none can be used; `observedWritten`, `goodWritten` and `totalWritten` then hold what was written ('' when nothing), so that it can still be drawn as written. */
    readonly observation: number | undefined;
    readonly observedWritten: string;
    readonly goodWritten: string;
    readonly totalWritten: string;
    /** True when the observation is computed from good and total (then good and total are numbers). */
    readonly computed: boolean;
    readonly good: number | undefined;
    readonly total: number | undefined;
    /** '' when the target, the goal or the observation is missing or unusable. */
    readonly result: '' | 'met' | 'missed';
    /** observation - target, undefined when either is missing. */
    readonly margin: number | undefined;
    /** The gauge range, or undefined when min is not below max. */
    readonly range: {
        readonly min: number;
        readonly max: number;
    } | undefined;
    /** 'low' or 'high' when the observation is outside the range (the marker is clamped to the end), '' otherwise. */
    readonly off: '' | 'low' | 'high';
    /** Whether a gauge is drawn: the objective has a target, an observation or a written minimum or maximum. */
    readonly scale: boolean;
}
export interface SlrResult {
    readonly rows: readonly SlrRow[];
    readonly met: number;
    readonly missed: number;
    readonly issues: readonly SlrIssue[];
}
/** A margin as drawn: an explicit + or - sign and at most 4 decimals ("0" when the two numbers are equal at 12 significant digits). */
export declare const slrMargin: (m: number) => string;
export declare function computeSlr(inputs: readonly SlrInput[], review: unknown): SlrResult;
/** "8 objectives: 5 met, 2 missed": zero counts left out ("1 objective"); an objective with no result is in the first number only. */
export declare function slrCaption(result: SlrResult): string;
