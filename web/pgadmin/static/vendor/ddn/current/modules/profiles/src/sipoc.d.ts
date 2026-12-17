/**
 * sipoc.table@1 (catalogue C078): the placing, the checks and the figures of a SIPOC table, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: five columns (a container each, with x_sipoc.column), the entries written inside them
 * (objects, each with an optional x_sipoc.note) and optional links between entries. Nothing is inferred. The rules are in
 * standard/codex/SIPOC-RULES.md.
 */
export type SipocColumn = 'supplier' | 'input' | 'process' | 'output' | 'customer';
/** The five columns, left to right. */
export declare const SIPOC_COLUMNS: readonly SipocColumn[];
/** A process is kept high level: fewer than this many steps, or more than SIPOC_MAX_STEPS, gives a warning. */
export declare const SIPOC_MIN_STEPS = 3;
export declare const SIPOC_MAX_STEPS = 8;
export interface SipocContainerInput {
    readonly key: string;
    readonly title: string;
    readonly column?: unknown;
    readonly members: readonly string[];
}
export interface SipocEntryInput {
    readonly key: string;
    readonly title: string;
    readonly note?: unknown;
}
export interface SipocLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
}
/** `incomplete` marks something that is only missing (a column name): a warning while the file is a draft, an error in a review. */
export interface SipocIssue {
    readonly code: 'DDN-SIPOC-COLUMN' | 'DDN-SIPOC-EMPTY' | 'DDN-SIPOC-STEPS' | 'DDN-SIPOC-LINK';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface SipocEntry {
    readonly key: string;
    readonly title: string; /** The note as written (trimmed), or '' when none. */
    readonly note: string;
}
export interface SipocColumnResult {
    readonly column: SipocColumn; /** The entries in the order written (the entries of every container that names this column, in the order those containers are written). */
    readonly entries: readonly SipocEntry[];
}
export interface SipocLink {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly fromColumn: SipocColumn;
    readonly toColumn: SipocColumn;
}
export interface SipocResult {
    /** Always five, in the fixed order. */
    readonly columns: readonly SipocColumnResult[];
    /** Entries that are in no column, in the order written: they are listed under the table. */
    readonly unplaced: readonly SipocEntry[];
    /** The links that join adjacent columns (the only ones drawn). */
    readonly links: readonly SipocLink[];
    readonly issues: readonly SipocIssue[];
}
export declare function computeSipoc(containers: readonly SipocContainerInput[], entries: readonly SipocEntryInput[], links: readonly SipocLinkInput[]): SipocResult;
