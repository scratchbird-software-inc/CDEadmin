import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * doc.howto@1 (catalogue C124): one how-to document. A caption strip (p prerequisites, s steps, a alternatives) stands on top. Under it a goal banner, the prerequisite checklist (empty boxes: nothing is interactive), then the procedure:
 * numbered steps one under the other, joined by a spine of arrows, each a card with the action, an optional check line and an optional runbook chip (text that is never resolved). The alternatives of a step stand as side branches in a
 * second column to the right of the step they are used instead of, joined by a dashed arrow, each with its own short steps. Under the procedure a list of counts with its "how this was counted" line, the notes and what is written but not drawn.
 * The goal, the steps, the counts and the checks come from computeHowto (the rules are in DOC-HOWTO-RULES.md); nothing is run, ticked, graded or published. Every number is a fixed constant or the label estimate (graphLabelBounds),
 * so each program can compute the same picture: the arithmetic is in rendering-doc-howto.md. Notes stand to the right.
 */
export declare function docHowto(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
