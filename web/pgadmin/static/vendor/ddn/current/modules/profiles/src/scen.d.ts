/**
 * scen.board@1 (catalogue C022): the rows, the plain differences and the checks of one scenario board, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: columns (containers with x_scen kind baseline or scenario) holding entries (objects with x_scen kind assumption, measure
 * or narrative, a label, a value, an optional unit and a text). The only derived values are the difference of each scenario's supplied measure from the baseline's supplied measure
 * (scenario minus baseline, with an explicit sign, at most four decimals) and the caption counts. Nothing here assigns a probability, forecasts, ranks, scores or says that
 * a scenario is true or likely. The rules are in standard/codex/SCEN-RULES.md.
 */
export type ScenColumnKind = 'baseline' | 'scenario';
export type ScenEntryKind = 'assumption' | 'measure' | 'narrative';
export declare const SCEN_COLUMN_KINDS: readonly ScenColumnKind[];
export declare const SCEN_ENTRY_KINDS: readonly ScenEntryKind[];
export type ScenGroupId = 'assumption' | 'measure' | 'narrative' | 'other';
/** The heading of each row group, in the order the groups are drawn. */
export declare const SCEN_GROUPS: readonly {
    readonly id: ScenGroupId;
    readonly heading: string;
}[];
/** The row label of the one row of narratives. */
export declare const SCEN_NARRATIVE_ROW = "Narrative";
/** The title of the column that holds the entries no column holds. */
export declare const SCEN_LOOSE_TITLE = "No column";
export interface ScenColumnInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly owner?: unknown;
    readonly members: readonly string[];
}
export interface ScenEntryInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly label?: unknown;
    readonly value?: unknown;
    readonly unit?: unknown;
    readonly text?: unknown;
    readonly note?: unknown;
    readonly owner?: unknown;
}
export type ScenCode = 'DDN-SCEN-BASELINE' | 'DDN-SCEN-KIND' | 'DDN-SCEN-PARENT' | 'DDN-SCEN-NUMBER' | 'DDN-SCEN-UNIT' | 'DDN-SCEN-DUPLICATE' | 'DDN-SCEN-NARRATIVE' | 'DDN-SCEN-CHANGE';
/** `incomplete` marks something that is only missing (a kind, the baseline): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface ScenIssue {
    readonly code: ScenCode;
    readonly message: string;
    readonly key?: string;
    readonly incomplete?: boolean;
    readonly error?: boolean;
}
export interface ScenEntry {
    readonly key: string;
    readonly group: ScenGroupId;
    /** The row label: x_scen.label, else the element title. Empty for a narrative. */
    readonly label: string;
    /** The main text of the cell: the value as written (assumption, measure, other) or the story (narrative); with the unit after a measure value. */
    readonly text: string;
    readonly unit: string;
    /** The number of a measure, when its value is a finite number. */
    readonly number: number | undefined;
    readonly owner: string;
    readonly note: string;
}
export interface ScenColumn {
    readonly key: string;
    readonly title: string;
    /** The kind when it is baseline or scenario; undefined for a missing, unknown or misplaced kind and for the column of loose entries. */
    readonly kind: ScenColumnKind | undefined;
    /** "Baseline", "Scenario" or "" (no tag). */
    readonly tag: string;
    readonly owner: string;
    readonly note: string;
    /** True for the column that holds the entries no column holds. */
    readonly loose: boolean;
    /** The entries in the order written. */
    readonly entries: readonly ScenEntry[];
}
export interface ScenCell {
    /** The entries of this column on this row (one, except for the narrative row). */
    readonly entries: readonly ScenEntry[];
    /** For a measure cell in a scenario column: "+12", "-3.5", "0" or "-", with " ?" after it when the unit differs from the baseline's; otherwise undefined. */
    readonly difference: string | undefined;
}
export interface ScenRow {
    readonly group: ScenGroupId;
    readonly label: string;
    /** One cell per column, in the column order. */
    readonly cells: readonly ScenCell[];
}
export interface ScenResult {
    /** In the order written, then the loose column last when some entry is in no column. */
    readonly columns: readonly ScenColumn[];
    /** The groups that have at least one row, in the order of SCEN_GROUPS, each with its rows. */
    readonly groups: readonly {
        readonly id: ScenGroupId;
        readonly heading: string;
        readonly rows: readonly ScenRow[];
    }[];
    readonly scenarios: number;
    readonly assumptions: number;
    readonly measures: number;
    readonly issues: readonly ScenIssue[];
}
/** "3 scenarios, 4 assumptions, 2 measures" ("1 scenario", "1 assumption", "1 measure" when the number is 1). */
export declare const scenCaption: (scenarios: number, assumptions: number, measures: number) => string;
/** The difference of two supplied numbers, scenario minus baseline: an explicit sign, at most 4 decimals, trailing zeros removed, "0" when it is zero. */
export declare function scenDifference(scenario: number, baseline: number): string;
export declare function computeScen(columnsIn: readonly ScenColumnInput[], entriesIn: readonly ScenEntryInput[]): ScenResult;
