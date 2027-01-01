import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * bim.requirements@1 (catalogue C156): one set of information requirements. A caption strip (s specifications, f facets, r results) stands on top. Under it each specification is a block, one under the other in the order
 * written: a header (the title, the IFC version and identifier, the description) and under it two columns of one width, the applicability facets on the left and the requirement facets on the right, each facet a card (its
 * type word and, on the requirement side, its cardinality; its parameters as label and text), and a line when the specification has no result. Under the blocks the results table (specification, result, checker, checked,
 * failed, passed = checked minus failed) with the line "Result supplied; not checked here.", then the notes and what is not drawn. The specifications, facets, results and checks come from computeIds (the rules are in
 * BIM-REQUIREMENTS-RULES.md); nothing is checked against a model. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in
 * rendering-bim-requirements.md. Notes stand to the right.
 */
export declare function bimRequirements(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
