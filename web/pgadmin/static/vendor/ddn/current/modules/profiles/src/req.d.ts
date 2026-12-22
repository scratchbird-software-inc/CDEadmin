export declare const REQ_KIND = "request";
export interface ReqInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly requester?: unknown;
    readonly owner?: unknown;
    readonly needs?: unknown;
    readonly provided?: unknown;
    readonly stage?: unknown;
    readonly evidence?: unknown;
    readonly note?: unknown;
}
export type ReqCode = 'DDN-REQ-BOARD' | 'DDN-REQ-STAGES' | 'DDN-REQ-STAGE' | 'DDN-REQ-KIND' | 'DDN-REQ-PROVIDED' | 'DDN-REQ-FULFILLED' | 'DDN-REQ-OWNER' | 'DDN-REQ-DUPLICATE' | 'DDN-REQ-EMPTY';
/** `incomplete` marks something that is only missing (the record name, the stages): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface ReqIssue {
    readonly code: ReqCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface ReqRow {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly requester: string;
    readonly owner: string;
    /** The needs items in the order written, each with whether a provided item matches it. */
    readonly needs: readonly {
        readonly text: string;
        readonly provided: boolean;
    }[];
    /** The provided items that match no needs item, in the order written. */
    readonly extras: readonly string[];
    /** The number of needs items that are provided (p). The number of needs items is needs.length (n). */
    readonly provided: number;
    readonly stage: string;
    /** The position of the stage in the stages from 0, or -1 when it is missing or not one of the stages. */
    readonly stageIndex: number;
    readonly evidence: string;
    readonly note: string;
}
export interface ReqResult {
    readonly stages: readonly string[];
    readonly rows: readonly ReqRow[];
    readonly counts: readonly number[];
    readonly issues: readonly ReqIssue[];
}
export declare function computeReq(inputs: readonly ReqInput[], board: unknown, stagesText: unknown): ReqResult;
/** "6 requests: received 1, information needed 2, in progress 2, fulfilled 1": each stage name as written in req_stages followed by its count, zero counts left out ("1 request"); a request with a missing or unknown stage is in the first number only. */
export declare function reqCaption(result: ReqResult): string;
