/**
 * decision.history@1 (catalogue C130): the decisions, their alternatives, rationale, evidence, changes, approvals and supersessions, and the checks of one decision history, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: decisions (containers, in the order written), the objects inside a decision (alternatives, approvals, evidence chips and changes made) and the supersession links between decisions.
 * The only derived values are counts and plain checks of the structure (no choice, no approval, no successor, status words that disagree, a supersession cycle). Nothing is run, published, graded, signed or certified: a file you can edit is a record, not legal proof.
 * The rules are in standard/codex/DECISION-HISTORY-RULES.md.
 */
export declare const DECISION_STATUSES: readonly ["proposed", "accepted", "rejected", "superseded"];
export declare const DECISION_LIMITS: {
    readonly decisions: 20;
    readonly alternatives: 6;
    readonly approvals: 6;
    readonly evidence: 8;
    readonly changes: 8;
    readonly links: 24;
};
/** The fixed note that is always drawn, and the line that says how the numbers were made. */
export declare const DECISION_LEGAL = "A file you can edit is a record, not legal proof.";
export declare const DECISION_LEGEND = "An arrow runs from a decision to the older decision it supersedes.";
export declare const DECISION_COMPUTED = "How this was computed: the caption and the table count what is written and drawn here, the status counts use the status words that are read, and the checks use only the structure of the decisions and the supersession arrows. Nothing is compared with a date, a clock, a signature or another file.";
export interface DecisionInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly date?: unknown;
    readonly status?: unknown;
    readonly question?: unknown;
    readonly rationale?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface DecisionObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly reason?: unknown;
    readonly chosen?: unknown;
    readonly role?: unknown;
    readonly date?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface DecisionLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly note?: unknown;
}
export type DecisionCode = 'SBN-DECISION-DECISION' | 'SBN-DECISION-KIND' | 'SBN-DECISION-ALTERNATIVE' | 'SBN-DECISION-APPROVAL' | 'SBN-DECISION-TEXT' | 'SBN-DECISION-SUPERSEDES' | 'SBN-DECISION-STATUS' | 'SBN-DECISION-GAP' | 'SBN-DECISION-OUTSIDE' | 'SBN-DECISION-LIMIT' | 'SBN-DECISION-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface DecisionIssue {
    readonly code: DecisionCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface DecisionAlternative {
    readonly key: string;
    readonly title: string;
    readonly reason: string;
    readonly chosen: boolean;
    readonly note: string;
}
export interface DecisionApproval {
    readonly key: string;
    readonly name: string;
    readonly role: string;
    readonly date: string;
    readonly note: string;
}
export interface DecisionRecord {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly date: string;
    readonly status: string;
    readonly statusWritten: string;
    readonly question: string;
    readonly rationale: string;
    readonly note: string;
    readonly alternatives: readonly DecisionAlternative[];
    readonly approvals: readonly DecisionApproval[];
    readonly evidence: readonly string[];
    readonly changes: readonly string[];
    /** The numbers (1 to n) of the older decisions this one supersedes, and of the newer ones that supersede it, in the order the links are written. */
    readonly supersedes: readonly number[];
    readonly supersededBy: readonly number[];
}
export interface DecisionLink {
    readonly key: string;
    readonly from: number;
    readonly to: number;
    readonly note: string;
    readonly cycle: boolean;
}
export interface DecisionCheck {
    readonly text: string;
    readonly error: boolean;
}
export interface DecisionResult {
    readonly decisions: readonly DecisionRecord[];
    readonly links: readonly DecisionLink[];
    /** Counts of the drawn decisions by status, in the order of DECISION_STATUSES, and the totals of the alternatives, approvals, evidence chips and changes drawn. */
    readonly counts: readonly number[];
    readonly totals: {
        readonly alternatives: number;
        readonly approvals: number;
        readonly evidence: number;
        readonly changes: number;
    };
    readonly checks: readonly DecisionCheck[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly DecisionIssue[];
}
/** "3 decisions, 7 alternatives, 4 approvals, 2 supersessions" ("1 decision", "1 alternative", "1 approval", "1 supersession"). */
export declare const decisionCaption: (d: number, a: number, p: number, s: number) => string;
export declare function computeDecision(decisionsIn: readonly DecisionInput[], objectsIn: readonly DecisionObjectInput[], linksIn: readonly DecisionLinkInput[]): DecisionResult;
