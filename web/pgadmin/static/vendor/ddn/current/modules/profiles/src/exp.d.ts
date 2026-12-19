/**
 * exp.record@1 (catalogue C028): the kinds, the checks, the trees and the counts of one experiment record, shared by the verifier and the renderer. Everything comes from what the author
 * wrote: nodes (objects with x_exp kind, note, owner, decision, reason, status, method, date and source) and links (assoc connectors, written from the parent to the child: hypothesis to
 * experiment, experiment to criterion, experiment to observation). The only derived values are the counts of the caption. Nothing here decides a hypothesis, computes whether a criterion was
 * met, claims scientific validity or causal proof, or invents an outcome: the decision, the reason, the dates and the observations are text the author wrote and are shown as written.
 * The rules are in standard/codex/EXP-RULES.md.
 */
export type ExpKind = 'hypothesis' | 'experiment' | 'criterion' | 'observation';
export declare const EXP_KINDS: readonly ExpKind[];
/** The kind a parent must have, for each kind (a hypothesis has none: it is the root of a tree). */
export declare const EXP_PARENT_KINDS: Readonly<Record<ExpKind, readonly ExpKind[]>>;
export declare const EXP_DECISIONS: readonly string[];
export declare const EXP_STATUS: readonly string[];
export interface ExpNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly owner?: unknown;
    readonly decision?: unknown;
    readonly reason?: unknown;
    readonly status?: unknown;
    readonly method?: unknown;
    readonly date?: unknown;
    readonly source?: unknown;
}
export interface ExpLinkInput {
    readonly from: string;
    readonly to: string;
}
export type ExpCode = 'DDN-EXP-KIND' | 'DDN-EXP-PARENT' | 'DDN-EXP-CYCLE' | 'DDN-EXP-DECISION' | 'DDN-EXP-STATUS' | 'DDN-EXP-OBSERVATION' | 'DDN-EXP-CRITERION' | 'DDN-EXP-REASON' | 'DDN-EXP-EMPTY' | 'DDN-EXP-ORPHAN';
/** `incomplete` marks something that is only missing (a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value or shape: always an error. */
export interface ExpIssue {
    readonly code: ExpCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface ExpNode {
    readonly key: string;
    readonly title: string;
    /** The written kind when it is one of the four; '' when it is missing or unknown (the node is then drawn plain, with no kind name). */
    readonly kind: ExpKind | '';
    readonly owner: string;
    readonly note: string;
    readonly decision: string;
    readonly reason: string;
    readonly status: string;
    readonly method: string;
    readonly date: string;
    readonly source: string;
    /** The tree parent: the first linked node of the allowed kind that does not close a circle; undefined for a root. */
    readonly parent: string | undefined;
    /** The distinct nodes this one is linked from, in the order the links are written. */
    readonly parents: readonly string[];
    /** The distinct nodes this one is linked to, in the order the links are written. */
    readonly children: readonly string[];
    /** Row of the tree (0 for a root, the row of the tree parent plus one otherwise). */
    readonly depth: number;
}
export interface ExpResult {
    /** In the order written. */
    readonly nodes: readonly ExpNode[];
    readonly hypotheses: number;
    readonly experiments: number;
    readonly criteria: number;
    readonly observations: number;
    readonly issues: readonly ExpIssue[];
}
/** "2 hypotheses, 3 experiments, 4 criteria, 5 observations" ("1 hypothesis", "1 experiment", "1 criterion", "1 observation" when the number is 1). */
export declare const expCaption: (h: number, e: number, c: number, o: number) => string;
export declare const expKindName: (kind: ExpKind) => string;
export declare const expOwnerText: (owner: string) => string;
export declare const expMethodText: (method: string) => string;
export declare const expStatusText: (status: string) => string;
export declare const expDateText: (date: string) => string;
export declare const expSourceText: (source: string) => string;
export declare const expReasonText: (reason: string) => string;
export declare const expDecisionText: (decision: string) => string;
export declare function computeExp(inputs: readonly ExpNodeInput[], links: readonly ExpLinkInput[]): ExpResult;
