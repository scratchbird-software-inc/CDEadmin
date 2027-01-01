import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * process.discovery@1 (catalogue C145): the directly-follows graph of one event log. A caption strip (c cases, e events, a activities, v variants) stands on top, then the sentence "Observed in this log; not a model of the process".
 * Under the heading of the graph and one line on how to read it, every activity is a box (its name, the number of its events and, when it began or ended a case, how many) in a row of the graph; the rows run from top to bottom
 * and are worked out by pdiscoveryLayout. An arrow joins an activity to the one that came directly after it in a case; it carries its count and is as thick as the count is large against the largest count; an arrow that goes
 * back to the activity itself or to one above it is dashed. Under the graph three tables: the activities (events, cases begun and ended, with their share of the cases), the observed variants (the sequence, the number of cases
 * and the share) and the cases (the events, the variant, the first and the last finish time as written). Then the list of notes and the list of what is written but not drawn. The reading of the events is profiles/src/eventlog.ts,
 * the counts and the checks are computeDiscovery (the rules are in PROCESS-DISCOVERY-RULES.md). Nothing is mined into a model, no BPMN is made and nothing is judged. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-process-discovery.md. Notes of the drawing stand to the right.
 */
export declare function processDiscovery(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
