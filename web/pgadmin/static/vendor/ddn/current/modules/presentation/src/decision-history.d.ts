import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * decision.history@1 (catalogue C130): one decision history. A caption strip (d decisions, a alternatives, p approvals, s supersessions) stands on top, then the fixed note "A file you can edit is a record, not legal proof."
 * and, when there is a supersession, a line that says what the arrows mean. Under them the decisions stand one under the other in the order written, each a card with a number badge on a thin spine at the left, a stripe and a status
 * stamp of its status colour (the status is also written as a word), its date, its question, its alternatives (the chosen one marked with the word chosen), its rationale, its evidence as chips, its changes as a numbered list and its approvals
 * as a small table. Supersessions are brackets in a gutter at the right, each an arrow from the newer decision to the older one it supersedes. Under the cards a table of the decisions with their counts, the status counts, how the numbers
 * were computed, the plain checks, the notes and what is written but not drawn. The decisions, the counts and the checks come from computeDecision (the rules are in DECISION-HISTORY-RULES.md); nothing is run, published, signed,
 * graded or certified. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-decision-history.md. Notes stand to the right.
 */
export declare function decisionHistory(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
