/**
 * rrp.plan@1 (catalogue C108): the levels, the rows, the Change words, the counts and the checks of one risk response plan record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option rrp_levels (the assessment level names from lowest to highest, separated by semicolons) and the plans (objects with x_rrp: kind, id, response, owner, trigger,
 * actions, before, after, accepted_by, evidence, status, note). The record only writes down what was written: it never accepts a residual risk for anyone, never executes or schedules a remedy, never scores a risk and never says
 * that a plan is adequate. The only derived values are the plan numbers, the Change word of each row and the caption. The rules are in standard/codex/RRP-RULES.md.
 */
export declare const RRP_KIND = "plan";
export declare const RRP_RESPONSES: readonly ["mitigate", "avoid", "transfer", "accept", "escalate"];
export declare const RRP_STATUSES: readonly ["planned", "active", "closed"];
export interface RrpInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly response?: unknown;
    readonly owner?: unknown;
    readonly trigger?: unknown;
    readonly actions?: unknown;
    readonly before?: unknown;
    readonly after?: unknown;
    readonly accepted_by?: unknown;
    readonly evidence?: unknown;
    readonly status?: unknown;
    readonly note?: unknown;
}
export type RrpCode = 'DDN-RRP-PLAN' | 'DDN-RRP-LEVELS' | 'DDN-RRP-RESPONSE' | 'DDN-RRP-STATE' | 'DDN-RRP-KIND' | 'DDN-RRP-STATUS' | 'DDN-RRP-ACCEPT' | 'DDN-RRP-OWNER' | 'DDN-RRP-TRIGGER' | 'DDN-RRP-HIGHER' | 'DDN-RRP-CLOSED' | 'DDN-RRP-DUPLICATE' | 'DDN-RRP-EMPTY';
/** `incomplete` marks something that is only missing (the plan name, the levels, a response): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface RrpIssue {
    readonly code: RrpCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export type RrpChange = 'lower' | 'same' | 'higher' | '';
export interface RrpRow {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly response: string;
    /** Whether the response is one of the five words. */
    readonly known: boolean;
    readonly owner: string;
    readonly trigger: string;
    readonly actions: readonly string[];
    readonly before: string;
    readonly after: string;
    /** The position of the assessment in the levels from 0, or -1 when it is missing or not one of the levels. */
    readonly beforeLevel: number;
    readonly afterLevel: number;
    readonly change: RrpChange;
    readonly acceptedBy: string;
    readonly evidence: string;
    readonly status: string;
    readonly note: string;
}
export interface RrpResult {
    readonly levels: readonly string[];
    readonly rows: readonly RrpRow[];
    readonly counts: Readonly<Record<(typeof RRP_RESPONSES)[number], number>>;
    readonly lower: number;
    readonly same: number;
    readonly higher: number;
    readonly issues: readonly RrpIssue[];
}
/** Two texts are the same when they are equal ignoring capital letters, spaces at both ends and repeated spaces. */
export declare const rrpSame: (text: string) => string;
/** A list: split at every semicolon, each item trimmed, empty items dropped (used for the levels and for the actions). */
export declare const rrpList: (value: unknown) => string[];
export declare function computeRrp(inputs: readonly RrpInput[], plan: unknown, levelsText: unknown): RrpResult;
/** "8 plans: 3 mitigate, 1 avoid, 1 transfer, 2 accept, 1 escalate; 4 lower, 2 same, 1 higher": zero counts are left out ("1 plan"); a plan with a missing or unknown response is in the first number only; the part after the semicolon is left out when no plan has a Change word. */
export declare function rrpCaption(result: RrpResult): string;
