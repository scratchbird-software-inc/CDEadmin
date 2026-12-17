/**
 * pdpc.chart@1 (catalogue C039): the kinds, the checks and the counts of one process decision program chart, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: nodes (objects with x_pdpc.kind, note and feasible) and links (assoc connectors, written from the parent
 * to the child: objective to step, step to failure, failure to countermeasure). The only derived values are, for each step, the number of failures listed
 * under it, and the numbers of steps, failures and countermeasures for the caption. The chart records what the author listed: it never claims the list is
 * complete and never claims a countermeasure works, so there is deliberately no check for a step with no failure and no score. The rules are in
 * standard/codex/PDPC-RULES.md.
 */
export type PdpcKind = 'objective' | 'step' | 'failure' | 'countermeasure';
export declare const PDPC_KINDS: readonly PdpcKind[];
/** The kind a parent must have, for each kind that has a parent (the objective has none). */
export declare const PDPC_PARENT_KIND: Readonly<Record<PdpcKind, PdpcKind | undefined>>;
export interface PdpcNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly feasible?: unknown;
}
export interface PdpcLinkInput {
    readonly from: string;
    readonly to: string;
}
/** `incomplete` marks something that is only missing (the objective): a warning while the file is a draft, an error in a review. */
export interface PdpcIssue {
    readonly code: 'DDN-PDPC-OBJECTIVE' | 'DDN-PDPC-PARENT' | 'DDN-PDPC-CYCLE' | 'DDN-PDPC-UNCOVERED' | 'DDN-PDPC-FEASIBLE' | 'DDN-PDPC-ORPHAN';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface PdpcNode {
    readonly key: string;
    readonly title: string;
    /** The kind; a node with no kind (or an unknown one) is a step. */
    readonly kind: PdpcKind;
    readonly note: string;
    /** A countermeasure: the written mark, `yes` or `no`; '' for no mark, for any other word and for any other kind. */
    readonly feasible: 'yes' | 'no' | '';
    /** A step: the number of different failures written under it; 0 for any other node. */
    readonly failures: number;
    /** The distinct nodes this one is linked from (the starts of the links that arrive at it), in the order the links are written. */
    readonly parents: readonly string[];
    /** The distinct nodes this one is linked to, in the order the links are written. */
    readonly children: readonly string[];
}
export interface PdpcResult {
    /** In the order written. */
    readonly nodes: readonly PdpcNode[];
    readonly steps: number;
    readonly failures: number;
    readonly countermeasures: number;
    readonly issues: readonly PdpcIssue[];
}
/** "3 steps, 5 possible failures, 4 countermeasures" ("1 step", "1 possible failure", "1 countermeasure" when the number is 1). */
export declare const pdpcCaption: (steps: number, failures: number, countermeasures: number) => string;
/** The count drawn on a step: "Failures listed: 2". */
export declare const pdpcFailureText: (failures: number) => string;
export declare function computePdpc(inputs: readonly PdpcNodeInput[], links: readonly PdpcLinkInput[]): PdpcResult;
