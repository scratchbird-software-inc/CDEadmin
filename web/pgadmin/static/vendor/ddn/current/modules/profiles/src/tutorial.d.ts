/**
 * doc.tutorial@1 (catalogue C123): the cards, the counts and the order check of one tutorial, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: one tutorial (a container with x_tutorial kind, audience and note) and its learning steps (objects written inside it with x_tutorial order, action, state, diagram, outcome and note).
 * A tutorial is a DOCUMENT STRUCTURE: nothing is run, graded, tracked or certified. The only derived values are counts (steps, steps with a diagram, steps with no outcome) and the check of the written order numbers
 * (a number written twice is an error, a gap between two written numbers is a warning). A diagram is authored text drawn as a chip: it is never resolved or opened. The rules are in standard/codex/TUTORIAL-RULES.md.
 */
export declare const TUTORIAL_KIND = "tutorial", TUTORIAL_STEP_KIND = "step";
/** The most steps one tutorial may have, the highest order number, the longest text of an authored part and the longest diagram reference. */
export declare const TUTORIAL_MAX_STEPS = 40, TUTORIAL_MAX_ORDER = 999, TUTORIAL_MAX_TEXT = 600, TUTORIAL_MAX_DIAGRAM = 120;
export interface TutorialInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly audience?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface TutorialStepInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly order?: unknown;
    readonly action?: unknown;
    readonly state?: unknown;
    readonly diagram?: unknown;
    readonly outcome?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type TutorialCode = 'SBN-TUTORIAL-KIND' | 'SBN-TUTORIAL-TUTORIAL' | 'SBN-TUTORIAL-STEP' | 'SBN-TUTORIAL-ORDER' | 'SBN-TUTORIAL-OUTCOME' | 'SBN-TUTORIAL-DIAGRAM' | 'SBN-TUTORIAL-DUPLICATE' | 'SBN-TUTORIAL-OUTSIDE' | 'SBN-TUTORIAL-LIMIT' | 'SBN-TUTORIAL-EMPTY';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface TutorialIssue {
    readonly code: TutorialCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface TutorialCard {
    readonly title: string;
    /** The badge: the written order number, or '?' when the order is missing or not read. */
    readonly badge: string;
    /** `order not read: abc` when the order is written and wrong, else ''. */
    readonly orderNote: string;
    readonly action: string;
    readonly state: string;
    readonly diagram: string;
    readonly diagramRead: boolean;
    readonly outcome: string;
    readonly note: string;
}
export interface TutorialResult {
    readonly title: string;
    readonly audience: string;
    readonly note: string;
    readonly hasTutorial: boolean;
    readonly cards: readonly TutorialCard[];
    readonly stepCount: number;
    readonly withDiagram: number;
    readonly noOutcome: number;
    /** The lines of the order check, and the lines of what is not counted. */
    readonly orderLines: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly TutorialIssue[];
}
/** An order number: a whole number from 1 to 999, written as a number or as a text of digits with no sign and no leading zero; undefined otherwise. */
export declare const tutorialOrder: (v: unknown) => number | undefined;
/** A diagram reference is read when it is a text of 1 to 120 characters on one line (a view id or a file name; it is never opened). */
export declare const tutorialDiagramRead: (text: string) => boolean;
/** "5 steps, 4 with a diagram, 1 with no outcome" ("1 step"). */
export declare const tutorialCaption: (steps: number, withDiagram: number, noOutcome: number) => string;
export declare function computeTutorial(tutorialsIn: readonly TutorialInput[], stepsIn: readonly TutorialStepInput[]): TutorialResult;
