/**
 * burndown.chart@1 (added to catalogue entry C042): the days, the axis and the checks of one burndown chart, shared by the verifier and the renderer.
 * Everything comes from numbers the author wrote: one element for each day (objects with x_burndown day, remaining and ideal) and the view options unit and
 * sprint. The only derived values are the axis step and maximum (a "nice" number chosen from the largest written number, the rule is in
 * standard/codex/BURNDOWN-RULES.md) and the count of days. Nothing is forecast, no trend line, velocity or finish date is worked out, a day without a valid
 * remaining is never interpolated, and the ideal line is the author's own numbers. The rules are in standard/codex/BURNDOWN-RULES.md.
 */
export interface BurndownDayInput {
    readonly key: string;
    readonly title: string;
    readonly day?: unknown;
    readonly remaining?: unknown;
    readonly ideal?: unknown;
}
/** `incomplete` marks something that is only missing (a day label): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface BurndownIssue {
    readonly code: 'DDN-BURNDOWN-DAY' | 'DDN-BURNDOWN-NUMBER' | 'DDN-BURNDOWN-EMPTY' | 'DDN-BURNDOWN-DUPLICATE' | 'DDN-BURNDOWN-IDEAL';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface BurndownDay {
    readonly key: string;
    readonly title: string;
    /** The day label as written (trimmed; a number is shown with String); '' when missing. */
    readonly label: string;
    /** The written remaining; undefined when it is absent or not a valid number (the day is not plotted). */
    readonly remaining: number | undefined;
    /** The written ideal; undefined when it is absent or not a valid number. */
    readonly ideal: number | undefined;
}
export interface BurndownResult {
    readonly unit: string;
    readonly sprint: string;
    /** In the order written. */
    readonly days: readonly BurndownDay[];
    /** The number of day elements written. */
    readonly count: number;
    /** The axis step and the axis maximum (a whole number of steps), and the tick values from 0 to the maximum. */
    readonly step: number;
    readonly max: number;
    readonly ticks: readonly number[];
    readonly issues: readonly BurndownIssue[];
}
/** "1 day", "10 days". */
export declare const burndownCaption: (n: number) => string;
/** A day label: the trimmed text, or a written number shown with String; anything else is missing. */
export declare const dayLabel: (value: unknown) => string;
/**
 * The axis: the step is the smallest of 1, 2 or 5 times a power of ten for which at most 5 steps reach the largest number; the maximum is the step times the number of
 * steps (at least 1 step). With no number, or only zeros, the step is 1 and the maximum 1. The ticks are 0, step, 2 step, ... maximum.
 */
export declare function burndownAxis(largest: number): {
    step: number;
    max: number;
    ticks: number[];
};
export declare function computeBurndown(inputs: readonly BurndownDayInput[], unit: unknown, sprint: unknown): BurndownResult;
