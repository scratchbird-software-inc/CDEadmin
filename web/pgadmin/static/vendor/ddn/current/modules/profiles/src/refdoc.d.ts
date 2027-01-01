/**
 * doc.reference@1 (catalogue C125): the sections, the entries, the selection and the checks of one reference sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote or pasted: sections (containers, in the order written), entries (objects inside a section: a name, a type word, a definition and the optional default, constraint and since),
 * and two view options: `include` (the names of the entries to show, separated by `;`) and `order` (`authored` or `alphabetical`).
 * Nothing is read from a schema, a program or a database; the only derived values are counts (entries for each section, entries with no definition, entries that repeat a name of their section) and the selection.
 * Nothing says that an entry is right, complete or current. The rules are in standard/codex/DOC-REFERENCE-RULES.md.
 */
export declare const REFDOC_ORDERS: readonly ["authored", "alphabetical"];
/** The most entries one view reads; the entries after that (in the order written, section by section) are listed under the picture and not drawn. */
export declare const REFDOC_LIMIT = 120;
export interface RefdocSectionInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface RefdocEntryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly type?: unknown;
    readonly definition?: unknown;
    readonly default?: unknown;
    readonly constraint?: unknown;
    readonly since?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface RefdocOptions {
    readonly include?: unknown;
    readonly order?: unknown;
}
export type RefdocCode = 'SBN-REFDOC-SECTION' | 'SBN-REFDOC-KIND' | 'SBN-REFDOC-ENTRY' | 'SBN-REFDOC-DEFINITION' | 'SBN-REFDOC-DUPLICATE' | 'SBN-REFDOC-OPTION' | 'SBN-REFDOC-OUTSIDE' | 'SBN-REFDOC-LIMIT' | 'SBN-REFDOC-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface RefdocIssue {
    readonly code: RefdocCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
/** An entry as drawn: every field as written (a missing one is ''); `duplicate` when an earlier entry of the same section has the same name. */
export interface RefdocEntry {
    readonly key: string;
    readonly name: string;
    readonly type: string;
    readonly definition: string;
    readonly default: string;
    readonly constraint: string;
    readonly since: string;
    readonly note: string;
    readonly duplicate: boolean;
}
export interface RefdocSection {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    /** The entries drawn, in the order of the view (selected ones only, authored or alphabetical order). */
    readonly entries: readonly RefdocEntry[];
    /** The entries read in the section (the selection does not change it); the shown ones with no definition; the shown ones that repeat a name. */
    readonly total: number;
    readonly noDefinition: number;
    readonly duplicates: number;
}
export interface RefdocResult {
    readonly sections: readonly RefdocSection[];
    /** The entries read (m) and the entries drawn (n); `selected` when the include option names entries; the order in use. */
    readonly read: number;
    readonly shown: number;
    readonly selected: boolean;
    readonly order: 'authored' | 'alphabetical';
    readonly noDefinition: number;
    readonly duplicates: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly RefdocIssue[];
}
export declare const refdocFold: (t: string) => string;
/** "3 sections, 11 entries, order authored"; with a selection "3 sections, 4 of 11 entries selected, order alphabetical". */
export declare const refdocCaption: (sections: number, shown: number, read: number, selected: boolean, order: string) => string;
export declare function computeRefdoc(sectionsIn: readonly RefdocSectionInput[], entriesIn: readonly RefdocEntryInput[], options?: RefdocOptions): RefdocResult;
