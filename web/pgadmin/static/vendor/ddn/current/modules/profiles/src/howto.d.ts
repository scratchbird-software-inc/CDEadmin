/**
 * doc.howto@1 (catalogue C124): the goal, the prerequisites, the ordered steps and the alternatives of one how-to document, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a goal, prerequisites and steps (objects outside every container), and alternatives (containers) that hold their own short steps and name the step they replace.
 * The only derived values are counts (the prerequisites, the steps, the alternatives, the steps with a check, with a runbook reference and with an alternative, the alternative steps). Nothing is run, ticked, graded or published,
 * and a runbook reference is text that is never resolved. The rules are in standard/codex/DOC-HOWTO-RULES.md.
 */
export declare const HOWTO_ORDER_MAX = 99;
export declare const HOWTO_ALT_STEPS_MAX = 5;
export interface HowtoContainerInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly step?: unknown;
    readonly useWhen?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface HowtoObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly order?: unknown;
    readonly check?: unknown;
    readonly runbook?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type HowtoCode = 'SBN-HOWTO-KIND' | 'SBN-HOWTO-GOAL' | 'SBN-HOWTO-PREREQ' | 'SBN-HOWTO-STEP' | 'SBN-HOWTO-ALT' | 'SBN-HOWTO-OUTSIDE' | 'SBN-HOWTO-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface HowtoIssue {
    readonly code: HowtoCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface HowtoGoal {
    readonly key: string;
    readonly text: string;
    readonly note: string;
}
export interface HowtoPrerequisite {
    readonly key: string;
    readonly text: string;
    readonly note: string;
}
/** A step as drawn: its order (1 to 99, as written), the action (the title), the optional check and runbook reference texts and the optional note. */
export interface HowtoStep {
    readonly key: string;
    readonly order: number;
    readonly action: string;
    readonly check: string;
    readonly runbook: string;
    readonly note: string;
}
export interface HowtoAlternative {
    readonly key: string;
    readonly name: string;
    readonly useWhen: string;
    readonly note: string;
    readonly steps: readonly HowtoStep[];
}
export interface HowtoMainStep extends HowtoStep {
    readonly alternatives: readonly HowtoAlternative[];
}
export interface HowtoResult {
    readonly goal: HowtoGoal | undefined;
    readonly prerequisites: readonly HowtoPrerequisite[];
    readonly steps: readonly HowtoMainStep[];
    /** The alternatives drawn, the steps of the procedure that have a check, a runbook reference and an alternative, and the steps of the alternatives drawn. */
    readonly alternatives: number;
    readonly withCheck: number;
    readonly withRunbook: number;
    readonly withAlternative: number;
    readonly alternativeSteps: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly HowtoIssue[];
}
/** "2 prerequisites, 5 steps, 1 alternative" ("1 prerequisite", "1 step", "1 alternative"). */
export declare const howtoCaption: (p: number, s: number, a: number) => string;
/** An order or a step number: a whole number from 1 to 99 written in digits without a leading zero. */
export declare const howtoNumber: (v: string) => number | undefined;
export declare function computeHowto(altsIn: readonly HowtoContainerInput[], objectsIn: readonly HowtoObjectInput[]): HowtoResult;
