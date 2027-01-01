import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * emissions.inventory@1 (catalogue C157): one emissions inventory, drawn as a stack of blocks. A caption strip (n activities, m factors); the boundary (organisation, period and consolidation approach, as written) with the words
 * "Documentation of the author's arithmetic."; the table of the activities with the multiplication across the row (amount, x factor, = kg CO2e, = t CO2e) and the evidence; the totals per scope and overall; the table of the factors
 * with their sources; and the lists of how it was computed, what is not computed and what is not counted. The tables, the lists and the checks come from computeEmissions (the rules are in EMISSIONS-INVENTORY-RULES.md); nothing is
 * converted, bundled, judged or certified. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-emissions-inventory.md.
 * Notes stand to the right.
 */
export declare function emissionsInventory(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
