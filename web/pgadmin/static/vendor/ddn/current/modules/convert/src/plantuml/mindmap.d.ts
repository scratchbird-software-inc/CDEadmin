import { type ConversionResult, type Line, type Notes } from '../common.js';
import type { Context } from './common.js';
export interface OutlineNode {
    id: number;
    text: string;
    level: number;
    side?: 'left' | 'right';
    parent?: OutlineNode;
    line: number;
}
export interface Outline {
    nodes: OutlineNode[];
    root?: OutlineNode;
}
/**
 * Read the outline notation shared by mindmap and WBS: `*`, `+`, `-` repeated for the level (`**`, `++`, `--`), an optional
 * `<` or `>` direction, an optional `[#colour]`, `_` for no box, and `:text;` for text over several lines. Indented single
 * bullets (the Markdown form) take their level from indentation. Returns the nodes in source order.
 */
export declare function readOutline(lines: Line[], notes: Notes, kind: string): Outline;
export declare function fromPlantUmlMindmap(lines: Line[], context: Context): ConversionResult;
