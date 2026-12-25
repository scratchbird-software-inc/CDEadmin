export declare const TERM_STATUSES: readonly ["draft", "approved", "deprecated"];
/** The four groups of links in the order drawn: the three lists of other terms, then the one replacement. */
export declare const TERM_GROUPS: readonly ["broader", "narrower", "related", "replaced by"];
export interface TermInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly aliases?: unknown;
    readonly definition?: unknown;
    readonly scope?: unknown;
    readonly status?: unknown;
    readonly broader?: unknown;
    readonly narrower?: unknown;
    readonly related?: unknown;
    readonly replaced_by?: unknown;
    readonly source?: unknown;
    readonly note?: unknown;
}
export type TermCode = 'DDN-TERM-RECORD' | 'DDN-TERM-KIND' | 'DDN-TERM-STATUS' | 'DDN-TERM-LINK' | 'DDN-TERM-SELF' | 'DDN-TERM-BROADER' | 'DDN-TERM-DEPRECATED' | 'DDN-TERM-DEFINITION' | 'DDN-TERM-DUPLICATE' | 'DDN-TERM-ALIAS' | 'DDN-TERM-EMPTY';
/** `incomplete` marks something that is only missing (the glossary name, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface TermIssue {
    readonly code: TermCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
/** A link as written: `group` is one of TERM_GROUPS, `text` the text as written, `at` the index into `terms` of the match or -1. */
export interface TermLink {
    readonly group: string;
    readonly text: string;
    readonly at: number;
}
export interface Term {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly aliases: readonly string[];
    readonly definition: string;
    readonly scope: string;
    readonly status: string;
    readonly known: boolean;
    readonly links: readonly TermLink[];
    readonly source: string;
    readonly note: string;
}
/** One line of the outline: the index into `terms`, the depth (0 for a root) and whether it repeats a term above it (a cycle, not followed further). */
export interface TermRow {
    readonly at: number;
    readonly depth: number;
    readonly repeat: boolean;
}
export interface TermResult {
    readonly record: string;
    readonly terms: readonly Term[];
    readonly others: readonly {
        readonly key: string;
        readonly title: string;
        readonly kind: string;
    }[];
    readonly outline: readonly TermRow[];
    readonly counts: Readonly<Record<string, number>>;
    readonly links: number;
    readonly unmatched: number;
    readonly problems: readonly TermIssue[];
}
export declare function computeTerm(inputs: readonly TermInput[], options: {
    readonly record?: unknown;
}): TermResult;
/** "10 terms: draft 3, approved 5, deprecated 2; 14 links, 2 unmatched": the singular words for one; one count for each status in the order draft, approved, deprecated (zero counts left out; no colon when none is left); the links and the unmatched count are always written. */
export declare function termCaption(r: TermResult): string;
