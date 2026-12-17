/**
 * daily.board@1 (catalogue C042): the columns, the counts and the checks of one daily progress inspection board, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: entries (objects with x_daily kind, state, owner, note, raised and status), links (assoc connectors written from
 * an impediment to the work item it blocks) and the view options sprint_goal and day. The only derived values are the number of entries in each column and the
 * caption "n work items, i impediments (o open), u updates". Nothing is computed from day or raised (they are text shown as written), nobody is assigned and
 * there is no status report, attendance, velocity, burndown or score. The rules are in standard/codex/DAILY-RULES.md.
 */
export type DailyKind = 'work' | 'impediment' | 'update';
export declare const DAILY_KINDS: readonly DailyKind[];
export interface DailyEntryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly state?: unknown;
    readonly owner?: unknown;
    readonly note?: unknown;
    readonly raised?: unknown;
    readonly status?: unknown;
}
export interface DailyLinkInput {
    readonly from: string;
    readonly to: string;
}
/** `incomplete` marks something that is only missing (the sprint goal, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface DailyIssue {
    readonly code: 'DDN-DAILY-GOAL' | 'DDN-DAILY-KIND' | 'DDN-DAILY-STATUS' | 'DDN-DAILY-LINK' | 'DDN-DAILY-STALE';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface DailyEntry {
    readonly key: string;
    readonly title: string;
    /** The written kind; '' when it is missing or not one of the three (such an entry is drawn in the column "Unsorted"). */
    readonly kind: DailyKind | '';
    readonly state: string;
    readonly owner: string;
    readonly note: string;
    readonly raised: string;
    /** The written status of an impediment: `open` or `resolved`; '' for no mark, for any other word and for any other kind. */
    readonly status: 'open' | 'resolved' | '';
}
export interface DailyColumn {
    /** The kind the column holds; '' for the column "Unsorted". */
    readonly kind: DailyKind | '';
    readonly heading: string;
    readonly entries: readonly DailyEntry[];
}
export interface DailyResult {
    readonly sprintGoal: string;
    readonly day: string;
    /** In the order written. */
    readonly entries: readonly DailyEntry[];
    /** Work in progress, Impediments, Updates (always, in that order), then Unsorted only when it holds an entry. */
    readonly columns: readonly DailyColumn[];
    readonly work: number;
    readonly impediments: number;
    readonly open: number;
    readonly updates: number;
    readonly issues: readonly DailyIssue[];
}
export declare const DAILY_HEADINGS: Readonly<Record<DailyKind | 'unsorted', string>>;
/** "1 entry", "3 entries". */
export declare const dailyCount: (n: number) => string;
/** "4 work items, 2 impediments (1 open), 3 updates" ("1 work item", "1 impediment", "1 update" when the number is 1). */
export declare const dailyCaption: (work: number, impediments: number, open: number, updates: number) => string;
export declare function computeDaily(inputs: readonly DailyEntryInput[], links: readonly DailyLinkInput[], sprintGoal: unknown, day: unknown): DailyResult;
