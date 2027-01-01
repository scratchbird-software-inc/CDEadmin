import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * doc.reference@1 (catalogue C125): one reference sheet. A caption strip (s sections, e entries, order) stands on top. Under it a contents table counts the entries of each section (and the ones with no definition and the repeated names),
 * then one sheet for each section in the order written: a heading band with the section title and its count, a heading row and one row for each entry with the cells Name, Type, Definition, Default, Constraint and Since, the same column
 * widths in every sheet. Under the sheets a line says how the numbers were computed, then the list of notes and the list of what is written but not drawn. The sections, the entries, the selection (the include option), the order (the order
 * option) and the checks come from computeRefdoc (the rules are in DOC-REFERENCE-RULES.md); nothing is read from a schema and nothing is judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can
 * compute the same picture: the arithmetic is in rendering-doc-reference.md. Notes stand to the right.
 */
export declare function docReference(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
