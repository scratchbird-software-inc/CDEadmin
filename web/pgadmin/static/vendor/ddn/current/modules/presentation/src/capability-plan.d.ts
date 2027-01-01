import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/** The sentence under the caption: every level and every gap in the picture is the author's. */
export declare const CAPABILITY_ASSESSMENT = "Author's assessment: the levels, the current and target levels and the gaps are as written by the author; nothing is scored or certified.";
/** The sentence under the table: how the two derived numbers are made. */
export declare const CAPABILITY_TABLE_RULE = "Gap is the position of the target minus the position of the current level in the scale; the action counts are of the actions whose status is read.";
/**
 * capability.plan@1 (catalogue C120): one capability development plan. A caption strip (c capabilities, e evidence items, a actions) and the sentence "Author's assessment" stand on top. Under them one panel for each capability in the order
 * written, all of one width: a header (the title), the description, a strip of the levels of the scale (the cells from the current level to the target are shaded and a marker row says where the current level and the target stand), a line
 * that writes the current level, the target and the gap (the position of the target minus the position of the current level), then two columns of cards: the evidence, and the actions with a stripe and a fill of their status colour and their
 * status also written as text. Under the panels a table gives the gap, the evidence count and the counts of actions by status for each capability and for all of them, then the notes and the list of what is written but not drawn. The scale, the gaps,
 * the counts and the checks come from computeCapability (the rules are in CAPABILITY-PLAN-RULES.md); nothing is scored, ranked, certified or judged, and a gap that is zero or negative is drawn like any other number. Every number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-capability-plan.md. Notes stand to the right.
 */
export declare function capabilityPlan(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
