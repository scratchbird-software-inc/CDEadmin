export type LoadBucket = 'day' | 'week' | 'month';
/** The most buckets one picture draws. */
export declare const MAX_BUCKETS = 60;
export interface LoadAssignmentInput {
    readonly key: string;
    readonly title: string;
    readonly from?: unknown;
    readonly to?: unknown;
    readonly amount?: unknown;
}
export interface LoadResourceInput {
    readonly key: string;
    readonly title: string;
    readonly capacity?: unknown;
    readonly unit?: unknown;
    readonly daysOff?: unknown;
    readonly weekdays?: unknown;
    readonly assignments: readonly LoadAssignmentInput[];
}
/** The options `count` (`full` or `prorate`) and `calendar` (`none` or `business`), as written. */
export interface LoadMode {
    readonly count?: unknown;
    readonly calendar?: unknown;
}
/** `incomplete` marks something that is only missing (a capacity, a date, an amount, a resource): a warning while the file is a draft, an error in a review. */
export interface LoadIssue {
    readonly code: 'SBN-LOAD-OVER' | 'SBN-LOAD-DATES' | 'SBN-LOAD-RANGE';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export type LoadStatus = 'ok' | 'invalid' | 'outside';
export interface LoadAssignment {
    readonly key: string;
    readonly title: string;
    readonly status: LoadStatus;
    readonly from?: number;
    readonly to?: number;
    /** Hundredths of a unit per bucket. */
    readonly amount?: number;
    /** The first and last bucket (index) the assignment touches, after clipping to the range; only when status is `ok`. */
    readonly first?: number;
    readonly last?: number;
    readonly lane?: number;
}
export interface LoadResource {
    readonly key: string;
    readonly title: string;
    /** Hundredths of a unit per bucket; undefined when missing or invalid. */
    readonly capacity?: number;
    readonly unit?: string;
    readonly assignments: readonly LoadAssignment[];
    /** The load of each bucket, in hundredths. */
    readonly loads: readonly number[];
    /** The capacity of each bucket in hundredths: the capacity, or less on a calendar; empty without a capacity. */
    readonly capacities: readonly number[];
    /** On a calendar: the buckets with no working day for this resource. */
    readonly off: readonly boolean[];
    readonly lanes: number;
}
export interface LoadBucketSpan {
    readonly start: number;
    readonly end: number;
}
export interface LoadResult {
    readonly issues: readonly LoadIssue[];
    readonly bucket: LoadBucket;
    readonly count: 'full' | 'prorate';
    readonly calendar: 'none' | 'business';
    readonly buckets: readonly LoadBucketSpan[];
    readonly resources: readonly LoadResource[];
    /** Assignments that are under no resource. */
    readonly loose: readonly {
        readonly key: string;
        readonly title: string;
    }[];
    readonly rangeStart?: number;
    readonly rangeEnd?: number;
}
/** The Monday on or before a day (1970-01-01 was a Thursday). */
export declare function weekStart(day: number): number;
/** The first day of the month that holds a day. */
export declare function monthStart(day: number): number;
export declare function bucketStart(day: number, bucket: LoadBucket): number;
/** Hundredths from a number written by the author (at least 0), or undefined. */
export declare function hundredths(value: unknown): number | undefined;
/** Hundredths written as a number: whole when whole, else with the hundredths, trailing zero dropped (4050 is 40.5, 4005 is 40.05). */
export declare function formatUnits(h: number): string;
export declare function computeLoad(resourceInputs: readonly LoadResourceInput[], looseInputs: readonly {
    readonly key: string;
    readonly title: string;
}[], bucketText: unknown, startText: unknown, endText: unknown, mode?: LoadMode): LoadResult;
