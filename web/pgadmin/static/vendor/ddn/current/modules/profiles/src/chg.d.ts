export declare const CHG_KIND = "change";
export declare const CHG_STATUSES: readonly ["proposed", "approved", "scheduled", "implemented", "closed", "cancelled"];
export declare const CHG_OUTCOMES: readonly ["successful", "partial", "failed", "rolled back"];
export declare const CHG_DECISIONS: readonly ["approved", "rejected", "deferred"];
export interface ChgInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly type?: unknown;
    readonly affected?: unknown;
    readonly plan?: unknown;
    readonly criteria?: unknown;
    readonly met?: unknown;
    readonly approvals?: unknown;
    readonly status?: unknown;
    readonly outcome?: unknown;
    readonly result?: unknown;
    readonly note?: unknown;
}
export type ChgCode = 'DDN-CHG-LOG' | 'DDN-CHG-KIND' | 'DDN-CHG-STATUS' | 'DDN-CHG-OUTCOME' | 'DDN-CHG-APPROVAL' | 'DDN-CHG-MET' | 'DDN-CHG-NOAPPROVAL' | 'DDN-CHG-REJECTED' | 'DDN-CHG-OUTCOMEEARLY' | 'DDN-CHG-CLOSED' | 'DDN-CHG-PLAN' | 'DDN-CHG-AFFECTED' | 'DDN-CHG-DUPLICATE' | 'DDN-CHG-EMPTY';
/** `incomplete` marks something that is only missing (the log name): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface ChgIssue {
    readonly code: ChgCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
/** One approval record. `who` and `decision` are empty when the record does not parse (then `text` is all that is drawn); `known` is true when the decision is one of the three words. */
export interface ChgApproval {
    readonly text: string;
    readonly who: string;
    readonly decision: string;
    readonly parsed: boolean;
    readonly known: boolean;
}
export interface ChgRow {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly type: string;
    readonly affected: readonly string[];
    readonly plan: string;
    /** The criteria in the order written, each with whether a met item matches it. */
    readonly criteria: readonly {
        readonly text: string;
        readonly met: boolean;
    }[];
    /** The met items that match no criteria item, in the order written. */
    readonly extras: readonly string[];
    /** The number of criteria that are met (p). The number of criteria is criteria.length (n). */
    readonly met: number;
    readonly approvals: readonly ChgApproval[];
    readonly status: string;
    readonly statusKnown: boolean;
    readonly outcome: string;
    readonly outcomeKnown: boolean;
    readonly result: string;
    readonly note: string;
}
export interface ChgResult {
    readonly rows: readonly ChgRow[];
    readonly counts: readonly number[];
    readonly issues: readonly ChgIssue[];
}
export declare function computeChg(inputs: readonly ChgInput[], log: unknown): ChgResult;
/** "8 changes: proposed 1, approved 1, scheduled 1, implemented 2, closed 2, cancelled 1": one count for each status in the fixed order, written `name x`, zero counts left out ("1 change"); a change with a missing or unknown status is in the first number only. */
export declare function chgCaption(result: ChgResult): string;
