export type LineageKind = 'source' | 'derived' | 'output';
export type LineageConfidence = 'declared' | 'observed' | 'inferred';
export declare const LINEAGE_KINDS: readonly LineageKind[];
export declare const LINEAGE_CONFIDENCES: readonly LineageConfidence[];
/** The line of an arrow by confidence: observed is solid, declared dashed, inferred dotted. A link with no confidence keeps the dash-and-dot pattern of the `derives` relation. */
export declare const LINEAGE_DASH: Readonly<Record<LineageConfidence, string>>;
export interface LineageDatasetInput {
    readonly key: string;
    readonly title: string;
}
/** `from` is the upstream (original) dataset, `to` the dataset derived from it; `extracted` and `confidence` are the raw values the author wrote. */
export interface LineageLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly extracted?: unknown;
    readonly confidence?: unknown;
}
/** `incomplete` marks something that is only missing (a confidence): a warning while the file is a draft, an error in a review. */
export interface LineageIssue {
    readonly code: 'DDN-LINEAGE-CYCLE' | 'DDN-LINEAGE-CONFIDENCE' | 'DDN-LINEAGE-DATE' | 'DDN-LINEAGE-ORPHAN';
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
}
export interface LineageResult {
    readonly issues: readonly LineageIssue[];
}
/** The kind of a dataset: `derived` when absent or not one of the three. */
export declare function lineageKind(value: unknown): LineageKind;
/** The confidence of a link, or undefined when absent or not one of the three. */
export declare function lineageConfidence(value: unknown): LineageConfidence | undefined;
/** The datasets that derive from one another: the groups of two or more that can each be reached from the others, and a dataset with a link to itself. Each is a list of keys in declaration order; the groups are in the order of their first member. */
export declare function lineageCycles(datasets: readonly LineageDatasetInput[], links: readonly LineageLinkInput[]): string[][];
export declare function computeLineage(datasets: readonly LineageDatasetInput[], links: readonly LineageLinkInput[]): LineageResult;
