import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * circular.returns@1 (catalogue C154): one returns record. A caption strip (p products, r reasons, d dispositions) stands on top. Under it the loop: five fixed stage boxes in a row (Product returned, Return reason, Assessment, Disposition, Recovery)
 * with an arrow from each to the next and a dashed arrow from the last back under the row to the first (next cycle); each box carries a count of what was written. Under the loop, three tables (the products, the counts and quantities by reason, the counts
 * and quantities by disposition), then the lists of assessments, recovery evidence, notes and what is not counted. The tables, the lists and the checks come from computeReturns (the rules are in CIRCULAR-RETURNS-RULES.md); the picture only
 * counts and adds what the author wrote, in one unit at a time, and never converts units or scores anything. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-circular-returns.md. Notes stand to the right.
 */
export declare function circularReturns(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
