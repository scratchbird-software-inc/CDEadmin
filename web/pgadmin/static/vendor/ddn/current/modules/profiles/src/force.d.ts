/**
 * force.field@1 (catalogue C069): the placing, the checks and the figures of one force-field picture, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: two sides (a container each, with x_force.side: driving or restraining), the forces written inside them
 * (objects, each with an optional x_force.note, evidence and score) and the view option change. The only derived values are the counts of forces on each
 * side. A score is an ordinal rating from 1 to 5 shown as written: it is never added, averaged or compared. The rules are in standard/codex/FORCE-RULES.md.
 * It lays out the author's reasoning; it never predicts whether the change will happen.
 */
export type ForceSide = 'driving' | 'restraining';
/** The two sides, in the order of the picture: driving at the left, restraining at the right. */
export declare const FORCE_SIDES: readonly ForceSide[];
/** The line weight of the arrow for each score; a force with no valid score is drawn with the weight of score 1. */
export declare const FORCE_WEIGHTS: Readonly<Record<number, number>>;
export interface ForceContainerInput {
    readonly key: string;
    readonly title: string;
    readonly side?: unknown;
    readonly members: readonly string[];
}
export interface ForceInput {
    readonly key: string;
    readonly title: string;
    readonly note?: unknown;
    readonly evidence?: unknown;
    readonly score?: unknown;
}
/** `incomplete` marks something that is only missing (a side name, a placing or the change): a warning while the file is a draft, an error in a review. */
export interface ForceIssue {
    readonly code: 'DDN-FORCE-SIDE' | 'DDN-FORCE-CHANGE' | 'DDN-FORCE-SCORE' | 'DDN-FORCE-EVIDENCE' | 'DDN-FORCE-EMPTY' | 'DDN-FORCE-MIXED';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface Force {
    readonly key: string;
    readonly title: string;
    /** The note as written (trimmed), or '' when none. */
    readonly note: string;
    /** The evidence as written (trimmed), or '' when none. */
    readonly evidence: string;
    /** The score when it is an integer from 1 to 5; undefined when none or not valid. */
    readonly score?: number;
}
export interface ForceSideResult {
    readonly side: ForceSide;
    /** The forces in the order written (those of every container that names this side, in the order those containers are written). */
    readonly forces: readonly Force[];
    /** True when a container names this side. */
    readonly claimed: boolean;
}
export interface ForceResult {
    /** Always two, driving then restraining. */
    readonly sides: readonly ForceSideResult[];
    /** Forces that are in no side, in the order written: they are listed under the picture. */
    readonly unplaced: readonly Force[];
    readonly issues: readonly ForceIssue[];
}
/** A score as written by the author: an integer from 1 to 5 (a text such as "3" is not one). */
export declare const forceScore: (value: unknown) => number | undefined;
/** The line weight of the arrow of a force. */
export declare const forceWeight: (score: number | undefined) => number;
/** The plain heading of a side, as drawn. */
export declare const forceName: (side: ForceSide) => string;
/** "1 force", "3 forces". */
export declare const forceCountText: (count: number) => string;
export declare function computeForce(containers: readonly ForceContainerInput[], entries: readonly ForceInput[], change: unknown, viewKey?: string): ForceResult;
