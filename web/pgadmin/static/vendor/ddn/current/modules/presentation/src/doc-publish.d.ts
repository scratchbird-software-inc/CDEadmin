import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * doc.publish@1 (catalogue C129): one conditional publication plan. A caption strip (t topics, p profiles, r references) stands on top. Under it two tables: the matrix of the topics by profile (the topic, whether it is
 * required, its For and Variant words, and for each profile a cell that says in or out with the words of the rule that decided it) and the table of the profiles (audiences, variants, policy, how many topics are in, how many
 * required topics are lost, how many references are unresolved). Then the sections: how this was computed, one block for each profile (its resolved topics, its lost required topics and its reference problems), the references,
 * the notes and what is not drawn. The matrix, the lists and the checks come from computePublish (the rules are in DOC-PUBLISH-RULES.md); the picture only states what was written and what follows from the one rule.
 * Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-doc-publish.md. Notes stand to the right.
 */
export declare function docPublish(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
