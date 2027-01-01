import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * doc.topicmap@1 (catalogue C128): one topic map as a page of authored text. A caption strip (t topics, m maps, i includes, x cross-references) stands on top. Under it the outline of the root map: a heading, the sentence that says how the
 * numbers were computed, and one row for each line of the outline (the root, the maps and the topics shown in full with their number, id, body, "also in n maps" and cross-reference chips, then the reuse, cycle and limit lines), each indented
 * 24 for each level. Under the outline the list of cycles, two tables (the order of the includes in each map, and the reuse of each topic) and the lists of what the outline does not show, the notes and what is not counted. The outline, the
 * tables, the lists and the checks come from computeTopicmap (the rules are in TOPICMAP-RULES.md); the picture only follows the includes the author wrote and counts. It publishes, converts and runs nothing. Every number is a fixed constant
 * or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-topicmap.md. Notes stand to the right.
 */
export declare function topicmap(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
