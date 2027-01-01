import { type ConversionResult } from '../common.js';
import type { TextExport } from '../sbn-read.js';
import { type EventViewName } from './events.js';
export interface XesOptions {
    /** Which diagram type to write the events into (default: discovery). */
    readonly view?: EventViewName | string;
}
/** Convert an XES event log to SBN. Never throws. */
export declare function fromXes(source: string, options?: XesOptions): ConversionResult;
/** Export the events of the first event-log view of SBN text as XES. Never throws. */
export declare function toXes(sbn: string): TextExport;
