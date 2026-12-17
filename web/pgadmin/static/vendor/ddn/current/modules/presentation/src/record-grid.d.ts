import type { Json, Primitive } from '@ddn/types';
import { type DataRecord } from './model.js';
import type { TableColumn } from './table.js';
/** The two primitives the table view draws with (the view's own font): a rectangle and a text. */
export interface TableDraw {
    rect(bounds: {
        x: number;
        y: number;
        width: number;
        height: number;
    }, fill: string, stroke: string, width: number, dash?: string): Primitive;
    text(value: string, x: number, y: number, size: number, color: string, extra: Record<string, Json>): Primitive;
}
export interface RecordGrid {
    primitives: Primitive[];
    width: number;
    height: number;
    error?: string;
}
/**
 * A record table drawn as a grid (rendering-grid.md, section 10): the columns of the data, the header row, the rows, sized by the settings of `projection.options.grid`
 * (auto by default). The old column settings are read as grid settings: `percentage` is the weight of a `fill` column (and makes the table fill the width), `min_chars` and
 * `max_chars` bound an auto width, `max_lines` the lines of a cell, `alignment` the alignment of the column.
 */
export declare function recordTableGrid(columns: readonly TableColumn[], rows: readonly unknown[][], x: number, y: number, available: number, effective: DataRecord, measure: (value: string, size: number, font: string, weight?: number) => number, raw: unknown, draw: TableDraw): RecordGrid;
