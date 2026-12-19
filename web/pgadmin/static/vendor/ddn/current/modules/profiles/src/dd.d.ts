/**
 * dd.diamond@1 (catalogue C023): the columns, the numbers, the counts and the checks of one Double Diamond record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: phases (containers with x_dd kind phase and a phase word), records (objects with x_dd kind research, problem, concept or evidence,
 * and an optional round, source and note) held by a phase, and arrows (sysml.trace connectors written from the earlier record to the record it led to, with an optional x_dd.why).
 * The four phases are always drawn in the fixed order discover, define, develop, deliver. The only derived values are the caption counts and the arrow numbers (the order written).
 * Nothing here says that a phase is ready or finished, and no order is enforced: an arrow may go forward, skip a phase or go back (iteration). The rules are in standard/codex/DD-RULES.md.
 */
export declare const DD_PHASES: readonly ["discover", "define", "develop", "deliver"];
export type DdPhase = typeof DD_PHASES[number];
export declare const DD_KINDS: readonly ["research", "problem", "concept", "evidence"];
export type DdKind = typeof DD_KINDS[number];
export interface DdPhaseInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly phase?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface DdRecordInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly round?: unknown;
    readonly source?: unknown;
    readonly note?: unknown;
}
export interface DdLinkInput {
    readonly key?: string;
    readonly from: string;
    readonly to: string;
    readonly why?: unknown;
}
export type DdCode = 'DDN-DD-PHASE' | 'DDN-DD-KIND' | 'DDN-DD-SELF' | 'DDN-DD-DUPLICATE' | 'DDN-DD-WHY' | 'DDN-DD-EVIDENCE' | 'DDN-DD-ORPHAN';
/** `incomplete` marks something that is only missing (a kind, a why text): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface DdIssue {
    readonly code: DdCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface DdColumn {
    /** The phase of a fixed column (index 0 to 3), or undefined for an extra column. */
    readonly phase: DdPhase | undefined;
    /** The key of the container drawn here, or undefined for a phase that was not written and for the "no phase" column. */
    readonly key: string | undefined;
    /** The title and the note of the container as written (empty when none). */
    readonly title: string;
    readonly note: string;
    /** `fixed`: one of the four; `unknown`: a phase word that is not one of the four; `repeat`: a phase written a second time; `loose`: records in no phase. */
    readonly role: 'fixed' | 'unknown' | 'repeat' | 'loose';
    /** True when the author wrote the phase (always true for an extra column). */
    readonly written: boolean;
    /** The records in this column, in the order written. */
    readonly records: readonly string[];
}
export interface DdRecord {
    readonly key: string;
    readonly title: string;
    /** The kind as written ('' when none). */
    readonly kind: string;
    readonly round: string;
    readonly source: string;
    readonly note: string;
    /** The index of the column that holds it in `columns`. */
    readonly column: number;
    /** The position in the order written, from 0. */
    readonly index: number;
}
export interface DdLink {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly why: string;
    /** From 1, in the order written; a repeated arrow takes no number. */
    readonly number: number;
}
export interface DdResult {
    /** The four fixed columns in the fixed order, then the extra columns in the order written. */
    readonly columns: readonly DdColumn[];
    /** In the order written. */
    readonly records: readonly DdRecord[];
    readonly links: readonly DdLink[];
    /** The number of different non-empty round texts as written. */
    readonly rounds: number;
    readonly issues: readonly DdIssue[];
}
/** "7 records, 8 arrows, 2 rounds" ("1 record", "1 arrow", "1 round" when the number is 1). */
export declare const ddCaption: (records: number, arrows: number, rounds: number) => string;
/** The phase word with a capital letter, as drawn when the author wrote no title for it. */
export declare const ddPhaseName: (phase: DdPhase) => string;
/** The kind word with a capital letter, as drawn on a card. */
export declare const ddKindName: (kind: string) => string;
export declare function computeDd(phases: readonly DdPhaseInput[], inputs: readonly DdRecordInput[], links: readonly DdLinkInput[]): DdResult;
