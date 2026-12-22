/**
 * tm.model@1 (catalogue C104): the assets, flows, boundaries, threats, badges and checks of one threat model, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options tm_checklist, tm_scope and tm_review, objects (assets and threats), containers (trust boundaries) and assoc connects (data flows), all with x_tm metadata.
 * The model records what was written: it never discovers a threat, never says that a system is secure or that a checklist is covered and never scores risk. The only derived values are the threat numbers, the
 * badges on each target, the boundaries each flow crosses and the caption counts. The rules are in standard/codex/TM-RULES.md.
 */
export declare const TM_STATUSES: readonly ["open", "mitigated", "accepted", "transferred"];
export interface TmItemInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly type?: unknown;
    readonly note?: unknown;
    readonly category?: unknown;
    readonly target?: unknown;
    readonly status?: unknown;
    readonly mitigations?: unknown;
    readonly evidence?: unknown;
    readonly members?: readonly string[];
}
export interface TmBoundaryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly members: readonly string[];
}
export interface TmFlowInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly name?: unknown;
    readonly data?: unknown;
    readonly protocol?: unknown;
}
export type TmCode = 'DDN-TM-CHECKLIST' | 'DDN-TM-KIND' | 'DDN-TM-STATUS' | 'DDN-TM-TARGET' | 'DDN-TM-FLOW' | 'DDN-TM-MITIGATION' | 'DDN-TM-EVIDENCE' | 'DDN-TM-NEST' | 'DDN-TM-DUPLICATE' | 'DDN-TM-EMPTY';
/** `incomplete` marks something only missing (the checklist, a status): a warning while drafting, an error in a review. `error` marks a wrong value. An issue with no key belongs to the whole view. */
export interface TmIssue {
    readonly code: TmCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface TmAsset {
    readonly key: string;
    readonly title: string;
    readonly type: string;
    readonly note: string; /** The boundaries it is inside, innermost first. */
    readonly chain: readonly string[];
}
export interface TmBoundary {
    readonly key: string;
    readonly title: string; /** 1 for a boundary outside every other, 2 inside one. */
    readonly depth: number;
    readonly parent: string | undefined; /** The assets and boundaries written directly inside it. */
    readonly members: readonly string[];
}
export interface TmFlow {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly name: string;
    readonly data: string;
    readonly protocol: string; /** The boundaries it crosses in the order the line meets them: the boundaries only the first asset is inside (innermost first), then those only the second is inside (outermost first). */
    readonly crossings: readonly string[];
}
export interface TmTarget {
    readonly type: 'asset' | 'boundary' | 'flow';
    readonly key: string;
}
export interface TmThreat {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly category: string;
    readonly target: string;
    readonly status: string;
    readonly mitigations: readonly string[];
    readonly evidence: string;
    readonly note: string;
    readonly matches: readonly TmTarget[];
}
export interface TmResult {
    readonly assets: readonly TmAsset[];
    readonly boundaries: readonly TmBoundary[];
    readonly flows: readonly TmFlow[];
    readonly threats: readonly TmThreat[];
    /** The numbers of the threats on each target, in order, by key. */
    readonly badges: ReadonlyMap<string, readonly number[]>;
    /** Elements and flows that are not read, as written. */
    readonly unread: readonly {
        readonly title: string;
        readonly why: string;
    }[];
    readonly issues: readonly TmIssue[];
}
/** The mitigations: split at every semicolon, each item trimmed, empty items dropped. */
export declare const tmItems: (value: unknown) => string[];
export declare function computeTm(itemsIn: readonly TmItemInput[], boundariesIn: readonly TmBoundaryInput[], flowsIn: readonly TmFlowInput[], checklist: unknown, known?: ReadonlySet<string>): TmResult;
/** "6 assets, 7 flows, 2 boundaries, 9 threats: 4 open, 3 mitigated, 1 accepted, 1 transferred": a count of zero is left out; a threat with another or no status is in the threat count only. */
export declare function tmCaption(result: TmResult): string;
