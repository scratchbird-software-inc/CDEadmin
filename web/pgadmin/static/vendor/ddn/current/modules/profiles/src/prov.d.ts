export declare const PROV_KINDS: readonly ["entity", "activity", "agent", "relation"];
/** The fixed relation words with the kinds of their two ends (from, to): used activity to entity, generated entity to activity, derived entity to entity, attributed entity to agent, associated activity to agent, delegated agent to agent. */
export declare const PROV_TYPES: {
    readonly used: readonly ["activity", "entity"];
    readonly generated: readonly ["entity", "activity"];
    readonly derived: readonly ["entity", "entity"];
    readonly attributed: readonly ["entity", "agent"];
    readonly associated: readonly ["activity", "agent"];
    readonly delegated: readonly ["agent", "agent"];
};
export interface ProvInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly started?: unknown;
    readonly ended?: unknown;
    readonly type?: unknown;
    readonly from?: unknown;
    readonly to?: unknown;
    readonly role?: unknown;
    readonly time?: unknown;
    readonly note?: unknown;
}
export type ProvCode = 'DDN-PROV-RECORD' | 'DDN-PROV-KIND' | 'DDN-PROV-TYPE' | 'DDN-PROV-END' | 'DDN-PROV-KINDS' | 'DDN-PROV-SELF' | 'DDN-PROV-CYCLE' | 'DDN-PROV-DUPLICATE' | 'DDN-PROV-UNUSED' | 'DDN-PROV-EMPTY';
/** `incomplete` marks something that is only missing (the record name, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface ProvIssue {
    readonly code: ProvCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
/** `kind` is entity, activity or agent; `number` counts inside the kind in the order written. */
export interface ProvThing {
    readonly key: string;
    readonly kind: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly started: string;
    readonly ended: string;
    readonly note: string;
}
/** `from` and `to` are the texts as written; `fromAt` and `toAt` the index into `things` (the elements in the order written) or -1; `type` is the word as written (empty when none is written). */
export interface ProvRelation {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly type: string;
    readonly from: string;
    readonly to: string;
    readonly fromAt: number;
    readonly toAt: number;
    readonly role: string;
    readonly time: string;
    readonly note: string;
}
export interface ProvResult {
    readonly record: string;
    readonly things: readonly ProvThing[];
    readonly relations: readonly ProvRelation[];
    readonly others: readonly {
        readonly key: string;
        readonly title: string;
        readonly kind: string;
    }[];
    readonly counts: Readonly<Record<string, number>>;
    readonly problems: readonly ProvIssue[];
}
export declare function computeProv(inputs: readonly ProvInput[], options: {
    readonly record?: unknown;
}): ProvResult;
/** "4 entities, 3 activities, 3 agents, 10 relations: used 3, generated 2": the singular words for one; one count for each relation type in the order used, generated, derived, attributed, associated, delegated (zero counts left out; no colon when there is none). */
export declare function provCaption(r: ProvResult): string;
