import type { Json, Primitive } from '@ddn/types';
/**
 * The shared grid: settings (`projection.options.grid`), sizes and alignment. Lengths are written at the base font size of 16 and are multiplied by the view's `font_size / 16`.
 * Specified in standard/presentation/rendering-grid.md.
 */
/** What the grid needs of a host: the width of a text at a size and weight (a DataScene, or a plain function of the table view). */
export interface Measurer {
    measure(text: string, size?: number, weight?: number): number;
}
export type Align = 'left' | 'center' | 'right' | 'justify';
export type VAlign = 'top' | 'middle' | 'bottom';
export interface Size {
    mode: 'fixed' | 'auto' | 'fill';
    value: number;
    min: number;
    max: number;
    weight: number;
}
export interface GridFont {
    size?: number;
    weight?: number;
    color?: string;
    family?: string;
}
export type ColumnKind = 'text' | 'hierarchy' | 'progress_ring' | 'percent';
export interface GridColumn {
    width?: Size;
    align?: Align;
    valign?: VAlign;
    wrap?: boolean;
    background?: string;
    title?: string;
    kind?: ColumnKind;
    field?: string;
}
export interface Hierarchy {
    parent: string;
    indent: number;
    marker: 'triangle' | 'none';
    summary: boolean;
    collapsed: string[];
}
export interface GridRow {
    height?: Size;
    background?: string;
}
export interface GridCell {
    align?: Align;
    valign?: VAlign;
    background?: string;
    color?: string;
    rowspan?: number;
    colspan?: number;
}
export interface GridHead {
    font: GridFont;
    background?: string;
    align: Align;
    valign: VAlign;
    borderColor: string;
    borderWidth: number;
    borderDash?: string;
    borderNone: boolean;
}
export interface Grid {
    width: Size | undefined;
    maxWidth: number;
    columnWidth: Size;
    rowHeight: Size;
    wrap: boolean;
    overflow: 'ellipsis' | 'clip';
    maxLines: number;
    /** The padding of a cell on each side (section 5 of rendering-grid.md, scaled). */
    padL: number;
    padR: number;
    padT: number;
    padB: number;
    /** The dash of the outline and of the rules: an SVG dash array such as `6 3`, or none for a solid line. */
    borderDash?: string;
    /** `none`: the outlines and the rules between cells are not drawn. */
    borderNone: boolean;
    lineHeight: number | undefined;
    gapX: number;
    gapY: number;
    font: GridFont;
    align: Align;
    valign: VAlign;
    borderColor: string;
    borderWidth: number;
    stripeEven?: string;
    stripeOdd?: string;
    alignSet: boolean;
    valignSet: boolean;
    header: GridHead & {
        height: Size;
        visible: boolean;
    };
    rowHeader: GridHead;
    rowHeaderWidth: Size;
    columns: Map<number, GridColumn>;
    /** The columns as written, in order (a gantt chart shows them in this order, binding each to its `field`). */
    ordered: GridColumn[];
    hierarchy?: Hierarchy;
    fields: Map<string, GridColumn>;
    rows: Map<number, GridRow>;
    cells: Map<string, GridCell>;
    positional: Map<string, GridCell>;
}
export declare const AUTO_COLUMN: Size;
export declare const AUTO_ROW: Size;
/** Read `projection.options.grid` (section 2 of rendering-grid.md). Returns the grid, or the message of the first thing wrong. */
export interface GridDefaults {
    padding: number | {
        x: number;
        y: number;
    };
    gap: number;
    rowMin: number; /** The least width of an automatic column (48 when not given). */
    colMin?: number;
    align?: Align;
    valign?: VAlign;
    lineHeight?: number;
    headFont?: GridFont;
    rowHeaderFont?: GridFont;
    borderColor?: string;
    borderWidth?: number;
    maxLines?: number;
}
export declare function readGrid(raw: unknown, s: number, defaults: GridDefaults): Grid | string;
/** One panel's need across the tracks it covers: `natural` is its widest unwrapped piece of text, `word` its widest word, each plus the padding. */
export interface TrackNeed {
    column: number;
    colspan: number;
    natural: number;
    word: number;
}
/**
 * Section 3 of rendering-grid.md: the width of every track. `specs[i]` is the size of track i, `target` the width the grid must have (a fixed `width`, or the available width
 * for `fill`) or undefined, `maxWidth` the widest the grid may be.
 */
export declare function trackWidths(specs: readonly Size[], needs: readonly TrackNeed[], gap: number, target: number | undefined, maxWidth: number): number[];
/** Cut a line to `width` with a closing ellipsis (or, with `keepEnd`, make sure it ends with one). */
export declare function ellipsize(scene: Measurer, text: string, width: number, size: number, keepEnd?: boolean, weight?: number): string;
/** One line of text in a box `x .. x + width`: left, centred, right or justified (the words spread so that the line fills the width; not the last line of a paragraph). */
export declare function alignedLine(scene: Measurer, text: string, x: number, width: number, align: Align, last: boolean, baseline: number, size: number, style?: Record<string, Json>, weight?: number, make?: (text: string, x: number, y: number, size: number, style: Record<string, Json>) => Primitive): Primitive[];
/** The lines of a text in a cell `width` wide (rendering-grid.md, section 4): wrapped, or one line cut with an ellipsis; at most `maxLines`. A line fits when it is no wider than the cell plus a thousandth. */
export declare function fitLines(scene: Measurer, grid: Pick<Grid, 'wrap' | 'overflow' | 'maxLines'>, text: string, space: number, size: number, weight?: number): string[];
/** The widest line of a text written on one line per paragraph, and its widest word. */
export declare function textNeeds(scene: Measurer, text: string, size: number, weight: number): {
    natural: number;
    word: number;
};
/** A cell of a grid of rows and columns (a table, a matrix): its place, its merge, its text and the font it is drawn in. */
export interface TableCell {
    row: number;
    column: number;
    rowspan: number;
    colspan: number;
    text: string;
    size: number;
    weight: number;
    lineHeight: number;
    wrap?: boolean;
    indent?: number;
}
export interface TableLayout {
    widths: number[];
    heights: number[];
    lines: string[][];
}
export interface TableSpec {
    columns: number;
    rows: number;
    cells: readonly TableCell[];
    specs: readonly Size[];
    rowSpec: (row: number) => Size;
    target: number | undefined;
    padL: number;
    padR: number;
    padT: number;
    padB: number;
    gapX: number;
    gapY: number;
    minHeight?: number;
}
/** The stroke of the outline of a cell, and its paint (the width and the dash): `none` is no stroke. */
export declare const outlineColour: (grid: Grid) => string;
export declare const outlinePaint: (grid: Grid) => Record<string, number | string>;
/** The paint of the rule under a heading (`header.border`). */
export declare const rulePaint: (head: GridHead) => Record<string, number | string>;
/** Sections 3 and 5 of rendering-grid.md for a grid of cells: the width of every column and the height of every row, and the lines of every cell. */
export declare function layoutTable(scene: Measurer, grid: Grid, spec: TableSpec): TableLayout;
/** What belongs to the gantt chart alone: a column kind or a hierarchy (rendering-grid.md, section 14). */
export declare const ganttOnly: (grid: Pick<Grid, "ordered" | "hierarchy">) => boolean;
export declare const GANTT_ONLY = "A column kind and a hierarchy belong to timeline.gantt@1.";
