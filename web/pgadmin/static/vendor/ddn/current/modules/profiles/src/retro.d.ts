/**
 * retro.board@1 (catalogue C044): the columns, the counts and the checks of one retrospective board, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: entries (objects with x_retro kind, note, author, owner, due, status and followup), links (assoc connectors
 * written from a contribution to a prompt or a theme, or from a theme to an action) and the view option sprint. The only derived values are the number of
 * entries in each column and the caption "p prompts, c contributions, t themes, a actions (d done)". Nothing is computed from sprint or due (they are text
 * shown as written), an author called anonymous is only labelled so, and the board never claims anything about the team's psychological safety, a mood or
 * who took part: it records what the team wrote down. The rules are in standard/codex/RETRO-RULES.md.
 */
export type RetroKind = 'prompt' | 'contribution' | 'theme' | 'action';
export declare const RETRO_KINDS: readonly RetroKind[];
export type RetroStatus = 'open' | 'done' | 'dropped';
export declare const RETRO_STATUSES: readonly RetroStatus[];
export interface RetroEntryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly author?: unknown;
    readonly owner?: unknown;
    readonly due?: unknown;
    readonly status?: unknown;
    readonly followup?: unknown;
}
export interface RetroLinkInput {
    readonly from: string;
    readonly to: string;
}
/** `incomplete` marks something that is only missing (a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface RetroIssue {
    readonly code: 'DDN-RETRO-KIND' | 'DDN-RETRO-STATUS' | 'DDN-RETRO-LINK' | 'DDN-RETRO-OWNER' | 'DDN-RETRO-FOLLOWUP' | 'DDN-RETRO-THEME';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface RetroEntry {
    readonly key: string;
    readonly title: string;
    /** The written kind; '' when it is missing or not one of the four (such an entry is drawn in the column "Unsorted"). */
    readonly kind: RetroKind | '';
    readonly note: string;
    /** As written, read on a contribution only; '' otherwise. The word anonymous is just text. */
    readonly author: string;
    /** As written, read on an action only; '' otherwise. */
    readonly owner: string;
    readonly due: string;
    readonly followup: string;
    /** The written status of an action: `open`, `done` or `dropped`; '' for no status, for any other word and for any other kind. */
    readonly status: RetroStatus | '';
}
export interface RetroColumn {
    /** The kind the column holds; '' for the column "Unsorted". */
    readonly kind: RetroKind | '';
    readonly heading: string;
    readonly entries: readonly RetroEntry[];
}
export interface RetroResult {
    readonly sprint: string;
    /** In the order written. */
    readonly entries: readonly RetroEntry[];
    /** Prompts, Contributions, Themes, Actions (always, in that order), then Unsorted only when it holds an entry. */
    readonly columns: readonly RetroColumn[];
    readonly prompts: number;
    readonly contributions: number;
    readonly themes: number;
    readonly actions: number;
    /** The actions whose written status is done. */
    readonly done: number;
    readonly issues: readonly RetroIssue[];
}
export declare const RETRO_HEADINGS: Readonly<Record<RetroKind | 'unsorted', string>>;
/** The three pairs of kinds a link may join, written from the first to the second. */
export declare const RETRO_LINKS: readonly (readonly [RetroKind, RetroKind])[];
/** "1 entry", "3 entries". */
export declare const retroCount: (n: number) => string;
/** "2 prompts, 6 contributions, 3 themes, 2 actions (1 done)" ("1 prompt", "1 contribution", "1 theme", "1 action" when the number is 1). */
export declare const retroCaption: (prompts: number, contributions: number, themes: number, actions: number, done: number) => string;
export declare function computeRetro(inputs: readonly RetroEntryInput[], links: readonly RetroLinkInput[], sprint: unknown): RetroResult;
