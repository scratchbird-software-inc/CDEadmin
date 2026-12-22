/**
 * cte.map@1 (catalogue C107): the controls, the evidence items, the mappings, the counts and the checks of one control-to-evidence map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option cte_map and the objects with x_cte (kind, id, version, scope, owner, review, date, source, note) and the mappings (sysml.trace connectors
 * written from a control to the evidence item that is offered for it, with an optional x_cte.coverage text). The map only writes down what was written: it never certifies compliance, never says that evidence is
 * sufficient, never treats one mapping as proof that two controls or frameworks are equivalent and never evaluates the evidence. The only derived values are the mapping numbers and the caption. The rules are in
 * standard/codex/CTE-RULES.md.
 */
export declare const CTE_REVIEWS: readonly ["draft", "in review", "reviewed", "rejected"];
export interface CteInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly version?: unknown;
    readonly scope?: unknown;
    readonly owner?: unknown;
    readonly review?: unknown;
    readonly date?: unknown;
    readonly source?: unknown;
    readonly note?: unknown;
}
export interface CteLinkInput {
    readonly key?: string;
    readonly from: string;
    readonly to: string;
    readonly coverage?: unknown;
}
export type CteCode = 'DDN-CTE-MAP' | 'DDN-CTE-KIND' | 'DDN-CTE-REVIEW' | 'DDN-CTE-LINK' | 'DDN-CTE-UNMAPPED' | 'DDN-CTE-UNUSED' | 'DDN-CTE-REVIEWED' | 'DDN-CTE-DUPLICATE' | 'DDN-CTE-EMPTY';
/** `incomplete` marks something that is only missing (the map name): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface CteIssue {
    readonly code: CteCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface CteItem {
    readonly key: string;
    readonly title: string;
    readonly id: string;
    readonly version: string;
    readonly owner: string;
    readonly note: string;
}
export interface CteControl extends CteItem {
    readonly scope: string; /** The review word as written ('' when none); `known` says whether it is one of the four words. */
    readonly review: string;
    readonly known: boolean;
}
export interface CteEvidence extends CteItem {
    readonly date: string;
    readonly source: string;
}
export interface CteLink {
    readonly key: string;
    readonly from: string;
    readonly to: string; /** From 1, in the order written. */
    readonly number: number;
    readonly coverage: string;
}
export interface CteResult {
    readonly controls: readonly CteControl[];
    readonly evidence: readonly CteEvidence[];
    readonly links: readonly CteLink[];
    readonly counts: Readonly<Record<(typeof CTE_REVIEWS)[number], number>>;
    readonly issues: readonly CteIssue[];
}
/** Two texts are the same when they are equal ignoring capital letters, spaces at both ends and repeated spaces. */
export declare const cteSame: (text: string) => string;
/** The short name of a card in the numbered list: its id when one is written, else its title. */
export declare const cteName: (item: {
    readonly id: string;
    readonly title: string;
}) => string;
/** `known` holds the keys of every element of the view, so that a mapping to a note can be told from a mapping to nothing. */
export declare function computeCte(inputs: readonly CteInput[], links: readonly CteLinkInput[], map: unknown, known?: ReadonlySet<string>): CteResult;
/** "6 controls, 7 evidence items, 9 mappings; 1 reviewed, 2 in review, 2 draft, 1 rejected": zero review counts are left out and the review part when no control has a review word; "1 control", "1 evidence item", "1 mapping". */
export declare function cteCaption(result: CteResult): string;
