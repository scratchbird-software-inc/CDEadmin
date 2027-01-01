import type { Bounds } from '@sbn/types';
import { type LocatedRecord, type DataRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * wardley.map@1 (catalogue C021): one Wardley map. A caption strip (n needs, c components, d dependencies, m movements) stands on top. Under it the plot: four vertical bands at quarters of the evolution axis under the
 * headings Genesis, Custom, Product and Commodity, the user needs as boxes in a strip at the top of the plot at the evolution the author wrote, and the components as small circles with their title, each at the evolution the author
 * wrote and at the height of the visibility the author wrote (without one, the height worked out from the depth of the dependencies, the rule printed under the plot). Dependencies are lines from the thing that needs to the thing
 * needed; a movement is a dashed arrow from the component to the evolution the author wrote. Under the plot: the axis words, the two rule lines, a table of the elements, the list of dependencies, the notes and what is not drawn.
 * The values, the heights and the checks come from computeWardley (the rules are in WARDLEY-MAP-RULES.md). The bands are drawn at quarters and are not read from the position; nothing is recommended and no position is said to prove maturity.
 * Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-wardley-map.md. Notes of the drawing stand to the right.
 */
export declare const WARDLEY_BANDS: readonly ["Genesis", "Custom", "Product", "Commodity"];
export declare const WARDLEY_BAND_NOTE = "Bands are drawn at quarters; the position is the author's.";
export declare const WARDLEY_HEIGHT_RULE = "Height is the visibility the author wrote. Without one it is worked out from the dependencies: needs are at the top, and a component at level k of L levels (its longest chain of dependencies from a need) is at height 1 - k / (L + 1).";
export declare const WARDLEY_AXIS_TEXT = "Evolution (the author's number from 0 to 1)";
export declare const WARDLEY_COLUMNS: readonly ["Element", "Kind", "Evolution", "Height", "Moves to"];
export declare const WARDLEY_PLOT_W = 840, WARDLEY_COMP_H = 440, WARDLEY_GUTTER = 72;
export declare function wardleyMap(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
