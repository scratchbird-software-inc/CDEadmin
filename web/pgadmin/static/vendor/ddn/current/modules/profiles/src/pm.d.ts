/**
 * pm.record@1 (catalogue C110): the events, the factors, the actions, the numbers, the matches and the checks of one postmortem record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options pm_title, pm_incident, pm_summary, pm_impact and pm_note, and the objects with x_pm (kind, time, source, category, evidence, owner, due, status,
 * addresses, note). The record only writes down what was written: it never infers a cause, never names a root cause, never assigns blame and never says that a follow-up action will prevent a recurrence. The only
 * derived values are the factor numbers F1, F2, ..., the action numbers A1, A2, ..., the Addresses cell of each action and the caption. The rules are in standard/codex/PM-RULES.md.
 */
export declare const PM_KINDS: readonly ["event", "factor", "action"];
export declare const PM_STATUSES: readonly ["open", "in progress", "done", "dropped"];
export interface PmInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly time?: unknown;
    readonly source?: unknown;
    readonly category?: unknown;
    readonly evidence?: unknown;
    readonly owner?: unknown;
    readonly due?: unknown;
    readonly status?: unknown;
    readonly addresses?: unknown;
    readonly note?: unknown;
}
export type PmCode = 'DDN-PM-TITLE' | 'DDN-PM-KIND' | 'DDN-PM-STATUS' | 'DDN-PM-ADDRESS' | 'DDN-PM-UNADDRESSED' | 'DDN-PM-ACTION' | 'DDN-PM-DONE' | 'DDN-PM-EVIDENCE' | 'DDN-PM-TIME' | 'DDN-PM-DUPLICATE' | 'DDN-PM-EMPTY';
/** `incomplete` marks something that is only missing (the title, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface PmIssue {
    readonly code: PmCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface PmEvent {
    readonly key: string;
    readonly title: string;
    readonly time: string;
    readonly source: string;
    readonly note: string;
}
export interface PmFactor {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly category: string;
    readonly evidence: string;
    readonly note: string;
}
export interface PmAction {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly owner: string;
    readonly due: string;
    readonly status: string;
    /** Whether the status is one of the four words. */
    readonly known: boolean;
    /** The numbers of the factors matched by the addresses, in rising order, each once. */
    readonly addresses: readonly number[];
    readonly evidence: string;
    readonly note: string;
}
export interface PmOther {
    readonly key: string;
    readonly title: string;
    readonly kind: string;
}
export interface PmResult {
    readonly events: readonly PmEvent[];
    readonly factors: readonly PmFactor[];
    readonly actions: readonly PmAction[];
    readonly others: readonly PmOther[];
    readonly counts: Readonly<Record<(typeof PM_STATUSES)[number], number>>;
    readonly issues: readonly PmIssue[];
}
export declare const pmClean: (value: unknown) => string;
/** Two texts are the same when they are equal ignoring capital letters and spaces at both ends. */
export declare const pmSame: (text: string) => string;
/** A list: split at every semicolon, each item trimmed, empty items dropped. */
export declare const pmList: (value: unknown) => string[];
export declare function computePm(inputs: readonly PmInput[], title: unknown): PmResult;
/** "8 events, 5 factors, 6 actions: 2 open, 1 in progress, 2 done, 1 dropped": the three counts are always written ("1 event"); a status count of zero is left out and the part after the colon is left out when no action has a status word. */
export declare function pmCaption(result: PmResult): string;
