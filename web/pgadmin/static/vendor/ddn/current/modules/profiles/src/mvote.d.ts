/**
 * mvote.record@1 (catalogue C033): the rounds, the sums and the checks of one multivoting record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a question and an allowance text (view options), rounds (containers, optionally with x_mvote.kind round, the title being the name of the round),
 * items (objects, kind item, the title being the item text) and ballots (objects, kind ballot, with voter and votes). The record is the RESULT of a multivote drawn as a static diagram;
 * nothing here runs a vote, reads a native pin as a ballot, picks runoff items, orders the items, declares a winner, a tie or a consensus. The only derived values are the total of each item,
 * the votes used of each ballot (plain sums) and the caption "r rounds, i items, v voters". The rules are in standard/codex/MVOTE-RULES.md.
 */
export declare const MVOTE_ROUND_KIND = "round";
export declare const MVOTE_ITEM_KIND = "item";
export declare const MVOTE_BALLOT_KIND = "ballot";
export interface MvoteRoundInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly members: readonly string[];
}
export interface MvoteObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly voter?: unknown;
    readonly votes?: unknown;
    readonly members?: readonly string[];
}
export type MvoteCode = 'DDN-MVOTE-QUESTION' | 'DDN-MVOTE-ALLOWANCE' | 'DDN-MVOTE-KIND' | 'DDN-MVOTE-VOTES' | 'DDN-MVOTE-OVER' | 'DDN-MVOTE-DUPLICATE' | 'DDN-MVOTE-NEST' | 'DDN-MVOTE-EMPTY';
/** `incomplete` marks something that is only missing (the question, the allowance): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface MvoteIssue {
    readonly code: MvoteCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
/** One item row of a round. `cells` holds, for each ballot of the round in the order written, the numbers that ballot put on the item (in the order written). */
export interface MvoteItem {
    readonly key: string;
    readonly text: string;
    readonly cells: readonly (readonly number[])[];
    /** The plain sum of the row; undefined when no number was written for the item. */
    readonly total: number | undefined;
}
/** A row for a title that matches no item of the round: it is drawn and counted, and the check reports it. */
export interface MvoteExtra {
    readonly text: string;
    readonly cells: readonly (readonly number[])[];
    readonly total: number | undefined;
}
export interface MvoteBallot {
    readonly key: string;
    /** The voter as written ('' when none). */
    readonly voter: string;
    /** The title of the ballot element as written. */
    readonly title: string;
    /** The plain sum of every number of the ballot that read (also those for a title that is in no item); undefined when none. */
    readonly used: number | undefined;
    /** The votes parts that did not read, as written. */
    readonly notRead: readonly string[];
}
export interface MvoteRound {
    /** The key of the container, or undefined for the unnamed round of the objects written outside every container. */
    readonly key: string | undefined;
    readonly heading: string;
    readonly items: readonly MvoteItem[];
    readonly extras: readonly MvoteExtra[];
    readonly ballots: readonly MvoteBallot[];
}
export interface MvoteResult {
    readonly rounds: readonly MvoteRound[];
    readonly issues: readonly MvoteIssue[];
    readonly allowance: number | undefined;
}
export declare const same: (text: string) => string;
export interface MvoteVote {
    readonly title: string;
    readonly value: number;
}
export interface MvoteParsed {
    readonly votes: readonly MvoteVote[];
    readonly bad: readonly string[];
}
/** Parses a votes text "Title:number, Title:number": split at commas, each part split at its last colon, the title before it and the number after it. A part that is not of that form, or whose number is not finite or is negative, is returned in `bad` (as written) and left out. */
export declare function mvoteParseVotes(value: unknown): MvoteParsed;
/** The numeric allowance: the first run of digits found in the allowance text, or undefined when there is none (or it is not finite). */
export declare function mvoteAllowanceNumber(value: unknown): number | undefined;
export declare function computeMvote(roundsIn: readonly MvoteRoundInput[], objectsIn: readonly MvoteObjectInput[], questionIn?: unknown, allowanceIn?: unknown): MvoteResult;
/** "2 rounds, 6 items, 4 voters" ("1 round", "1 item", "1 voter" when the number is 1). */
export declare const mvoteCaption: (rounds: number, items: number, voters: number) => string;
/** i: the distinct item titles (ignoring case and the spaces at the ends) of all the rounds. */
export declare const mvoteItemCount: (result: MvoteResult) => number;
/** v: the distinct voter names (ignoring case and the spaces at the ends) of all the ballots; a ballot with no voter text is not counted. */
export declare const mvoteVoterCount: (result: MvoteResult) => number;
/** A number as drawn: rounded to 4 decimals, trailing zeros and a bare point trimmed ("3", "2.5", "0.3333"); never "-0". */
export declare function mvoteNumber(value: number): string;
