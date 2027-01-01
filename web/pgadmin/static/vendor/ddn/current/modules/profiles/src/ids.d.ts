/**
 * bim.requirements@1 (catalogue C156): the specifications, their facets, the results and the checks of one set of information requirements, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: specifications (containers, in the order written), facets (objects inside a specification: the applicability side and the requirement side) and results
 * (objects outside every specification, supplied by the author or by a checker and never computed here). The only derived values are the counts and, for each result, passed = checked - failed.
 * Nothing is checked against a model: this is not an IFC engine and it does not read or write IDS files. The rules are in standard/codex/BIM-REQUIREMENTS-RULES.md.
 */
export declare const IDS_VERSIONS: readonly ["IFC2X3", "IFC4", "IFC4X3"];
export declare const IDS_SIDES: readonly ["applicability", "requirement"];
export declare const IDS_FACET_TYPES: readonly ["entity", "attribute", "classification", "property", "material", "partof"];
export declare const IDS_CARDINALITIES: readonly ["required", "optional", "prohibited"];
/** The words a facet type is drawn with. */
export declare const IDS_TYPE_LABELS: Readonly<Record<string, string>>;
/** Every parameter a facet may carry, and for each facet type the parameters it uses, in the order they are drawn (`required` ones must be written). */
export declare const IDS_PARAM_KEYS: readonly ["name", "value", "predefined_type", "system", "property_set", "data_type", "entity", "relation"];
export declare const IDS_PARAMS: Readonly<Record<string, readonly {
    readonly key: string;
    readonly required: boolean;
}[]>>;
/** At most this many specifications, facets on one side of one specification and results are drawn; more is an error and the rest is listed, not drawn. */
export declare const IDS_MAX_SPECS = 20, IDS_MAX_FACETS = 12, IDS_MAX_RESULTS = 60;
export interface IdsSpecInput {
    readonly key: string;
    readonly title: string;
    readonly x: Readonly<Record<string, unknown>>;
    readonly members: readonly string[];
}
export interface IdsObjectInput {
    readonly key: string;
    readonly title: string;
    readonly x: Readonly<Record<string, unknown>>;
    readonly members?: readonly string[];
}
export type IdsCode = 'SBN-IDS-KIND' | 'SBN-IDS-SPEC' | 'SBN-IDS-FACET' | 'SBN-IDS-CARDINALITY' | 'SBN-IDS-RESULT' | 'SBN-IDS-OUTSIDE' | 'SBN-IDS-LIMIT' | 'SBN-IDS-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface IdsIssue {
    readonly code: IdsCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
/** A facet as drawn: `head` is the first line of its card (the type word, and on the requirement side the cardinality in brackets), `pairs` the parameters as label and text, `stripe` the colour word. */
export interface IdsFacet {
    readonly key: string;
    readonly side: string;
    readonly type: string;
    readonly title: string;
    readonly head: string;
    readonly pairs: readonly (readonly [string, string])[];
    readonly stripe: string;
    readonly note: string;
}
export interface IdsSpec {
    readonly key: string;
    readonly title: string;
    readonly version: string;
    readonly versionRead: boolean;
    readonly identifier: string;
    readonly description: string;
    readonly applicability: readonly IdsFacet[];
    readonly requirements: readonly IdsFacet[];
    readonly results: number;
}
/** A result row as drawn: every number is a whole number that is not negative and `passed` is checked minus failed. */
export interface IdsRow {
    readonly key: string;
    readonly spec: string;
    readonly label: string;
    readonly checker: string;
    readonly checked: number;
    readonly failed: number;
    readonly passed: number;
}
export interface IdsResult {
    readonly specs: readonly IdsSpec[];
    readonly rows: readonly IdsRow[];
    readonly facetCount: number;
    readonly resultCount: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly IdsIssue[];
}
/** "2 specifications, 7 facets, 3 results" ("1 specification", "1 facet", "1 result"). */
export declare const idsCaption: (s: number, f: number, r: number) => string;
/** The label of a parameter: its key with a space for each underscore. */
export declare const idsParamLabel: (key: string) => string;
export declare function computeIds(specsIn: readonly IdsSpecInput[], objectsIn: readonly IdsObjectInput[]): IdsResult;
