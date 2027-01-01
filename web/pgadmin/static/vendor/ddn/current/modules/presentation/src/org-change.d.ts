import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * org.change@1 (catalogue C121): one organisation change. The title of the view is the change. Under it a caption strip (g groups, i impacts, c concerns, v interventions, o outcomes) and one line that says the values are the author's.
 * Then five tables of fixed widths (a column is made wider only by a word that does not fit): the groups with their impacts, the concerns with the interventions linked to them, the interventions with their status, the outcomes
 * with the difference after minus before, and the counts of the interventions by status with the concerns that no intervention is linked to (a fact, not a verdict). Under that the lists of notes and of what is written but not drawn.
 * The model, the counts and the checks come from computeOrgChange (the rules are in ORG-CHANGE-RULES.md); nothing is scored, ranked or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each
 * program can compute the same picture: the arithmetic is in rendering-org-change.md. Notes stand to the right.
 */
export declare function orgChange(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
