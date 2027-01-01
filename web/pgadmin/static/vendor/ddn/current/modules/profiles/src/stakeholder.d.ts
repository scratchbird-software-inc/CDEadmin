/**
 * stakeholder.map@1 (catalogue C122): the stakeholders, their places on the grid, the relationships and the checks of one stakeholder map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: stakeholders (objects with x_stakeholder role, concerns, x, y and note) and relationships (assoc connectors with x_stakeholder type, direction and note), and four view
 * options (x_axis, y_axis, scale_min, scale_max). The numbers x and y are the AUTHOR'S assessment on the two dimensions the view names; they are never measured, inferred or treated as facts. The only derived values are
 * the counts, the place of each stakeholder on the grid (a linear mapping of the written number) and the number of relationships each stakeholder is an end of. No attitude is inferred and no quadrant is judged.
 * The rules, the order of the lists and the bounds are in standard/codex/STAKEHOLDER-MAP-RULES.md.
 */
export declare const STAKEHOLDER_KIND = "stakeholder", STAKEHOLDER_RELATION_KIND = "relation";
/** The default dimensions and scale, used when an option is not written (or not read). */
export declare const STAKEHOLDER_DEFAULTS: {
    readonly x_axis: "interest";
    readonly y_axis: "influence";
    readonly scale_min: 1;
    readonly scale_max: 5;
};
/** At most this many relationships between the same two stakeholders are drawn as lines; the others are in the table only. The scale has at most this many steps. */
export declare const STAKEHOLDER_MAX_LINES = 3, STAKEHOLDER_MAX_STEPS = 10;
export interface StakeholderInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly role?: unknown;
    readonly concerns?: unknown;
    readonly x?: unknown;
    readonly y?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface RelationInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly type?: unknown;
    readonly direction?: unknown;
    readonly note?: unknown;
}
export interface StakeholderOptions {
    readonly x_axis?: unknown;
    readonly y_axis?: unknown;
    readonly scale_min?: unknown;
    readonly scale_max?: unknown;
}
export type StakeholderCode = 'SBN-STAKEHOLDER-KIND' | 'SBN-STAKEHOLDER-NAME' | 'SBN-STAKEHOLDER-VALUE' | 'SBN-STAKEHOLDER-SCALE' | 'SBN-STAKEHOLDER-AXIS' | 'SBN-STAKEHOLDER-DUPLICATE' | 'SBN-STAKEHOLDER-RELATION' | 'SBN-STAKEHOLDER-TYPE' | 'SBN-STAKEHOLDER-DIRECTION' | 'SBN-STAKEHOLDER-LIMIT' | 'SBN-STAKEHOLDER-OUTSIDE' | 'SBN-STAKEHOLDER-EMPTY';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface StakeholderIssue {
    readonly code: StakeholderCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface StakeholderRow {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly role: string;
    readonly concerns: string;
    readonly note: string;
    /** The values in hundredths when they are read and inside the scale; undefined otherwise. */
    readonly x: number | undefined;
    readonly y: number | undefined;
    /** The values as the table draws them: the number written back, `not written`, `not read: text` or `4 (outside the scale)`. */
    readonly xText: string;
    readonly yText: string;
    /** The number of valid relationships this stakeholder is an end of (both ends counted when it is both). */
    readonly links: number;
    /** On the grid: the index of the stakeholder among those that share its place, and how many share it (1 and 1 when it stands alone); 0 and 0 when it is not placed. */
    readonly slot: number;
    readonly sharing: number;
}
export interface RelationRow {
    readonly key: string;
    readonly number: number;
    readonly from: number;
    readonly to: number;
    readonly type: string;
    readonly directed: boolean;
    readonly note: string;
    /** Which line of the pair it is (0, 1, 2) and how many lines the pair has (1 to 3); both -1 when it is not drawn as a line (more than three between one pair). */
    readonly slot: number;
    readonly lines: number;
}
export interface StakeholderResult {
    readonly xName: string;
    readonly yName: string;
    readonly min: number;
    readonly max: number;
    readonly stakeholders: readonly StakeholderRow[];
    readonly relations: readonly RelationRow[];
    /** The lines of the lists under the tables, in the order written. */
    readonly concerns: readonly string[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly StakeholderIssue[];
}
/** A value as whole hundredths: a number or a text of an optional minus sign, at most 6 digits, and at most 2 digits after the point; undefined otherwise. */
export declare const stakeholderValue: (v: unknown) => number | undefined;
/** Hundredths as text, without trailing zeros: 250 is 2.5, 400 is 4, -50 is -0.5. */
export declare const stakeholderFormat: (h: number) => string;
/** A whole number of the scale: a number or a text of an optional minus sign and at most 4 digits; undefined otherwise. */
export declare const stakeholderWhole: (v: unknown) => number | undefined;
/** "5 stakeholders, 6 relationships" ("1 stakeholder", "1 relationship"). */
export declare const stakeholderCaption: (stakeholders: number, relations: number) => string;
export declare function computeStakeholders(stakeholdersIn: readonly StakeholderInput[], relationsIn: readonly RelationInput[], options: StakeholderOptions): StakeholderResult;
