import type { Bounds } from '@sbn/types';
import { type LocatedRecord, type DataRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
export declare const PROCUREMENT_HEADINGS: readonly ["Need", "Sourcing plan", "Alternatives and evaluation", "Supplier handoff", "Order status"];
export declare function procurementFlow(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
