/**
 * ost.tree@1 (catalogue C024): the kinds, the checks, the tree and the counts of one opportunity solution tree, shared by the verifier and the renderer. Everything comes from what
 * the author wrote: nodes (objects with x_ost kind, note, owner, source, evidence, status and result) and links (assoc connectors, written from the parent to the child: outcome to
 * opportunity, opportunity to opportunity, opportunity to solution, solution to assumption, assumption to test). The only derived values are the counts of the caption. Nothing
 * here scores, ranks or prioritises an opportunity, nothing treats an opportunity as a validated customer fact merely because it is drawn, and no test result is judged: a
 * result is text the author wrote and is shown as written. The rules are in standard/codex/OST-RULES.md.
 */
export type OstKind = 'outcome' | 'opportunity' | 'solution' | 'assumption' | 'test';
export declare const OST_KINDS: readonly OstKind[];
/** The kinds a parent may have, for each kind (the outcome has none). An opportunity may hang under the outcome or under another opportunity (a sub-opportunity). */
export declare const OST_PARENT_KINDS: Readonly<Record<OstKind, readonly OstKind[]>>;
export declare const OST_EVIDENCE: readonly string[];
export declare const OST_STATUS: readonly string[];
export interface OstNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly owner?: unknown;
    readonly source?: unknown;
    readonly evidence?: unknown;
    readonly status?: unknown;
    readonly result?: unknown;
}
export interface OstLinkInput {
    readonly from: string;
    readonly to: string;
}
export type OstCode = 'DDN-OST-KIND' | 'DDN-OST-OUTCOME' | 'DDN-OST-PARENT' | 'DDN-OST-CYCLE' | 'DDN-OST-EVIDENCE' | 'DDN-OST-SOURCE' | 'DDN-OST-STATUS' | 'DDN-OST-UNTESTED' | 'DDN-OST-ORPHAN';
/** `incomplete` marks something that is only missing (a kind, the one outcome): a warning while the file is a draft, an error in a review. `error` marks a wrong value or shape: always an error. */
export interface OstIssue {
    readonly code: OstCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface OstNode {
    readonly key: string;
    readonly title: string;
    /** The written kind when it is one of the five; '' when it is missing or unknown (the node is then drawn plain, with no kind name). */
    readonly kind: OstKind | '';
    readonly owner: string;
    readonly note: string;
    readonly source: string;
    /** The evidence word as written ('' when absent). */
    readonly evidence: string;
    /** The mark drawn on an opportunity: the evidence word when it is customer or inferred, '' otherwise. */
    readonly mark: 'customer' | 'inferred' | '';
    readonly status: string;
    readonly result: string;
    /** The tree parent: the first linked node of an allowed kind that does not close a circle; undefined for a root. */
    readonly parent: string | undefined;
    /** The distinct nodes this one is linked from, in the order the links are written. */
    readonly parents: readonly string[];
    /** The distinct nodes this one is linked to, in the order the links are written. */
    readonly children: readonly string[];
    /** Row of the tree (0 for a root, the row of the tree parent plus one otherwise). */
    readonly depth: number;
}
export interface OstResult {
    /** In the order written. */
    readonly nodes: readonly OstNode[];
    readonly opportunities: number;
    readonly solutions: number;
    readonly assumptions: number;
    readonly tests: number;
    /** Tests whose status is done. */
    readonly done: number;
    readonly issues: readonly OstIssue[];
}
/** "3 opportunities, 4 solutions, 4 assumptions, 5 tests (2 done)" ("1 opportunity", "1 solution", "1 assumption", "1 test" when the number is 1). */
export declare const ostCaption: (o: number, s: number, a: number, t: number, d: number) => string;
export declare const ostKindName: (kind: OstKind) => string;
export declare const ostOwnerText: (owner: string) => string;
export declare const ostSourceText: (source: string) => string;
export declare const ostEvidenceText: (evidence: string) => string;
export declare const ostStatusText: (status: string) => string;
export declare const ostResultText: (result: string) => string;
export declare function computeOst(inputs: readonly OstNodeInput[], links: readonly OstLinkInput[]): OstResult;
