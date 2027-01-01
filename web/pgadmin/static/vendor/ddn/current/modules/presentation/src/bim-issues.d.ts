import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/** The sentences under the caption: what the picture is and is not, and how the two derived values are made. */
export declare const BCF_STATEMENT = "Issue record as written; no geometry is read, no clash is detected and no package is read or written. Created to due is the number of days from the date of created to the date of due; the comments of a topic are in the order of their time.";
/**
 * bim.issues@1 (catalogue C155): one issue record in the form of a BCF issue list. A caption strip (t topics, c comments, k components, v viewpoints, a attachments) and the sentence that says what the picture is and is not stand on top.
 * Under them the topics are grouped by the status the author wrote, one band for each status in the order of first appearance (the topics with no status last), each band a heading and cards of at most three in a row (the title, the priority,
 * type, assignee, creator, created, due, the days from created to due and the counts of what the topic holds). Then four tables (the comments of each topic in the order of their time, the referenced components with the number of topics that
 * name each, the viewpoints and the attachments), the report Unsupported content (every attachment marked supported no, with its reason) and the lists of notes and of what is not drawn. The counts, the order, the days and the checks come from
 * computeBcf (the rules are in BIM-ISSUES-RULES.md); nothing is read from a package, no geometry is read and nothing is judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same
 * picture: the arithmetic is in rendering-bim-issues.md. Notes stand to the right.
 */
export declare function bimIssues(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, _viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
