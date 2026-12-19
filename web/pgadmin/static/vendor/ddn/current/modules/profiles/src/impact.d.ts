/**
 * impact.map@1 (catalogue C025): the kinds, the checks, the tree and the counts of one impact map, shared by the verifier and the renderer. Everything comes from what the author
 * wrote: nodes (objects with x_impact kind, note, owner, measure, status and evidence) and links (assoc connectors, written from the parent to the child: goal to actor, actor to
 * impact, impact to deliverable). The only derived values are the counts of the caption. Nothing here scores, ranks or prioritises anything, a deliverable is never counted as a
 * realised impact, and no evidence text is judged: it is text the author wrote and is shown as written. The rules are in standard/codex/IMPACT-RULES.md.
 */
export type ImpactKind = 'goal' | 'actor' | 'impact' | 'deliverable';
export declare const IMPACT_KINDS: readonly ImpactKind[];
/** The kind a parent must have, for each kind (the goal has none). */
export declare const IMPACT_PARENT_KINDS: Readonly<Record<ImpactKind, readonly ImpactKind[]>>;
export declare const IMPACT_STATUS: readonly string[];
/** The words drawn in the margin, one for each row of the map. */
export declare const IMPACT_LEVELS: readonly string[];
export interface ImpactNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly owner?: unknown;
    readonly measure?: unknown;
    readonly status?: unknown;
    readonly evidence?: unknown;
}
export interface ImpactLinkInput {
    readonly from: string;
    readonly to: string;
}
export type ImpactCode = 'DDN-IMPACT-KIND' | 'DDN-IMPACT-GOAL' | 'DDN-IMPACT-PARENT' | 'DDN-IMPACT-CYCLE' | 'DDN-IMPACT-STATUS' | 'DDN-IMPACT-MEASURE' | 'DDN-IMPACT-EVIDENCE' | 'DDN-IMPACT-EMPTY' | 'DDN-IMPACT-ORPHAN';
/** `incomplete` marks something that is only missing (a kind, the one goal): a warning while the file is a draft, an error in a review. `error` marks a wrong value or shape: always an error. */
export interface ImpactIssue {
    readonly code: ImpactCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface ImpactNode {
    readonly key: string;
    readonly title: string;
    /** The written kind when it is one of the four; '' when it is missing or unknown (the node is then drawn plain, with no kind name). */
    readonly kind: ImpactKind | '';
    readonly owner: string;
    readonly note: string;
    readonly measure: string;
    readonly status: string;
    readonly evidence: string;
    /** The tree parent: the first linked node of the allowed kind that does not close a circle; undefined for a root. */
    readonly parent: string | undefined;
    /** The distinct nodes this one is linked from, in the order the links are written. */
    readonly parents: readonly string[];
    /** The distinct nodes this one is linked to, in the order the links are written. */
    readonly children: readonly string[];
    /** Row of the tree (0 for a root, the row of the tree parent plus one otherwise). */
    readonly depth: number;
}
export interface ImpactResult {
    /** In the order written. */
    readonly nodes: readonly ImpactNode[];
    readonly actors: number;
    readonly impacts: number;
    readonly deliverables: number;
    /** Deliverables whose status is written exactly shipped. */
    readonly shipped: number;
    readonly issues: readonly ImpactIssue[];
}
/** "3 actors, 4 impacts, 6 deliverables (2 shipped)" ("1 actor", "1 impact", "1 deliverable" when the number is 1). */
export declare const impactCaption: (a: number, i: number, d: number, s: number) => string;
export declare const impactKindName: (kind: ImpactKind) => string;
export declare const impactOwnerText: (owner: string) => string;
export declare const impactMeasureText: (measure: string) => string;
export declare const impactStatusText: (status: string) => string;
export declare const impactEvidenceText: (evidence: string) => string;
export declare function computeImpact(inputs: readonly ImpactNodeInput[], links: readonly ImpactLinkInput[]): ImpactResult;
