/**
 * check.sheet@1 (catalogue C065): the columns, the cells, the totals and the checks of one check sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option check_columns (the column labels, comma separated, as written), and the rows (objects, optionally with x_check.kind category,
 * a group, a note and counts of the form "Label:number, Label:number"). A sheet records what was written: it is not a spreadsheet (no formulas, no cell references), it never sorts, orders
 * by size, computes a percentage or an average, and never claims that an observer or a measurement was reliable. The only derived values are the total of each row, the total of each column,
 * the grand total (plain sums) and the caption "c categories, k columns, n observations". The rules are in standard/codex/CHECK-RULES.md.
 */
export declare const CHECK_KIND = "category";
export interface CheckRowInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly group?: unknown;
    readonly note?: unknown;
    readonly counts?: unknown;
}
export type CheckCode = 'DDN-CHECK-COLUMNS' | 'DDN-CHECK-COUNTS' | 'DDN-CHECK-DUPLICATE' | 'DDN-CHECK-KIND' | 'DDN-CHECK-EMPTY';
/** `incomplete` marks something that is only missing (the columns): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface CheckIssue {
    readonly code: CheckCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface CheckRow {
    readonly key: string;
    readonly title: string;
    /** The group text as written ('' when none). */
    readonly group: string;
    readonly note: string;
    /** For each column, the sum of the numbers written for it in this row; undefined when no number was written for the column. */
    readonly cells: readonly (number | undefined)[];
    /** The plain sum of the cells; undefined when the row has no number written at all. */
    readonly total: number | undefined;
    /** The counts parts that did not read, as written. */
    readonly notRead: readonly string[];
    /** The counts parts that read but name no column of the sheet, as written. */
    readonly offSheet: readonly string[];
}
export interface CheckResult {
    /** The column labels as drawn: the first spelling of each. */
    readonly columns: readonly string[];
    readonly rows: readonly CheckRow[];
    /** The plain sum of each column; undefined when no number was written in the column. */
    /** The labels of check_columns that repeat an earlier label (ignoring case), as written: they are not drawn as columns. */
    readonly repeated: readonly string[];
    readonly columnTotals: readonly (number | undefined)[];
    /** The plain sum of everything; undefined when no number was written on the sheet. */
    readonly grand: number | undefined;
    readonly issues: readonly CheckIssue[];
}
export declare const same: (text: string) => string;
export interface CheckCount {
    readonly label: string;
    readonly value: number; /** The part as written (trimmed). */
    readonly part: string;
}
export interface CheckParsed {
    readonly counts: readonly CheckCount[];
    readonly bad: readonly string[];
}
/** Parses a counts text "Label:number, Label:number": split at commas, each part split at its last colon, the label before it and the number after it. A part that is not of that form, or whose number is not a finite non-negative whole number (up to 9007199254740991), is returned in `bad` (as written) and left out. */
export declare function checkParseCounts(value: unknown): CheckParsed;
/** The labels of a check_columns text: split at the commas, trimmed, the empty parts left out, as written. */
export declare function checkParseColumns(value: unknown): string[];
export declare function computeCheck(rowsIn: readonly CheckRowInput[], columnsIn?: unknown): CheckResult;
/** "3 categories, 4 columns, 21 observations" ("1 category", "1 column", "1 observation" when the number is 1). n is the grand total (0 when nothing is counted). */
export declare const checkCaption: (categories: number, columns: number, observations: number) => string;
/** A count as drawn: the digits of the whole number. */
export declare const checkNumber: (value: number) => string;
/** The tally marks of a whole number n from 1 to 20: g = floor(n / 5) full groups and r = n mod 5 further single strokes. Geometry, relative to the left end `x0` of the block and its top `y0`. */
export declare const TALLY_HEIGHT = 16, TALLY_STROKE_GAP = 6, TALLY_GROUP_PITCH = 30, TALLY_OVERSHOOT = 3;
export interface TallyStroke {
    readonly x1: number;
    readonly y1: number;
    readonly x2: number;
    readonly y2: number;
}
export declare function tallyStrokes(n: number, x0: number, y0: number): TallyStroke[];
/** The width of the ink of the tally of n (1 to 20), measured from the left end of the first stroke `x0`: the last stroke or the end of the last diagonal. The diagonal overshoots to the left of its group by TALLY_OVERSHOOT. */
export declare function tallyWidth(n: number): number;
