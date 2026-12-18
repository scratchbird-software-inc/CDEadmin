/**
 * smap.map@1 (catalogue C015): the counts, the checks and the grouping of one strategy map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: perspectives (containers with x_smap kind perspective), objectives (objects with x_smap kind objective, an optional owner
 * and an optional note) held by a perspective, and hypotheses (sysml.trace connectors written from the objective that is believed to help to the objective it helps,
 * with an optional x_smap.hypothesis text and an optional x_smap.strength text). The only derived values are the caption counts. A drawn arrow is what the author
 * believes: nothing here tests, measures, scores, ranks or colours a hypothesis, and nothing says that a link is true. The rules are in standard/codex/SMAP-RULES.md.
 */
export type SmapKind = 'perspective' | 'objective';
export declare const SMAP_KINDS: readonly SmapKind[];
/** More objectives than this in one perspective wrap to a second row. */
export declare const SMAP_PER_ROW = 4;
/** The fixed note under the title (drawn text). */
export declare const SMAP_NOTE = "Arrows show the author's hypotheses, not proven causes";
export interface SmapBandInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly members: readonly string[];
}
export interface SmapObjectiveInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly owner?: unknown;
    readonly note?: unknown;
}
export interface SmapLinkInput {
    readonly key?: string;
    readonly from: string;
    readonly to: string;
    readonly hypothesis?: unknown;
    readonly strength?: unknown;
}
export type SmapCode = 'DDN-SMAP-KIND' | 'DDN-SMAP-PERSPECTIVE' | 'DDN-SMAP-SELF' | 'DDN-SMAP-DUPLICATE' | 'DDN-SMAP-HYPOTHESIS' | 'DDN-SMAP-EMPTY' | 'DDN-SMAP-ORPHAN';
/** `incomplete` marks something that is only missing (a kind, a hypothesis text): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface SmapIssue {
    readonly code: SmapCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface SmapBand {
    readonly key: string;
    readonly title: string;
    /** The objectives in this perspective, in the order written (an objective held by two perspectives belongs to the first). */
    readonly objectives: readonly string[];
}
export interface SmapObjective {
    readonly key: string;
    readonly title: string;
    readonly owner: string;
    readonly note: string;
    /** The key of the perspective that holds it, or undefined when it is in none. */
    readonly perspective: string | undefined;
    /** The position in the order written, from 0. */
    readonly index: number;
}
export interface SmapLink {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly hypothesis: string;
    readonly strength: string;
    /** The same two objectives also have a hypothesis the other way. */
    readonly opposite: boolean;
}
export interface SmapResult {
    /** In the order written. */
    readonly bands: readonly SmapBand[];
    /** In the order written. */
    readonly objectives: readonly SmapObjective[];
    /** The objectives held by no perspective, in the order written. */
    readonly loose: readonly string[];
    /** The different hypotheses between two different objectives, in the order written; a repeated one counts once (the first one written is kept). */
    readonly links: readonly SmapLink[];
    readonly issues: readonly SmapIssue[];
}
/** "4 perspectives, 9 objectives, 8 hypotheses" ("1 perspective", "1 objective", "1 hypothesis" when the number is 1). */
export declare const smapCaption: (perspectives: number, objectives: number, hypotheses: number) => string;
export declare function computeSmap(bands: readonly SmapBandInput[], inputs: readonly SmapObjectiveInput[], links: readonly SmapLinkInput[]): SmapResult;
