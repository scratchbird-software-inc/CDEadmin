/**
 * incident.timeline@1 (catalogue C109): the order, the checks and the summary figures of an incident timeline, shared by the verifier and
 * the renderer. Everything comes from what the people involved wrote: entries with a time, a kind, who, a state and a runbook. Nothing is
 * inferred and no cause is asserted. The rules are in standard/codex/INCIDENT-RULES.md.
 *
 * A time is written `YYYY-MM-DDTHH:MM`, optionally with seconds (and a fraction) and an offset (`Z` or `+HH:MM`/`-HH:MM`); a space may stand
 * for the `T`. It is read by this module's own arithmetic (never by the machine's date functions, so the answer does not depend on the
 * machine's time zone). A time with an offset is a fixed instant; a time with none is read as if it were UTC, for ordering and for the minute
 * counts only: nothing is converted for display, and the text is always shown as written. (The date parser of the presentation package is not
 * used: that package imports this one.)
 */
export type IncidentKind = 'detected' | 'update' | 'hypothesis' | 'action' | 'mitigated' | 'resolved';
export type IncidentState = 'open' | 'confirmed' | 'rejected' | 'done';
export declare const INCIDENT_KINDS: readonly IncidentKind[];
/** The states each kind may have; the other kinds have none. */
export declare const INCIDENT_STATES: Readonly<Partial<Record<IncidentKind, readonly IncidentState[]>>>;
export interface IncidentEntryInput {
    readonly key: string;
    readonly title: string;
    readonly time?: unknown;
    readonly kind?: unknown;
    readonly who?: unknown;
    readonly state?: unknown;
    readonly runbook?: unknown;
}
/** `incomplete` marks something that is only missing (a time, a kind): a warning while the file is a draft, an error in a review. */
export interface IncidentIssue {
    readonly code: 'DDN-INCIDENT-TIME' | 'DDN-INCIDENT-ORDER' | 'DDN-INCIDENT-KIND' | 'DDN-INCIDENT-STATE' | 'DDN-INCIDENT-NOBEGIN';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface IncidentEntry {
    readonly key: string;
    readonly title: string;
    /** The time as written (trimmed), or '' when none was written. */
    readonly timeText: string;
    /** Milliseconds since 1970-01-01T00:00Z; undefined when the time is missing or cannot be read. */
    readonly instant?: number;
    /** The kind when it is one of the six; otherwise undefined, with `kindText` holding what was written ('' when nothing). */
    readonly kind?: IncidentKind;
    readonly kindText: string;
    readonly who: string;
    /** The state when it is valid for the kind; otherwise undefined. */
    readonly state?: IncidentState;
    readonly runbook: string;
}
export interface IncidentSummary {
    /** All the entries, including those whose time cannot be read. */
    readonly count: number;
    /** Whole minutes (rounded down) from the first detected entry to the first mitigated, and to the first resolved; undefined (n/a) when either is missing, unreadable, or earlier than the detected one. */
    readonly toMitigated?: number;
    readonly toResolved?: number;
    readonly openActions: number;
    readonly openHypotheses: number;
}
export interface IncidentResult {
    /** The entries in the order they are drawn: those with a readable time by time (ties in the order written), then the others in the order written. */
    readonly entries: readonly IncidentEntry[];
    readonly summary: IncidentSummary;
    readonly issues: readonly IncidentIssue[];
}
/** The instant (milliseconds since 1970-01-01T00:00Z) of a written date and time, or undefined when it cannot be read. */
export declare function parseIncidentTime(value: unknown): number | undefined;
/** The kind, or undefined when it is not one of the six. */
export declare function incidentKind(value: unknown): IncidentKind | undefined;
export declare function computeIncident(inputs: readonly IncidentEntryInput[]): IncidentResult;
