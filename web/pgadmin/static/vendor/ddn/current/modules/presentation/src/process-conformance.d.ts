import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * process.conformance@1 (catalogue C146): an event log replayed against a deterministic finite-state model, both written by the author. Under the heading (`Process: ` and the title of the view) stand a caption strip (states, steps, events,
 * cases and the number of cases with each result) and one line that says nothing is aligned or repaired. Then the model drawn as a small state diagram: every state a box of one size, the states of a rank in a column, the ranks from the left
 * (the rank of a state is its fewest steps from the initial state), a step as an arrow with its activity, the initial state marked by a dot and an arrow below it and a final state by a double border. Under it a table of the cases:
 * the case, its number of events, its trace (the activities in order), the result in the author's three words (conforms, first invalid event, incomplete) and the detail. The model, the replay and the checks come from computePconformance
 * (the rules are in PROCESS-CONFORMANCE-RULES.md); nothing is aligned, scored or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in
 * rendering-process-conformance.md. Notes stand to the right.
 */
export declare function processConformance(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
