import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * role.resp@1 (catalogue C119): one role and responsibility record. A caption strip (r roles, p responsibilities, n assignments) stands on top. Under it the roles stand as columns of one width, in the order written:
 * a header (the role, its purpose) and under it one card for each responsibility the role holds, in the order written (the letters the role holds on it, the responsibility, its decision word). Under the columns two tables
 * (the responsibilities by role with the letters and the plain checks, and the counts of the letters each role holds), then the lists of the links to processes and assets, the notes and what is not drawn. The table, the
 * counts, the lists and the checks come from computeRoleResp (the rules are in ROLE-RESP-RULES.md); the picture only states what was written and counts it. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-role-resp.md. Notes stand to the right.
 */
export declare function roleResp(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
