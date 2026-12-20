/**
 * qplan.sheet@1 (catalogue C071): the steps, the controls, the links and the checks of one quality plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option plan (the name and revision), steps (objects with x_qplan: kind, number, owner, note and the four lists characteristics, methods, criteria and
 * evidence, each a text of items separated by semicolons and aligned by position) and links (sysml.trace connectors written from the earlier step to the later step it feeds). The plan records what was
 * written: it never certifies anything, runs or schedules inspection, or says that a criterion was met. The only derived values are the two counts of the caption and the automatic step numbers.
 * The rules are in standard/codex/QPLAN-RULES.md.
 */
export declare const QPLAN_KIND = "step";
export interface QplanStepInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly number?: unknown;
    readonly owner?: unknown;
    readonly note?: unknown;
    readonly characteristics?: unknown;
    readonly methods?: unknown;
    readonly criteria?: unknown;
    readonly evidence?: unknown;
}
export interface QplanLinkInput {
    readonly key?: string;
    readonly from: string;
    readonly to: string;
}
export type QplanCode = 'DDN-QPLAN-PLAN' | 'DDN-QPLAN-KIND' | 'DDN-QPLAN-LISTS' | 'DDN-QPLAN-CRITERION' | 'DDN-QPLAN-METHOD' | 'DDN-QPLAN-OWNER' | 'DDN-QPLAN-LINK' | 'DDN-QPLAN-DUPLICATE' | 'DDN-QPLAN-EMPTY';
/** `incomplete` marks something that is only missing (the plan name): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface QplanIssue {
    readonly code: QplanCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface QplanRow {
    readonly characteristic: string;
    readonly method: string;
    readonly criterion: string;
    readonly evidence: string;
}
export interface QplanStep {
    readonly key: string;
    readonly title: string;
    /** The number as written (a number is its digits), or the position in the order written, from 1. */
    readonly number: string;
    readonly owner: string;
    readonly note: string;
    /** One row for each position of the longest of the four lists (none when all four are empty). */
    readonly rows: readonly QplanRow[];
    /** The number of non-empty characteristics items. */
    readonly controls: number;
}
export interface QplanLink {
    readonly key: string;
    readonly from: string;
    readonly to: string; /** From 1, in the order written; a repeated link takes no number. */
    readonly number: number;
}
export interface QplanResult {
    readonly steps: readonly QplanStep[];
    readonly links: readonly QplanLink[];
    readonly controls: number;
    readonly issues: readonly QplanIssue[];
}
/** A list text split at every semicolon, each item trimmed; empty items at the end are dropped, empty items in the middle are kept. */
export declare function qplanItems(value: unknown): string[];
export declare function computeQplan(inputs: readonly QplanStepInput[], links: readonly QplanLinkInput[], plan: unknown, known?: ReadonlySet<string>): QplanResult;
/** "5 steps, 9 controls" ("1 step", "1 control"). */
export declare const qplanCaption: (result: QplanResult) => string;
