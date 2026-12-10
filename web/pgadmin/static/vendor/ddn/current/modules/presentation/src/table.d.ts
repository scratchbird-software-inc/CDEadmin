/** Table geometry follows the source codex: percentages share, minima never disappear. */
export interface TableColumn {
    readonly id: string;
    readonly label?: string;
    readonly percentage?: number;
    readonly min_chars?: number;
    readonly max_chars?: number;
    readonly max_lines?: number;
    readonly alignment?: string;
    readonly format?: string;
    readonly visibility?: string;
}
export interface CellLayout {
    readonly value: string;
    readonly lines: readonly string[];
    readonly truncated: boolean;
    /** A word is wider than the width: it is kept whole on its own line (overflowing it), or cut with an ellipsis when `clipWords` was asked for. */
    readonly overflow?: boolean;
}
export interface TableLayout {
    readonly fits: boolean;
    readonly widths: readonly number[];
    readonly percentages: readonly number[];
    readonly rows: readonly {
        readonly cells: readonly CellLayout[];
        readonly height: number;
    }[];
    readonly height: number;
}
export declare function columnPercentages(columns: readonly TableColumn[]): number[];
export declare function wrapCell(value: unknown, width: number, measure: (text: string) => number, maxLines?: number, options?: {
    readonly clipWords?: boolean;
}): CellLayout;
/** The width of the widest word in a text (words are separated by white space; a line break counts as a space). */
export declare function longestWord(value: unknown, measure: (text: string) => number): number;
export declare function layoutTable(columns: readonly TableColumn[], rows: readonly (readonly unknown[])[], width: number, measure: (text: string) => number, options?: {
    minChars?: number;
    maxLines?: number;
    lineHeight?: number;
    header?: boolean;
    /** The table has a fixed size: a word wider than its column is cut with an ellipsis instead of overflowing. */
    clipWords?: boolean;
}): TableLayout;
