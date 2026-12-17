/**
 * whys.tree@1 (catalogue C062): the levels, the checks and the figures of one why-tree, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: nodes (objects with x_whys.kind, status, owner and note) and links (assoc connectors, written from the node
 * that is explained to the node that answers it). The only derived values are the level of each why, the deepest level reached and the numbers of
 * supported and rejected whys. The rules are in standard/codex/WHYS-RULES.md. The tree records the team's reasoning: it never decides the true root cause
 * and has no fixed depth, so there is deliberately no check about the number of levels.
 */
export type WhysKind = 'problem' | 'why' | 'evidence' | 'action';
export declare const WHYS_KINDS: readonly WhysKind[];
export type WhysStatus = 'proposed' | 'supported' | 'rejected';
export declare const WHYS_STATUSES: readonly WhysStatus[];
export interface WhysNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly status?: unknown;
    readonly owner?: unknown;
    readonly note?: unknown;
}
export interface WhysLinkInput {
    readonly from: string;
    readonly to: string;
}
/** `incomplete` marks something that is only missing (a problem, a parent): a warning while the file is a draft, an error in a review. */
export interface WhysIssue {
    readonly code: 'DDN-WHYS-PROBLEM' | 'DDN-WHYS-CYCLE' | 'DDN-WHYS-PARENT' | 'DDN-WHYS-EVIDENCE' | 'DDN-WHYS-ACTION' | 'DDN-WHYS-STATUS';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface WhysNode {
    readonly key: string;
    readonly title: string;
    /** The kind; a node with no kind (or an unknown one) is a why. */
    readonly kind: WhysKind;
    /** A why: the written status, proposed when none. Any other kind: ''. */
    readonly status: WhysStatus | '';
    readonly owner: string;
    readonly note: string;
    /** A why: the number of whys on the way from the problem, itself included; 0 for any other node and for a why the problem does not reach. */
    readonly level: number;
    /** The distinct nodes that explain this one (the ends of the links that arrive at it), in the order the links are written. */
    readonly parents: readonly string[];
}
export interface WhysResult {
    /** In the order written. */
    readonly nodes: readonly WhysNode[];
    /** The deepest level of any why; 0 when there is none. */
    readonly deepest: number;
    readonly supported: number;
    readonly rejected: number;
    readonly issues: readonly WhysIssue[];
}
/** "Deepest level: 3 · 2 supported · 1 rejected". */
export declare const whysCaption: (deepest: number, supported: number, rejected: number) => string;
export declare function computeWhys(inputs: readonly WhysNodeInput[], links: readonly WhysLinkInput[]): WhysResult;
