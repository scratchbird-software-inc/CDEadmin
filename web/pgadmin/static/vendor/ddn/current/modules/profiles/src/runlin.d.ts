export declare const RUNLIN_KINDS: readonly ["dataset", "job", "run", "event"];
export declare const RUNLIN_STATES: readonly ["running", "completed", "failed", "aborted", "unknown"];
export declare const RUNLIN_TYPES: readonly ["start", "running", "complete", "fail", "abort", "other"];
export interface RunlinInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly job?: unknown;
    readonly state?: unknown;
    readonly started?: unknown;
    readonly ended?: unknown;
    readonly inputs?: unknown;
    readonly outputs?: unknown;
    readonly run?: unknown;
    readonly type?: unknown;
    readonly time?: unknown;
    readonly note?: unknown;
}
export type RunlinCode = 'DDN-RUNLIN-RECORD' | 'DDN-RUNLIN-KIND' | 'DDN-RUNLIN-STATE' | 'DDN-RUNLIN-TYPE' | 'DDN-RUNLIN-JOB' | 'DDN-RUNLIN-DATASET' | 'DDN-RUNLIN-RUN' | 'DDN-RUNLIN-EVENTSTATE' | 'DDN-RUNLIN-UNUSED' | 'DDN-RUNLIN-NOIO' | 'DDN-RUNLIN-DUPLICATE' | 'DDN-RUNLIN-EMPTY';
/** `incomplete` marks something that is only missing (the record name, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface RunlinIssue {
    readonly code: RunlinCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface RunlinThing {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly note: string;
}
/** `text` is the item as written; `at` is the index of the matched dataset, or -1. */
export interface RunlinUse {
    readonly text: string;
    readonly at: number;
}
/** `job` is the text as written, `jobAt` the index of the matched job or -1; `state` is the word as written (unknown when none is written). */
export interface RunlinRun extends RunlinThing {
    readonly job: string;
    readonly jobAt: number;
    readonly state: string;
    readonly started: string;
    readonly ended: string;
    readonly inputs: readonly RunlinUse[];
    readonly outputs: readonly RunlinUse[];
}
/** `run` is the text as written, `runAt` the index of the matched run or -1; `type` is the word as written (other when none is written). */
export interface RunlinEvent {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly run: string;
    readonly runAt: number;
    readonly type: string;
    readonly time: string;
    readonly note: string;
}
export interface RunlinResult {
    readonly record: string;
    readonly namespace: string;
    readonly jobs: readonly RunlinThing[];
    readonly datasets: readonly RunlinThing[];
    readonly runs: readonly RunlinRun[];
    readonly events: readonly RunlinEvent[];
    readonly unused: readonly number[];
    readonly others: readonly {
        readonly key: string;
        readonly title: string;
        readonly kind: string;
    }[];
    readonly counts: Readonly<Record<string, number>>;
    readonly problems: readonly RunlinIssue[];
}
export declare function computeRunlin(inputs: readonly RunlinInput[], options: {
    readonly record?: unknown;
    readonly namespace?: unknown;
}): RunlinResult;
/** "3 jobs, 6 runs, 6 datasets, 8 events: running 1, completed 2, failed 1": the singular words for one; one count for each run state in the order running, completed, failed, aborted, unknown (zero counts left out; no colon when there is none). */
export declare function runlinCaption(r: RunlinResult): string;
