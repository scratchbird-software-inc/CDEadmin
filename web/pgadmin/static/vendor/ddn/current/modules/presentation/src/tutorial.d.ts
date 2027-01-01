import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * doc.tutorial@1 (catalogue C123): one tutorial as a page of authored text. A header (the title, the audience line, an optional note) and a caption strip (n steps, d with a diagram, m with no outcome) stand on top.
 * Under them come the step cards in the order of their order numbers: a numbered badge, the step title, the action ("Do"), the example state, the diagram as a chip and the expected outcome ("You should see"), joined
 * by short arrows. Under the cards come a table of the steps at a glance, the order check, a line saying how the counts were computed and what is not counted. Nothing is run, graded, tracked or certified, and a
 * diagram chip is only text: it is never opened. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-tutorial.md.
 */
export declare function docTutorial(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
