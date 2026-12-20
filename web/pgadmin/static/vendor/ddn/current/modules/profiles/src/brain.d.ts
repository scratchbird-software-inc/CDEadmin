/**
 * brain.record@1 (catalogue C030): the blocks, the counts and the checks of one brainstorm record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a prompt (the question the group was asked), rounds (containers, optionally with x_brain.kind round) holding ideas (objects, optionally
 * with x_brain.kind idea, a contributor, a round label, a note and a status). The record is the output of a brainstorm drawn as a static diagram; nothing here runs or controls a session,
 * and nothing ranks, groups, scores or judges an idea. The only derived value is the caption "n ideas in r rounds (p parked)". The rules are in standard/codex/BRAIN-RULES.md.
 */
export declare const BRAIN_IDEA_KIND = "idea";
export declare const BRAIN_ROUND_KIND = "round";
/** The status words the profile knows; any other word is drawn as written, with a warning. */
export declare const BRAIN_STATUSES: readonly string[];
/** The most ideas in one row of a block. */
export declare const BRAIN_PER_ROW = 4;
export interface BrainRoundInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly members: readonly string[];
}
export interface BrainIdeaInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly contributor?: unknown;
    readonly round?: unknown;
    readonly note?: unknown;
    readonly status?: unknown;
    readonly members?: readonly string[];
}
export type BrainCode = 'DDN-BRAIN-PROMPT' | 'DDN-BRAIN-KIND' | 'DDN-BRAIN-STATUS' | 'DDN-BRAIN-EMPTY' | 'DDN-BRAIN-DUPLICATE' | 'DDN-BRAIN-NEST';
/** `incomplete` marks something that is only missing (the prompt): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface BrainIssue {
    readonly code: BrainCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface BrainIdea {
    readonly key: string;
    /** The idea as written (the element title, trimmed). */
    readonly text: string;
    readonly contributor: string;
    readonly note: string;
    /** The status word as written ("" when none). */
    readonly status: string;
    /** True when the status word is exactly parked: the card is drawn with a dashed outline. */
    readonly parked: boolean;
}
export interface BrainBlock {
    /** The key of the round element for a block made from a container; undefined for the unlabelled block and for a block made from round text. */
    readonly key: string | undefined;
    /** The heading as written; "" for the unlabelled block. */
    readonly heading: string;
    readonly source: 'unlabelled' | 'text' | 'container';
    /** The ideas in the order written (an idea nested in an idea follows its holder). */
    readonly ideas: readonly BrainIdea[];
}
export interface BrainResult {
    readonly prompt: string;
    /** The unlabelled block (when it holds an idea), then the blocks made from round text in the order of first appearance, then the container rounds in the order written. */
    readonly blocks: readonly BrainBlock[];
    readonly ideas: number;
    readonly rounds: number;
    readonly parked: number;
    readonly issues: readonly BrainIssue[];
}
/** "5 ideas in 2 rounds (1 parked)" ("1 idea", "1 round" when the number is 1). */
export declare const brainCaption: (ideas: number, rounds: number, parked: number) => string;
export declare function computeBrain(roundsIn: readonly BrainRoundInput[], ideasIn: readonly BrainIdeaInput[], promptIn: unknown): BrainResult;
