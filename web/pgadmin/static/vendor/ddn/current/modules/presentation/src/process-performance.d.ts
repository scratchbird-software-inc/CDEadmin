import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * process.performance@1 (catalogue C147): the times of an event log, drawn as tables. A caption strip (e events, c cases, v variants) stands on top, then two fixed lines that say how the numbers are made (nothing is estimated,
 * no bottleneck is named). Under them four tables: the variants (the activity sequence, the number of cases and the minimum, mean and maximum elapsed time, with a last row for all cases), the cases (variant, events, from, to, elapsed),
 * the activities (events, measured events and the minimum, mean and maximum duration, or "not measured") and the events as written (case, activity, start, finish, duration). Under the tables the notes and the list of what is
 * written but not drawn. The values come from computePerformance (the rules are in PROCESS-PERFORMANCE-RULES.md); every size is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-process-performance.md. Notes stand to the right.
 */
export declare function processPerformance(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
