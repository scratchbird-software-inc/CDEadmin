/**
 * ngt.record@1 (catalogue C032): the lists, the sums and the checks of one nominal group technique record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a question, a ranking_scale text and a participants text (view options), private lists (containers, optionally with x_ngt.kind private, the title
 * being the participant) and ideas (objects, optionally with x_ngt.kind idea, by, clarification and ranks). The record is the RESULT of a nominal group session drawn as a static diagram;
 * nothing here runs a session, interprets the scale, orders or ranks the ideas, declares a winner or claims consensus. The only derived values are the total of each idea (the plain sum of
 * the numbers the participants wrote) and the caption "p participants, i ideas, r ranked". The rules are in standard/codex/NGT-RULES.md.
 */
export declare const NGT_IDEA_KIND = "idea";
export declare const NGT_PRIVATE_KIND = "private";
export interface NgtPrivateInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly members: readonly string[];
}
export interface NgtIdeaInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly by?: unknown;
    readonly clarification?: unknown;
    readonly ranks?: unknown;
    readonly members?: readonly string[];
}
export type NgtCode = 'DDN-NGT-QUESTION' | 'DDN-NGT-SCALE' | 'DDN-NGT-KIND' | 'DDN-NGT-RANKS' | 'DDN-NGT-PARTICIPANT' | 'DDN-NGT-PRIVATE' | 'DDN-NGT-NEST' | 'DDN-NGT-EMPTY';
/** `incomplete` marks something that is only missing (the question, the scale): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface NgtIssue {
    readonly code: NgtCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
/** One number a participant wrote for an idea. */
export interface NgtRank {
    readonly name: string;
    readonly value: number;
}
export interface NgtPrivateIdea {
    readonly key: string;
    readonly text: string;
    /** The other texts written on the idea (drawn small as written; they take no part in any sum). */
    readonly by: string;
    readonly clarification: string;
    readonly ranks: string;
}
export interface NgtPrivateList {
    readonly key: string;
    readonly heading: string;
    readonly ideas: readonly NgtPrivateIdea[];
}
export interface NgtIdea {
    readonly key: string;
    /** The round-robin number: the position, counting from 1, among the ideas written outside every private list. */
    readonly number: number;
    readonly text: string;
    readonly by: string;
    readonly clarification: string;
    /** The numbers of the ranks, in the order written, that parsed (a part that did not parse is left out and reported). */
    readonly ranks: readonly NgtRank[];
    /** The plain sum of the numbers of the ranks; undefined when the idea has none. */
    readonly total: number | undefined;
}
export interface NgtResult {
    readonly privates: readonly NgtPrivateList[];
    readonly ideas: readonly NgtIdea[];
    /** The participants in the order of first appearance in the ranks (compared ignoring case and the spaces at the ends; the first spelling is kept). */
    readonly participants: readonly string[];
    readonly issues: readonly NgtIssue[];
}
export declare const same: (text: string) => string;
export interface NgtParsed {
    readonly ranks: readonly NgtRank[];
    readonly bad: number;
}
/** Parses a ranks text "Name:number, Name:number": split at commas, each part split at its last colon, the name before it and the number after it. A part that is not of that form, or whose number is not finite, is counted in `bad` and left out. */
export declare function ngtParseRanks(value: unknown): NgtParsed;
export declare function computeNgt(privatesIn: readonly NgtPrivateInput[], ideasIn: readonly NgtIdeaInput[], questionIn?: unknown, scaleIn?: unknown): NgtResult;
/** "3 participants, 5 ideas, 4 ranked" ("1 participant", "1 idea" when the number is 1; ranked is always "ranked"). */
export declare const ngtCaption: (people: number, ideas: number, ranked: number) => string;
/** "3 ideas": the count line of a private list. */
export declare const ngtCount: (ideas: number) => string;
/** p: the distinct names (ignoring case) of the private lists and of the ranks. */
export declare const ngtPeople: (result: NgtResult) => number;
/** A number as drawn: rounded to 4 decimals, trailing zeros and a bare point trimmed ("3", "2.5", "0.3333"); never "-0". */
export declare function ngtNumber(value: number): string;
