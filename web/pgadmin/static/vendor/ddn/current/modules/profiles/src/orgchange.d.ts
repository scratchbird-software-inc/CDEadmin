/**
 * org.change@1 (catalogue C121): the groups, the impacts, the concerns, the interventions, the links between them, the outcomes and the checks of one organisation change, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: elements with a kind (group, impact, concern, intervention, outcome) and `addresses` connectors from an intervention to a concern; the change itself is the title of the view.
 * The only derived values are counts, the difference after minus before of each outcome, and the list of concerns that no intervention is linked to (stated as a fact). Nothing is scored and no success is decided.
 * The rules are in standard/codex/ORG-CHANGE-RULES.md.
 */
export declare const ORGCHANGE_KINDS: readonly ["group", "impact", "concern", "intervention", "outcome"];
export declare const ORGCHANGE_STATUSES: readonly ["planned", "in-progress", "done", "dropped"];
export type OrgChangeKind = (typeof ORGCHANGE_KINDS)[number];
export interface OrgChangeNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly group?: unknown;
    readonly raisedBy?: unknown;
    readonly owner?: unknown;
    readonly due?: unknown;
    readonly status?: unknown;
    readonly measure?: unknown;
    readonly unit?: unknown;
    readonly before?: unknown;
    readonly after?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface OrgChangeLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly note?: unknown;
}
export type OrgChangeCode = 'SBN-ORGCHANGE-CHANGE' | 'SBN-ORGCHANGE-KIND' | 'SBN-ORGCHANGE-GROUP' | 'SBN-ORGCHANGE-IMPACT' | 'SBN-ORGCHANGE-CONCERN' | 'SBN-ORGCHANGE-INTERVENTION' | 'SBN-ORGCHANGE-OUTCOME' | 'SBN-ORGCHANGE-LINK' | 'SBN-ORGCHANGE-OUTSIDE' | 'SBN-ORGCHANGE-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface OrgChangeIssue {
    readonly code: OrgChangeCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface OrgChangeImpact {
    readonly key: string;
    readonly text: string;
    readonly note: string;
}
export interface OrgChangeGroup {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    readonly impacts: readonly OrgChangeImpact[];
}
export interface OrgChangeConcern {
    readonly key: string;
    readonly title: string;
    readonly raisedBy: string;
    readonly note: string; /** Indexes into `interventions`, in the order the links are written. */
    readonly interventions: readonly number[];
}
export interface OrgChangeIntervention {
    readonly key: string;
    readonly title: string;
    readonly owner: string;
    readonly due: string;
    readonly status: string;
    readonly statusWritten: string;
    readonly counted: boolean;
    readonly note: string;
    /** The number of concerns it is linked to. */ readonly addresses: number;
}
/** An outcome as drawn: each number as written (a missing one is ''), `beforeRead` and `afterRead` whether it is a number, `diff` the signed difference after minus before ('' unless both are read). */
export interface OrgChangeOutcome {
    readonly key: string;
    readonly title: string;
    readonly measure: string;
    readonly unit: string;
    readonly before: string;
    readonly beforeRead: boolean;
    readonly after: string;
    readonly afterRead: boolean;
    readonly diff: string;
    readonly note: string;
}
export interface OrgChangeLink {
    readonly key: string;
    readonly intervention: number;
    readonly concern: number;
    readonly note: string;
}
export interface OrgChangeResult {
    readonly change: string;
    readonly groups: readonly OrgChangeGroup[];
    readonly concerns: readonly OrgChangeConcern[];
    readonly interventions: readonly OrgChangeIntervention[];
    readonly outcomes: readonly OrgChangeOutcome[];
    readonly links: readonly OrgChangeLink[];
    readonly impacts: number;
    /** Counts of the counted interventions by status in the order of ORGCHANGE_STATUSES, and their total. */
    readonly counts: readonly number[];
    readonly total: number;
    /** Indexes into `concerns` of the concerns that no intervention is linked to. */ readonly unaddressed: readonly number[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly OrgChangeIssue[];
}
/** "2 groups, 5 impacts, 4 concerns, 5 interventions, 3 outcomes" ("1 group", "1 impact", "1 concern", "1 intervention", "1 outcome"). */
export declare const orgChangeCaption: (g: number, i: number, c: number, v: number, o: number) => string;
/** A number as the author may write it: an optional minus sign, digits and an optional decimal part. */
export declare const orgChangeReadNumber: (v: string) => number | undefined;
/** A number as written in the picture: rounded to two decimals, a half rounded up, without trailing zeros. */
export declare const orgChangeNumber: (n: number) => string;
/** The difference after minus before as written: a plus sign when it is above zero, the minus sign of the number when it is below, `0` when it is zero after rounding. */
export declare const orgChangeDifference: (before: number, after: number) => string;
export declare function computeOrgChange(nodesIn: readonly OrgChangeNodeInput[], linksIn: readonly OrgChangeLinkInput[], changeTitle: unknown): OrgChangeResult;
