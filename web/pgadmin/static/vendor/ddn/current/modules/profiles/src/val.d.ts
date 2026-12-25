export declare const VAL_KINDS: readonly ["stakeholder", "scenario"];
export declare const VAL_RESULTS: readonly ["not run", "passed", "failed", "inconclusive"];
export interface ValInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly concern?: unknown;
    readonly stakeholders?: unknown;
    readonly criteria?: unknown;
    readonly met?: unknown;
    readonly observed?: unknown;
    readonly result?: unknown;
    readonly note?: unknown;
}
export type ValCode = 'DDN-VAL-PLAN' | 'DDN-VAL-KIND' | 'DDN-VAL-RESULT' | 'DDN-VAL-STAKEHOLDER' | 'DDN-VAL-MET' | 'DDN-VAL-PASSED' | 'DDN-VAL-CRITERIA' | 'DDN-VAL-UNUSED' | 'DDN-VAL-DUPLICATE' | 'DDN-VAL-EMPTY';
/** `incomplete` marks something that is only missing (the plan name, the intended use, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface ValIssue {
    readonly code: ValCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface ValStakeholder {
    readonly key: string;
    readonly title: string;
    readonly concern: string;
}
/** One scenario: `who` holds the matched stakeholder titles (else the text as written); `criteria` the criteria in the order written, each with whether a met item matches it; `extras` the met items that match no criterion; `met` the number of criteria that are met (p); `known` says that the result is one of the four words. */
export interface ValScenario {
    readonly key: string;
    readonly number: number;
    readonly id: string;
    readonly title: string;
    readonly who: readonly string[];
    readonly criteria: readonly {
        readonly text: string;
        readonly met: boolean;
    }[];
    readonly extras: readonly string[];
    readonly met: number;
    readonly observed: string;
    readonly result: string;
    readonly known: boolean;
    readonly note: string;
}
export interface ValResult {
    readonly plan: string;
    readonly use: string;
    readonly stakeholders: readonly ValStakeholder[];
    readonly scenarios: readonly ValScenario[];
    readonly others: readonly {
        readonly key: string;
        readonly title: string;
        readonly kind: string;
    }[];
    readonly counts: readonly number[];
    readonly problems: readonly ValIssue[];
}
export declare function computeVal(inputs: readonly ValInput[], options: {
    readonly plan?: unknown;
    readonly use?: unknown;
}): ValResult;
/** "8 scenarios: not run 2, passed 3, failed 2, inconclusive 1; 4 stakeholders": one count for each result in the fixed order, written `name x`, zero counts left out ("1 scenario", "1 stakeholder"); a scenario with a missing or unknown result is in the first number only. */
export declare function valCaption(r: ValResult): string;
