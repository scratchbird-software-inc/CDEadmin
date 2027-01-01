/**
 * causal.loop@1 (catalogue C148): the links, the loops and the checks of one causal-loop diagram, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: variables (objects) and causal links (assoc connectors from the cause to the effect) with a polarity (positive or +, negative or -),
 * an optional delay and an optional note. The only derived values are the simple directed loops of the links that have a polarity, each named R1, R2... (reinforcing: an even number of
 * negative links) or B1, B2... (balancing: an odd number), and the caption. It never simulates, never claims that a cause is proven and never calls a loop good or bad.
 * The rules, the order of the loops and the bounds are in standard/codex/CAUSAL-LOOP-RULES.md.
 */
export interface CausalVariableInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface CausalLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly polarity?: unknown;
    readonly delay?: unknown;
    readonly note?: unknown;
}
export type CausalCode = 'SBN-CAUSAL-POLARITY' | 'SBN-CAUSAL-VARIABLE' | 'SBN-CAUSAL-LINK' | 'SBN-CAUSAL-LIMIT' | 'SBN-CAUSAL-KIND' | 'SBN-CAUSAL-OUTSIDE' | 'SBN-CAUSAL-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface CausalIssue {
    readonly code: CausalCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
/** `sign` is +1, -1, or 0 when the polarity is missing or wrong (the link is drawn with a question mark and is in no loop). `delay` is '' (none), 'delay' (a bar only) or the text. */
export interface CausalLink {
    readonly key: string;
    readonly from: number;
    readonly to: number;
    readonly sign: 1 | -1 | 0;
    readonly written: string;
    readonly delay: string;
    readonly note: string;
}
export interface CausalLoop {
    readonly name: string;
    readonly path: readonly number[];
    readonly negatives: number;
    readonly kind: 'reinforcing' | 'balancing';
}
export interface CausalResult {
    /** The variables (objects with a readable place) in the order written, as the keys given. */
    readonly variables: readonly {
        readonly key: string;
        readonly title: string;
        readonly note: string;
    }[];
    /** The links drawn: both ends are variables and the same two variables in the same direction appear once (the first written is kept). */
    readonly links: readonly CausalLink[];
    readonly loops: readonly CausalLoop[];
    /** More loops exist than the limit (a line is written under the list). */
    readonly more: boolean;
    /** Written but not drawn as a link: a repeated link, a link whose end is not a variable. */
    readonly notDrawn: readonly string[];
    readonly issues: readonly CausalIssue[];
}
/** At most this many variables take part in the loop search and at most this many loops are listed. */
export declare const CAUSAL_MAX_VARIABLES = 40, CAUSAL_MAX_LOOPS = 64;
/** "5 variables, 7 links, 3 loops (2 reinforcing, 1 balancing)"; when the limit is reached "loops listed". */
export declare const causalCaption: (v: number, l: number, loops: readonly CausalLoop[], more: boolean) => string;
/** The sign of a polarity as written: positive or + is 1, negative or - is -1, anything else 0. */
export declare const causalSign: (v: unknown) => 1 | -1 | 0;
/**
 * The simple directed loops of the readable links over the first variables (at most CAUSAL_MAX_VARIABLES, in the order written), each as the written indexes of its variables starting
 * at the lowest one, in this order: by the first index, then by the sequence of indexes (a sequence that is the start of a longer one comes first). Found by a depth-first search with an
 * explicit stack that steps only to a variable from which the start can still be reached, so every step leads to a loop and the search stops after the loop that follows the limit.
 * Returns the loops found (at most limit + 1).
 */
export declare function causalLoops(count: number, edges: readonly (readonly [number, number])[], limit: number): number[][];
export declare function computeCausal(variablesIn: readonly CausalVariableInput[], linksIn: readonly CausalLinkInput[]): CausalResult;
