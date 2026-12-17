/**
 * review.sheet@1 (catalogue C043): the columns, the counts and the checks of one sprint review sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: entries (objects with x_review kind, note, source and status), links (assoc connectors written from
 * evidence to an outcome or from feedback to a change) and the view options sprint_goal and sprint. The only derived values are the number of entries in
 * each column and the caption "n evidence, o outcomes, f feedback, c proposed changes". Nothing is computed from sprint (it is text shown as written),
 * and the sheet never decides that a review took place, that the increment is accepted or that the goal was met: it records what the team wrote down.
 * The rules are in standard/codex/REVIEW-RULES.md.
 */
export type ReviewKind = 'evidence' | 'outcome' | 'feedback' | 'change';
export declare const REVIEW_KINDS: readonly ReviewKind[];
export type ReviewStatus = 'proposed' | 'accepted' | 'declined';
export declare const REVIEW_STATUSES: readonly ReviewStatus[];
export interface ReviewEntryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly source?: unknown;
    readonly status?: unknown;
}
export interface ReviewLinkInput {
    readonly from: string;
    readonly to: string;
}
/** `incomplete` marks something that is only missing (the sprint goal, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. */
export interface ReviewIssue {
    readonly code: 'DDN-REVIEW-GOAL' | 'DDN-REVIEW-KIND' | 'DDN-REVIEW-STATUS' | 'DDN-REVIEW-LINK' | 'DDN-REVIEW-EVIDENCE';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface ReviewEntry {
    readonly key: string;
    readonly title: string;
    /** The written kind; '' when it is missing or not one of the four (such an entry is drawn in the column "Unsorted"). */
    readonly kind: ReviewKind | '';
    readonly note: string;
    /** Who or what the entry came from, as written. Read on evidence and feedback only; '' otherwise. */
    readonly source: string;
    /** The written status of a change: `proposed`, `accepted` or `declined`; '' for no status, for any other word and for any other kind. */
    readonly status: ReviewStatus | '';
}
export interface ReviewColumn {
    /** The kind the column holds; '' for the column "Unsorted". */
    readonly kind: ReviewKind | '';
    readonly heading: string;
    readonly entries: readonly ReviewEntry[];
}
export interface ReviewResult {
    readonly sprintGoal: string;
    readonly sprint: string;
    /** In the order written. */
    readonly entries: readonly ReviewEntry[];
    /** Evidence, Outcomes, Feedback, Proposed backlog changes (always, in that order), then Unsorted only when it holds an entry. */
    readonly columns: readonly ReviewColumn[];
    readonly evidence: number;
    readonly outcomes: number;
    readonly feedback: number;
    readonly changes: number;
    readonly issues: readonly ReviewIssue[];
}
export declare const REVIEW_HEADINGS: Readonly<Record<ReviewKind | 'unsorted', string>>;
/** The two pairs of kinds a link may join, written from the first to the second. */
export declare const REVIEW_LINKS: readonly (readonly [ReviewKind, ReviewKind])[];
/** "1 entry", "3 entries". */
export declare const reviewCount: (n: number) => string;
/** "4 evidence, 2 outcomes, 3 feedback, 1 proposed change" ("1 outcome", "1 proposed change" when the number is 1; "evidence" and "feedback" never change). */
export declare const reviewCaption: (evidence: number, outcomes: number, feedback: number, changes: number) => string;
export declare function computeReview(inputs: readonly ReviewEntryInput[], links: readonly ReviewLinkInput[], sprintGoal: unknown, sprint: unknown): ReviewResult;
