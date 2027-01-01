import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * stakeholder.map@1 (catalogue C122): one stakeholder map. A caption strip (n stakeholders, r relationships) stands on top. Under it two panels side by side: on the left the grid, a square plot whose two axes are the dimensions the view names
 * (x_axis and y_axis, default interest and influence) on one scale (scale_min to scale_max, default 1 to 5), with each stakeholder as a numbered disc at the place of the two numbers the author wrote, four corner labels that only say
 * high or low on each dimension, and the words "Author's assessment; not a measurement."; on the right the relationships, the stakeholders as numbered discs on a circle in the order written with a line for each relationship (an arrowhead
 * when it is directed, a badge R1, R2...). Under the panels a table of the stakeholders and their values, a table of the relationships, and the lists of concerns, notes and what is not drawn. The tables, the lists and the checks come from
 * computeStakeholders (the rules are in STAKEHOLDER-MAP-RULES.md); nothing is inferred, scored or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-stakeholder-map.md. Notes stand to the right.
 */
export declare function stakeholderMap(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
