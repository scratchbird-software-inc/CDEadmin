/**
 * process.discovery@1 (catalogue C145): the directly-follows graph, the start and end frequencies, the observed variants and the cases of one event log, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: events (objects with x_pdiscovery.kind event, a case, an activity and a finish time `at`, and optionally a `start` time and a note). The reading of the events (times, cases, order,
 * variants) is profiles/src/eventlog.ts, shared with the conformance and the performance profiles. The only derived values are counts (events of an activity, how often one activity directly followed another, cases that
 * began or ended at an activity, cases of a variant), shares of the cases in whole percent (a half rounded up) and the places of the activities in the graph (pdiscoveryLayout). Nothing is mined into a model, no BPMN is made,
 * no cause is looked for and nothing is judged: the picture says "Observed in this log; not a model of the process". The rules are in standard/codex/PROCESS-DISCOVERY-RULES.md.
 */
export declare const PDISCOVERY_KIND = "event";
export declare const PDISCOVERY_STATEMENT = "Observed in this log; not a model of the process";
export declare const PDISCOVERY_READING = "An arrow joins an activity to the one that came directly after it in a case; its number is how many times, a thicker line is more times, and a dashed line goes back to the activity itself or to one above it.";
export interface PdEventInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly case?: unknown;
    readonly activity?: unknown;
    readonly at?: unknown;
    readonly start?: unknown;
    readonly note?: unknown;
}
/** Something in the view that is not an event and is not a note of the drawing: a container (`what` container) or a relation (`what` relation). */
export interface PdStray {
    readonly key: string;
    readonly title: string;
    readonly what: 'container' | 'relation';
}
export type PdCode = 'SBN-PDISCOVERY-KIND' | 'SBN-PDISCOVERY-EVENT' | 'SBN-PDISCOVERY-OUTSIDE' | 'SBN-PDISCOVERY-SIMILAR' | 'SBN-PDISCOVERY-TIE' | 'SBN-PDISCOVERY-DUPLICATE' | 'SBN-PDISCOVERY-LIMIT' | 'SBN-PDISCOVERY-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface PdIssue {
    readonly code: PdCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface PdActivity {
    readonly name: string;
    readonly events: number;
    readonly starts: number;
    readonly ends: number;
}
/** An observed pair: `to` came directly after `from` in a case, `count` times. `from` and `to` are indexes into the activities (equal for an activity that followed itself). */
export interface PdEdge {
    readonly from: number;
    readonly to: number;
    readonly count: number;
}
export interface PdVariant {
    readonly id: string;
    readonly trace: readonly string[];
    readonly cases: readonly string[];
    readonly count: number;
    readonly share: string;
}
export interface PdCase {
    readonly id: string;
    readonly events: number;
    readonly variant: string;
    readonly first: string;
    readonly last: string;
}
export interface PdLayout {
    /** The row of each activity (0 at the top). */ readonly rank: readonly number[];
    /** For each edge, true when it goes back up (it closes a loop found by the walk) or stays on the activity (a self loop). */ readonly back: readonly boolean[];
    /** The activities of each row, by their index. */ readonly rows: readonly (readonly number[])[];
}
export interface PdResult {
    readonly activities: readonly PdActivity[];
    readonly edges: readonly PdEdge[];
    readonly variants: readonly PdVariant[];
    readonly cases: readonly PdCase[];
    readonly eventsRead: number;
    readonly layout: PdLayout;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly PdIssue[];
}
/** "5 cases, 31 events, 8 activities, 3 variants" ("1 case", "1 event", "1 activity", "1 variant"). */
export declare const pdiscoveryCaption: (cases: number, events: number, activities: number, variants: number) => string;
/** n of d as a whole percent, a half rounded up, by whole-number arithmetic (0% when d is 0): `3 of 8` is 38% (37.5). */
export declare const pdiscoveryPercent: (n: number, d: number) => string;
/**
 * The places of the activities in the graph. Rows run from top to bottom. The activities are walked depth first: the walk starts at the activities that began a case (in the order of the activities), then at every activity not
 * yet reached (in the order of the activities); from an activity the edges are taken in the order of the activity they lead to (the order of the edges when two lead to the same one). An edge that leads to an activity still being
 * walked (an activity that is above it on the current path, or the activity itself) is a back edge; every other edge is forward. The row of an activity is 0 when no forward edge leads to it, otherwise 1 more than the largest row
 * of the activities a forward edge leads from. Within a row the activities stand in the order of the activities.
 */
export declare function pdiscoveryLayout(activityCount: number, edges: readonly {
    readonly from: number;
    readonly to: number;
}[], starts: readonly number[]): PdLayout;
export declare function computeDiscovery(eventsIn: readonly PdEventInput[], strays?: readonly PdStray[]): PdResult;
