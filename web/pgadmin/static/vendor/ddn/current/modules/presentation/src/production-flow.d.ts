import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * production.flow@1 (catalogue C153): one production or fulfilment plan. A caption strip (s steps, w work records, h handoffs) stands on top. Under it the steps stand left to right in the order written, each a column with a header (the step title),
 * its constraints in a small box (the type word, then the text) and its work records as cards, one under the other, each with a stripe and a fill of its status colour and its status also written as text. Handoffs are arrows between the headers
 * of two steps with their observed count: between neighbours (left to right) a straight arrow in the gap; every other handoff (backward, or skipping a step) a bracket over the steps. Under the columns a table counts the work records by status for
 * each step, with the work in progress (in-progress + blocked) and the handoff counts, and a last row for all steps. Under that the list of notes and the list of what is written but not drawn. The steps, the counts and the checks come from
 * computeProduction (the rules are in PRODUCTION-FLOW-RULES.md); nothing is scheduled, sequenced, optimised or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-production-flow.md. Notes stand to the right.
 */
export declare function productionFlow(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
