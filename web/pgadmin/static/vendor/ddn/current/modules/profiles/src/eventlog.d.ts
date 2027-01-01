/**
 * A small, fixed reading of an event log, shared by the process-analysis profiles (discovery, conformance, performance).
 * The caller passes plain event records (no diagram model): a case key, an activity name, a finish time `at`, an optional `start` time
 * and the event's authored position. Nothing is guessed: a time that cannot be read, a missing case key or a missing activity is reported
 * as an error on that event, and the event is left out of the traces. Times are `YYYY-MM-DD`, `YYYY-MM-DDTHH:MM` or `YYYY-MM-DDTHH:MM:SS`,
 * each optionally followed by `Z`; every time is read as UTC (a zone offset is not accepted). Events of one case are ordered by `at`,
 * then by authored position. Limits: 500 events, 60 cases, 30 distinct activities; events past a limit are reported, not read.
 */
export declare const EVENTLOG_MAX_EVENTS = 500, EVENTLOG_MAX_CASES = 60, EVENTLOG_MAX_ACTIVITIES = 30;
export interface LogEventInput {
    readonly id: string;
    readonly caseId: string;
    readonly activity: string;
    readonly at: string;
    readonly start?: string;
    readonly order: number;
}
export interface LogEvent {
    readonly id: string;
    readonly caseId: string;
    readonly activity: string;
    readonly at: number;
    readonly atText: string;
    readonly start?: number;
    readonly startText?: string;
    readonly order: number;
}
export type EventLogErrorCode = 'no-case' | 'no-activity' | 'bad-time' | 'bad-start' | 'start-after-finish' | 'limit-events' | 'limit-cases' | 'limit-activities';
export interface EventLogError {
    readonly code: EventLogErrorCode;
    readonly eventId: string;
    readonly message: string;
}
export interface LogCase {
    readonly id: string;
    readonly events: readonly LogEvent[];
    readonly trace: readonly string[];
    readonly first: number;
    readonly last: number;
    readonly elapsed: number;
}
export interface LogVariant {
    readonly trace: readonly string[];
    readonly cases: readonly string[];
    readonly count: number;
}
export interface EventLog {
    readonly cases: readonly LogCase[];
    readonly activities: readonly string[];
    readonly errors: readonly EventLogError[];
    readonly variants: readonly LogVariant[];
    readonly eventCount: number;
}
export type TimeResult = {
    readonly ok: true;
    readonly ms: number;
} | {
    readonly ok: false;
};
/** Read a time as milliseconds since 1970-01-01 UTC. A date that does not exist (for example 2025-02-30) or a clock past 23:59:59 is not read. */
export declare function parseTimestamp(text: string): TimeResult;
/** Write a length of time in words and numbers only, from the largest unit that fits: `2 d 3 h 5 min`, `45 min`, `30 s`, `0 s`. Seconds are shown only when the length is under one minute. */
export declare function formatDuration(ms: number): string;
/** Group events into cases, order them, and count the distinct activity sequences (variants). Variants are listed by count (most first), then by the authored position of their first case. */
export declare function buildEventLog(inputs: readonly LogEventInput[]): EventLog;
