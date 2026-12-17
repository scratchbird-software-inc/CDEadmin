/**
 * backlog.list@1 (catalogues C040 and C041): the groups, the ranks and the checks of one product backlog, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: items (objects with x_backlog size, ready, sprint, note, evidence and owner, written in priority order) and the
 * view options product_goal and sprint_goal. The only derived values are an item's rank (its position in the written order, counted from 1) and the number of
 * items in each group. Nothing is added up, no capacity or velocity is computed and nobody is assigned. The rules are in standard/codex/BACKLOG-RULES.md.
 */
export interface BacklogItemInput {
    readonly key: string;
    readonly title: string;
    readonly size?: unknown;
    readonly ready?: unknown;
    readonly sprint?: unknown;
    readonly note?: unknown;
    readonly evidence?: unknown;
    readonly owner?: unknown;
}
/** `incomplete` marks something that is only missing (the product goal): a warning while the file is a draft, an error in a review. */
export interface BacklogIssue {
    readonly code: 'DDN-BACKLOG-GOAL' | 'DDN-BACKLOG-EMPTY' | 'DDN-BACKLOG-READY' | 'DDN-BACKLOG-VALUE' | 'DDN-BACKLOG-DUPLICATE';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface BacklogItem {
    readonly key: string;
    readonly title: string;
    /** The position in the written order, counted from 1: the priority. */
    readonly rank: number;
    readonly size: string;
    /** The written mark: `yes` or `no`; '' for no mark, and for any other word. */
    readonly ready: 'yes' | 'no' | '';
    /** The name of the sprint the item is selected into; '' when it is not selected. */
    readonly sprint: string;
    readonly note: string;
    readonly evidence: string;
    readonly owner: string;
}
export interface BacklogGroup {
    /** The sprint name, or '' for the items that are not selected into a sprint (drawn under "Backlog"). */
    readonly sprint: string;
    readonly heading: string;
    readonly items: readonly BacklogItem[];
}
export interface BacklogResult {
    readonly productGoal: string;
    readonly sprintGoal: string;
    /** In the order written. */
    readonly items: readonly BacklogItem[];
    /** The sprints in the order their names first appear, then the items with no sprint. */
    readonly groups: readonly BacklogGroup[];
    readonly issues: readonly BacklogIssue[];
}
export declare const BACKLOG_HEADING = "Backlog";
/** "1 item", "3 items". */
export declare const backlogCount: (n: number) => string;
export declare function computeBacklog(inputs: readonly BacklogItemInput[], productGoal: unknown, sprintGoal: unknown): BacklogResult;
