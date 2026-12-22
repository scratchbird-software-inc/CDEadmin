/**
 * csf.profile@1 (catalogue C105): the levels, the rows, the gap words, the counts and the checks of one current and target profile, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option csf_levels (the state names from lowest to highest, separated by semicolons) and the outcomes (objects with x_csf: kind, outcome, function,
 * category, current, target, evidence, action, note). The profile records what was written: it never certifies anything, scores or rates maturity, says that a profile is complete, or supplies or checks the
 * outcome catalogue of any framework. The only derived values are the gap word of each row and the caption "n outcomes: b below target, a at target, o above target (u unset)". The rules are in standard/codex/CSF-RULES.md.
 */
export declare const CSF_KIND = "outcome";
export interface CsfInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly outcome?: unknown;
    readonly function?: unknown;
    readonly category?: unknown;
    readonly current?: unknown;
    readonly target?: unknown;
    readonly evidence?: unknown;
    readonly action?: unknown;
    readonly note?: unknown;
}
export type CsfCode = 'DDN-CSF-PROFILE' | 'DDN-CSF-LEVELS' | 'DDN-CSF-STATE' | 'DDN-CSF-KIND' | 'DDN-CSF-EVIDENCE' | 'DDN-CSF-ACTION' | 'DDN-CSF-DUPLICATE' | 'DDN-CSF-EMPTY';
/** `incomplete` marks something that is only missing (the profile name, the levels, a state): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface CsfIssue {
    readonly code: CsfCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export type CsfGap = 'below target' | 'at target' | 'above target' | '';
export interface CsfRow {
    readonly key: string;
    readonly title: string;
    readonly outcome: string;
    readonly function: string;
    readonly category: string;
    readonly note: string;
    readonly evidence: string;
    readonly action: string;
    /** The state text as written ('' when none). */
    readonly current: string;
    readonly target: string;
    /** The position of the state in the levels from 0, or -1 when it is missing or not one of the levels. */
    readonly currentLevel: number;
    readonly targetLevel: number;
    readonly gap: CsfGap;
    /** The heading row above this row: 'function' (the function text), 'no-function' (the fixed words No function written, for an outcome with no function after one that has one) or 'none'. */
    readonly heading: 'none' | 'function' | 'no-function';
}
export interface CsfResult {
    readonly levels: readonly string[];
    readonly rows: readonly CsfRow[];
    readonly below: number;
    readonly at: number;
    readonly above: number;
    readonly unset: number;
    readonly issues: readonly CsfIssue[];
}
/** Two texts are the same when they are equal ignoring capital letters, spaces at both ends and repeated spaces. */
export declare const csfSame: (text: string) => string;
/** The level names: split at every semicolon, each trimmed, empty names dropped. */
export declare function csfLevels(value: unknown): string[];
export declare function computeCsf(inputs: readonly CsfInput[], profile: unknown, levelsText: unknown): CsfResult;
/** "12 outcomes: 5 below target, 4 at target, 2 above target (1 unset)": zero counts are left out ("1 outcome"). */
export declare function csfCaption(result: CsfResult): string;
