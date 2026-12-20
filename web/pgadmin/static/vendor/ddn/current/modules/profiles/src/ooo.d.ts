/**
 * ooo.record@1 (catalogue C036): the stages, the links, the counts and the checks of one 1-2-4-All record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a prompt and a minutes text (view options), stages (containers with x_ooo kind stage and a stage word), entries (objects with an optional
 * x_ooo who and note) held by a stage, and links (sysml.trace connectors written from the earlier entry to the later entry it fed). The four stages are always drawn in the fixed order
 * solo, pairs, fours, all. The record is the RESULT of one session drawn as a static diagram: nothing here runs a session, ranks an idea, measures participation or says that a stage was
 * completed. The only derived values are the caption counts and the link numbers (the order written). The rules are in standard/codex/OOO-RULES.md.
 */
export declare const OOO_STAGES: readonly ["solo", "pairs", "fours", "all"];
export type OooStage = typeof OOO_STAGES[number];
export declare const OOO_KIND = "stage";
export interface OooStageInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly stage?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface OooEntryInput {
    readonly key: string;
    readonly title: string;
    readonly who?: unknown;
    readonly note?: unknown;
}
export interface OooLinkInput {
    readonly key?: string;
    readonly from: string;
    readonly to: string;
}
export type OooCode = 'DDN-OOO-PROMPT' | 'DDN-OOO-STAGE' | 'DDN-OOO-KIND' | 'DDN-OOO-LINK' | 'DDN-OOO-SELF' | 'DDN-OOO-DUPLICATE' | 'DDN-OOO-ORPHAN' | 'DDN-OOO-EMPTY';
/** `incomplete` marks something that is only missing (the prompt, a stage word): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface OooIssue {
    readonly code: OooCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface OooColumn {
    /** The stage of a fixed column (index 0 to 3), the word of a stage written a second time, or undefined for an unknown word, a missing word and the "no stage" column. */
    readonly stage: OooStage | undefined;
    /** The key of the container drawn here, or undefined for a stage that was not written and for the "no stage" column. */
    readonly key: string | undefined;
    /** The title and the note of the container as written (empty when none). */
    readonly title: string;
    readonly note: string;
    /** `fixed`: one of the four; `unknown`: a stage word that is not one of the four, or none; `repeat`: a stage written a second time; `loose`: entries in no stage. */
    readonly role: 'fixed' | 'unknown' | 'repeat' | 'loose';
    /** True when the author wrote the stage (always true for an extra column). */
    readonly written: boolean;
    /** The entries in this column, in the order written. */
    readonly entries: readonly string[];
}
export interface OooEntry {
    readonly key: string;
    readonly title: string;
    readonly who: string;
    readonly note: string;
    /** The index of the column that holds it in `columns`. */
    readonly column: number;
    /** The rank of its stage word (0 solo to 3 all), or undefined when the entry is in no stage or in a stage with an unknown word. */
    readonly rank: number | undefined;
    /** The position in the order written, from 0. */
    readonly index: number;
}
export interface OooLink {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    /** From 1, in the order written; a repeated link takes no number and a link from an entry to itself is not kept. */
    readonly number: number;
}
export interface OooResult {
    /** The four fixed columns in the fixed order, then the extra columns in the order written. */
    readonly columns: readonly OooColumn[];
    /** In the order written. */
    readonly entries: readonly OooEntry[];
    readonly links: readonly OooLink[];
    readonly issues: readonly OooIssue[];
}
/** The stage word with a capital letter, as drawn when the author wrote no title for it. */
export declare const oooStageName: (stage: OooStage) => string;
/** `known` holds the keys of every element of the view (entries, stages and notes), so that a link to something that is not an entry can be told from a link to nothing. */
export declare function computeOoo(stages: readonly OooStageInput[], inputs: readonly OooEntryInput[], links: readonly OooLinkInput[], prompt: unknown, known?: ReadonlySet<string>): OooResult;
/** "3 solo notes, 2 pairs, 1 fours, 1 shared (2 links)": the counts of the entries of each stage word and of the links ("1 link" when the number is 1). */
export declare function oooCaption(result: OooResult): string;
