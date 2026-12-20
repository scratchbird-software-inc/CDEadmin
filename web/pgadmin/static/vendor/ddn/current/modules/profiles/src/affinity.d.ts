/**
 * affinity.record@1 (catalogue C031): the blocks, the numbers, the counts and the checks of one affinity grouping record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: groups (containers, optionally with x_affinity.kind group and a note) holding notes (objects, optionally with x_affinity.kind note, also,
 * pin and contributor). The record is the grouping the author formed, drawn as a static diagram; nothing here runs a session, counts a pin as a vote, claims consensus, ranks or moves a note.
 * Every note keeps its original number (its position among all the notes in the order written). The derived values are only the count line of each group ("n notes", "+m also") and the
 * caption "g groups, n notes, p pins". The rules are in standard/codex/AFFINITY-RULES.md.
 */
export declare const AFFINITY_NOTE_KIND = "note";
export declare const AFFINITY_GROUP_KIND = "group";
/** The most group blocks in one row. */
export declare const AFFINITY_PER_ROW = 4;
/** The heading of the block that holds the notes written outside every group. */
export declare const AFFINITY_UNGROUPED = "Ungrouped";
export interface AffinityGroupInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface AffinityNoteInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly also?: unknown;
    readonly pin?: unknown;
    readonly contributor?: unknown;
    readonly members?: readonly string[];
}
export type AffinityCode = 'DDN-AFFINITY-KIND' | 'DDN-AFFINITY-ALSO' | 'DDN-AFFINITY-NEST' | 'DDN-AFFINITY-DUPLICATE' | 'DDN-AFFINITY-EMPTY' | 'DDN-AFFINITY-UNGROUPED';
/** `incomplete` marks something that is only missing (a note with no group): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface AffinityIssue {
    readonly code: AffinityCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface AffinityNote {
    readonly key: string;
    /** The original number: the position, counting from 1, among all the notes of the view in the order written. */
    readonly number: number;
    /** The note as written (the element title, trimmed). */
    readonly text: string;
    readonly contributor: string;
    /** The pin reason as written ("" when the note has no pin). */
    readonly pin: string;
    /** The names of the other groups the note is annotated with, as written, trimmed, a name once (ignoring case), in the order written. */
    readonly also: readonly string[];
}
export interface AffinityBlock {
    /** The key of the group element; undefined for the Ungrouped block. */
    readonly key: string | undefined;
    /** The heading as written; "Ungrouped" for the block of notes outside every group. */
    readonly heading: string;
    readonly source: 'group' | 'ungrouped';
    /** The remark about the group as written ("" when none). */
    readonly remark: string;
    /** The notes in the order written (a note nested in a note follows its holder). */
    readonly notes: readonly AffinityNote[];
    /** How many notes elsewhere name this group in also (0 for the Ungrouped block). */
    readonly alsoCount: number;
}
export interface AffinityResult {
    /** The groups in the order written, then the Ungrouped block when it holds a note. */
    readonly blocks: readonly AffinityBlock[];
    readonly groups: number;
    readonly notes: number;
    readonly pins: number;
    readonly issues: readonly AffinityIssue[];
}
/** "3 groups, 7 notes, 2 pins" ("1 group", "1 note", "1 pin" when the number is 1). */
export declare const affinityCaption: (groups: number, notes: number, pins: number) => string;
/** "4 notes" or "4 notes (+2 also)": the count line of a block. */
export declare const affinityCount: (notes: number, also: number) => string;
/** The names of an also text: split at commas, trimmed, empty names dropped, a name once (ignoring case). */
export declare function affinityNames(value: unknown): string[];
export declare function computeAffinity(groupsIn: readonly AffinityGroupInput[], notesIn: readonly AffinityNoteInput[]): AffinityResult;
