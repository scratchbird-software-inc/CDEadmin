/**
 * kano.model@1 (catalogue C068): the table, the categories, the counts and the checks of one Kano model record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option kano_table (the author's classification table, "functional/dysfunctional=category" parts separated by commas), features (containers) and
 * responses (objects with x_kano functional, dysfunctional, who, note). A record states what was written: a response is classified only by looking its pair up in the author's table; nothing infers a preference
 * from one answer, recommends what to build or applies a threshold or a coefficient. The only derived values are the category of each response, the six counts of each feature, its number of responses,
 * the most common category (only when exactly one category has the highest count) and the caption "f features, r responses". The rules are in standard/codex/KANO-RULES.md.
 */
export declare const KANO_ANSWERS: readonly ["like", "expect", "neutral", "tolerate", "dislike"];
export declare const KANO_CATEGORIES: readonly ["attractive", "one-dimensional", "must-be", "indifferent", "reverse", "questionable"];
export declare const KANO_FEATURE_KIND = "feature", KANO_RESPONSE_KIND = "response";
export interface KanoFeatureInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface KanoResponseInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly functional?: unknown;
    readonly dysfunctional?: unknown;
    readonly who?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export type KanoCode = 'DDN-KANO-TABLE' | 'DDN-KANO-ANSWER' | 'DDN-KANO-CELL' | 'DDN-KANO-KIND' | 'DDN-KANO-OUTSIDE' | 'DDN-KANO-DUPLICATE' | 'DDN-KANO-EMPTY';
/** `incomplete` marks something only missing (the table): a warning while the file is a draft, an error in a review. `error` marks a wrong value. An issue with no key belongs to the whole view. */
export interface KanoIssue {
    readonly code: KanoCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface KanoTable {
    /** The category of each cell written, by "functional/dysfunctional" (the first one written when a cell is written twice). */
    readonly cells: ReadonlyMap<string, string>;
    /** The parts that do not read or hold a word that is not a fixed word, as written. */
    readonly bad: readonly string[];
    /** The parts that write a cell again with a different category, as written (the first one is kept). */
    readonly repeated: readonly string[];
    readonly written: boolean;
}
export interface KanoResponse {
    readonly key: string;
    readonly title: string;
    readonly who: string;
    readonly note: string;
    readonly functional: string;
    readonly dysfunctional: string;
    readonly category: string | undefined;
}
export interface KanoFeature {
    readonly key: string;
    readonly title: string;
    readonly note: string;
    /** The kind as written when it is not feature ('' otherwise): drawn as written. */
    readonly badKind: string;
    readonly responses: readonly KanoResponse[];
    /** The responses in each of the six categories, in the order of KANO_CATEGORIES. */
    readonly counts: readonly number[];
    /** "most common: category", "most common: tie", "most common: none" or "no responses". */
    readonly mostCommon: string;
}
export interface KanoResult {
    readonly table: KanoTable;
    readonly features: readonly KanoFeature[];
    /** Responses written outside every feature (not counted). */
    readonly outside: readonly KanoResponse[];
    /** Objects with a kind that is not response (not counted): title and kind as written. */
    readonly other: readonly {
        readonly title: string;
        readonly kind: string;
    }[];
    readonly issues: readonly KanoIssue[];
}
export declare const same: (text: string) => string;
/** Parses a kano_table text: parts separated by commas, each split at its last equals sign into a pair and a category, the pair split at the slash. Each word must be exactly one of the fixed words once its end spaces are removed. */
export declare function kanoParseTable(value: unknown): KanoTable;
export declare function computeKano(featuresIn: readonly KanoFeatureInput[], objectsIn: readonly KanoResponseInput[], tableIn?: unknown): KanoResult;
/** "4 features, 62 responses" ("1 feature", "1 response" when the number is 1). r counts the responses written inside features. */
export declare const kanoCaption: (features: number, responses: number) => string;
