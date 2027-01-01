import { type ConversionResult } from '../common.js';
import type { TextExport } from '../sbn-read.js';
import { type EventViewName } from './events.js';
export interface CsvEventsOptions {
    /** Which diagram type to write the events into (default: discovery). */
    readonly view?: EventViewName | string;
    /** Column names to use instead of the common ones: any of case, activity, time, start, resource. */
    readonly map?: Readonly<Record<string, string>>;
    /** The title of the view (default: "Event log"). */
    readonly title?: string;
}
export declare const CSV_COLUMNS: {
    readonly case: readonly ["case", "case id", "caseid", "case:concept:name", "case concept name", "case number", "case key", "trace", "trace id", "traceid", "process instance", "process instance id", "instance", "instance id", "ticket", "ticket id"];
    readonly activity: readonly ["activity", "activity name", "concept:name", "concept name", "event", "event name", "event type", "task", "task name", "step", "action", "operation"];
    readonly time: readonly ["timestamp", "time:timestamp", "time timestamp", "finish time", "finish", "finished", "end time", "end timestamp", "end", "end date", "complete time", "complete timestamp", "completion time", "complete", "completed", "datetime", "date time", "time", "date"];
    readonly start: readonly ["start time", "start timestamp", "start", "started", "start date", "begin time", "begin"];
    readonly resource: readonly ["resource", "org:resource", "org resource", "user", "actor", "performer", "employee", "owner", "agent"];
};
/** Split CSV text into rows of fields (RFC 4180 quoting; the delimiter is the comma, semicolon or tab that the header uses most). */
export declare function parseCsv(input: string): {
    rows: {
        line: number;
        fields: string[];
    }[];
    delimiter: string;
    unclosed: boolean;
};
/** Convert an event log in CSV (with a header row) to SBN. Never throws. */
export declare function fromCsvEvents(source: string, options?: CsvEventsOptions): ConversionResult;
/** Export the events of the first event-log view of SBN text as CSV: `case,activity,start,timestamp` (no start column when no event has a start). Never throws. */
export declare function toCsvEvents(sbn: string): TextExport;
