import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * doc.explain@1 (catalogue C126): one explanation as a page layout of authored text. A header stands on top: the fixed words "Explanation: why, not how", the question, its optional text and a caption (s sections, e evidence items, l links).
 * Under it the concepts, rationales and alternatives stand one under the other in the order written, each a titled block with a kind label, its text and, for a rationale or an alternative with no evidence linked, the words "No evidence linked";
 * the evidence items linked to a block stand beside it as chips (the id, the statement, the source and, when written, the diagram as a dashed chip: text only, never opened). Evidence linked to no claim stands under the blocks.
 * Under them the evidence map (a table: one row for each rationale or alternative, one column for each evidence item, a last column with the number of links and a last row with the number of claims of each item), the checks, how the numbers were
 * computed, the notes and what is written but not drawn. Everything comes from computeExplain (the rules are in DOC-EXPLAIN-RULES.md); nothing is run, proved, graded or published. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-doc-explain.md.
 */
export declare function docExplain(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
