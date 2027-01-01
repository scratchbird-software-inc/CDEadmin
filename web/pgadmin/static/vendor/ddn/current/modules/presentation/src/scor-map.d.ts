import { type LocatedRecord, type DataRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
import type { Bounds } from '@sbn/types';
/**
 * scor.map@1 (catalogue C151): one SCOR DS high-level map. A caption strip (c categories used, s sub-processes, m measures) stands on top. Under it the seven categories in a fixed arrangement: Orchestrate as a band across the
 * top, Plan as a band under it, then the chain Order, Source, Transform and Fulfill from left to right (four blocks of one width joined by arrows), then Return as a band under the chain with an arrow that runs back along it.
 * Each category is a box with its fixed label, the title the author wrote (when it is not the label again) and its counts; the sub-processes stand inside it as chips (name, owner, link text), one under the other in the chain and
 * in rows in a band. Under the map one measures table (category, measure, value, target; the unit follows the number) and then the list of notes and the list of what is written but not drawn. The categories, the counts and the
 * checks come from computeScor (the rules are in SCOR-MAP-RULES.md); the picture compares nothing and names no SCOR practice or metric. Every number is a fixed constant or the label estimate (graphLabelBounds), so each
 * program can compute the same picture: the arithmetic is in rendering-scor-map.md. Notes stand to the right.
 */
export declare function scorMap(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
