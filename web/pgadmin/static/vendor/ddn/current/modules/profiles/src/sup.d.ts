export declare const SUP_KINDS: readonly ["commitment", "issue", "handoff"];
export declare const SUP_STATUSES: {
    readonly commitment: readonly ["open", "delivered", "accepted", "disputed"];
    readonly issue: readonly ["open", "resolved", "withdrawn"];
};
export declare const SUP_AGREED: readonly ["both", "buyer", "supplier", "none"];
export interface SupInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly party?: unknown;
    readonly raised?: unknown;
    readonly from?: unknown;
    readonly to?: unknown;
    readonly commitment?: unknown;
    readonly due?: unknown;
    readonly time?: unknown;
    readonly status?: unknown;
    readonly evidence?: unknown;
    readonly agreed?: unknown;
    readonly note?: unknown;
}
export type SupCode = 'DDN-SUP-RECORD' | 'DDN-SUP-KIND' | 'DDN-SUP-STATUS' | 'DDN-SUP-AGREED' | 'DDN-SUP-PARTY' | 'DDN-SUP-COMMITMENT' | 'DDN-SUP-DISPUTED' | 'DDN-SUP-EVIDENCE' | 'DDN-SUP-DUPLICATE' | 'DDN-SUP-EMPTY';
/** `incomplete` marks something that is only missing (the record name, a party name, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface SupIssue {
    readonly code: SupCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
/** One entry: `number` counts within its kind from 1 (C1, I1, H1); `concern` is the Concerns text (the matched commitment as "C2 id", else the text as written); `known` says that the status is one of the fixed words for the kind; `agreed` is the word as written and `ticks` says which sides are ticked (buyer, supplier). */
export interface SupEntry {
    readonly key: string;
    readonly kind: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly who: readonly string[];
    readonly when: string;
    readonly status: string;
    readonly known: boolean;
    readonly concern: string;
    readonly evidence: string;
    readonly agreed: string;
    readonly ticks: readonly [boolean, boolean];
    readonly note: string;
}
export interface SupResult {
    readonly record: string;
    readonly buyer: string;
    readonly supplier: string;
    readonly commitments: readonly SupEntry[];
    readonly issues: readonly SupEntry[];
    readonly handoffs: readonly SupEntry[];
    readonly others: readonly SupEntry[];
    readonly counts: readonly (readonly [string, number])[];
    readonly both: number;
    readonly problems: readonly SupIssue[];
}
export declare function computeSup(inputs: readonly SupInput[], options: {
    readonly record?: unknown;
    readonly buyer?: unknown;
    readonly supplier?: unknown;
}): SupResult;
/** "5 commitments, 4 issues, 4 handoffs: open 2, delivered 1, issue open 2; 2 confirmed by both": the three counts are always written ("1 commitment"); a status count of zero is left out; the part after the colon is "k confirmed by both" alone when no entry has a status word. */
export declare function supCaption(r: SupResult): string;
