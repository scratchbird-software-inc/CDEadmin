/**
 * dod.sheet@1 (catalogue C045): the columns, the counts and the checks of one Definition of Done sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: entries (objects with x_dod kind, note, checked and source), links (assoc connectors written from an
 * evidence item or a scope item to a criterion) and the view options version and increment. The only derived values are the number of entries in each
 * column and the caption "s scope items, c criteria (k checked), e evidence". Nothing is computed from version or increment (they are text shown as
 * written), a checked mark is the author's own claim and is never treated as verified, and nothing here decides that an increment is done: there is no
 * percentage, no pass or fail and no done flag. The rules are in standard/codex/DOD-RULES.md.
 */
export type DodKind = 'scope' | 'criterion' | 'evidence';
export declare const DOD_KINDS: readonly DodKind[];
export type DodChecked = 'yes' | 'no';
export declare const DOD_CHECKED: readonly DodChecked[];
export interface DodEntryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly checked?: unknown;
    readonly source?: unknown;
}
export interface DodLinkInput {
    readonly from: string;
    readonly to: string;
}
/** `incomplete` marks something that is only missing (a kind, the version): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface DodIssue {
    readonly code: 'DDN-DOD-VERSION' | 'DDN-DOD-KIND' | 'DDN-DOD-CHECKED' | 'DDN-DOD-LINK' | 'DDN-DOD-EVIDENCE' | 'DDN-DOD-CRITERIA';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface DodEntry {
    readonly key: string;
    readonly title: string;
    /** The written kind; '' when it is missing or not one of the three (such an entry is drawn in the column "Unsorted"). */
    readonly kind: DodKind | '';
    readonly note: string;
    /** The written claim on a criterion: `yes` or `no`; '' for no claim, for any other word and for any other kind. */
    readonly checked: DodChecked | '';
    /** As written, read on an evidence item only; '' otherwise. */
    readonly source: string;
}
export interface DodColumn {
    /** The kind the column holds; '' for the column "Unsorted". */
    readonly kind: DodKind | '';
    readonly heading: string;
    readonly entries: readonly DodEntry[];
}
export interface DodResult {
    readonly version: string;
    readonly increment: string;
    /** In the order written. */
    readonly entries: readonly DodEntry[];
    /** Scope, Criteria, Evidence (always, in that order), then Unsorted only when it holds an entry. */
    readonly columns: readonly DodColumn[];
    readonly scope: number;
    readonly criteria: number;
    /** The criteria whose written checked is yes. */
    readonly checked: number;
    readonly evidence: number;
    readonly issues: readonly DodIssue[];
}
export declare const DOD_HEADINGS: Readonly<Record<DodKind | 'unsorted', string>>;
/** The two pairs of kinds a link may join, written from the first to the second. */
export declare const DOD_LINKS: readonly (readonly [DodKind, DodKind])[];
/** "1 entry", "3 entries". */
export declare const dodCount: (n: number) => string;
/** "4 scope items, 5 criteria (3 checked), 4 evidence" ("1 scope item", "1 criterion" when the number is 1). */
export declare const dodCaption: (scope: number, criteria: number, checked: number, evidence: number) => string;
export declare function computeDod(inputs: readonly DodEntryInput[], links: readonly DodLinkInput[], version: unknown, increment: unknown): DodResult;
