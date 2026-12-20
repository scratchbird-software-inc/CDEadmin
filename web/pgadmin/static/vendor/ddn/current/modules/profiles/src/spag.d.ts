/**
 * spag.diagram@1 (catalogue C070): the alternatives, the lengths and the checks of one spaghetti diagram, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: places (objects), steps (assoc connects with x_spag path, order and note) and the view options spag_scale, spag_unit. The diagram records the paths the author
 * drew; nothing here measures real movement, optimises a route or names a best alternative. The only derived values are the steps, the distinct places and the length of each alternative (the sum of the
 * straight-line distances between the centres of the two places of each step, times spag_scale when it is written) and the caption "p places, a alternatives, s steps". Rules: standard/codex/SPAG-RULES.md.
 */
export declare const SPAG_PLACE_KIND = "place", SPAG_STEP_KIND = "step";
export type SpagCode = 'DDN-SPAG-SCALE' | 'DDN-SPAG-KIND' | 'DDN-SPAG-STEP' | 'DDN-SPAG-ORDER' | 'DDN-SPAG-DUPLICATE' | 'DDN-SPAG-EMPTY';
export interface SpagPlaceInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown; /** The centre of the place in drawing units, when the renderer knows it (the verifier does not). */
    readonly centre?: readonly [number, number] | undefined;
}
export interface SpagStepInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly path?: unknown;
    readonly order?: unknown;
    readonly note?: unknown;
}
export interface SpagIssue {
    readonly code: SpagCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
}
export interface SpagStep {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly order: number | undefined;
    readonly note: string; /** The position in the order of its alternative, counted from 1. */
    readonly n: number; /** The position of the step among all the steps written in the view, counted from 0. */
    readonly written: number; /** The straight-line length in drawing units; undefined when a place has no centre. */
    readonly length: number | undefined;
}
export interface SpagAlternative {
    readonly name: string;
    readonly steps: readonly SpagStep[];
    readonly places: number; /** The sum of the lengths of the measured steps in drawing units, and how many steps were not measured. */
    readonly units: number;
    readonly notMeasured: number;
}
export interface SpagScale {
    readonly value: number | undefined;
    readonly written: boolean;
    readonly unit: string;
}
export interface SpagResult {
    readonly scale: SpagScale;
    readonly places: readonly {
        readonly key: string;
        readonly title: string;
    }[];
    /** Objects with a kind that is not place, and steps that are not read, as written. */
    readonly other: readonly {
        readonly title: string;
        readonly kind: string;
    }[];
    readonly unread: readonly {
        readonly from: string;
        readonly to: string;
        readonly why: string;
    }[];
    readonly alternatives: readonly SpagAlternative[];
    readonly issues: readonly SpagIssue[];
}
export declare const sameText: (text: string) => string;
/** Reads spag_scale: a finite number above 0, written as a number or as text that reads as one. */
export declare function spagScale(value: unknown, unit: unknown): SpagScale;
/** A number rounded to 2 decimals (half up) and written with the trailing zeros removed. */
export declare const spagNumber: (n: number) => string;
/** The length of an alternative as the table writes it. */
export declare function spagLengthText(alt: SpagAlternative, scale: SpagScale): string;
/** "6 places, 2 alternatives, 11 steps" (singular forms for 1). */
export declare const spagCaption: (places: number, alternatives: number, steps: number) => string;
export declare function computeSpag(placesIn: readonly SpagPlaceInput[], stepsIn: readonly SpagStepInput[], scaleIn?: unknown, unitIn?: unknown): SpagResult;
