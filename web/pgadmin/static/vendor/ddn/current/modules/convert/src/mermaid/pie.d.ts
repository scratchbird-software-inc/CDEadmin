import { Names, Notes, Writer, type ConversionResult, type Line } from '../common.js';
/** One data record of a chart: a title and its named fields (written under `metadata.x_record`). */
export interface ChartRow {
    readonly title: string;
    readonly fields: Record<string, string | number>;
}
/** Write the data records and the chart view that selects them. `options` are the view's projection options. */
export declare function writeChart(out: Writer, names: Names, spec: {
    profile: string;
    viewName: string;
    title?: string;
    legendNone?: boolean;
    rows: readonly ChartRow[];
    options: Record<string, unknown>;
}): void;
/** Split a comma-separated list, keeping commas inside double or single quotes. */
export declare function splitList(text: string): string[];
/** A finite number from source text, or undefined. */
export declare function toNumber(text: string): number | undefined;
export declare function pie(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
