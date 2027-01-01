import { Notes, type ConversionResult, type Line } from '../common.js';
export declare const PROFILE = "timeline.basic@1", DAY = 86400000;
export declare function gantt(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
/** One task with its dates worked out, ready to be written as an SBN timeline record. */
export interface ScheduledTask {
    text: string;
    id?: string;
    section?: string;
    flags: Set<string>;
    start: number;
    end: number;
    duration?: string;
    until?: string;
    /** ids (keys of `known`) of the tasks this one starts after: written as analysis.precedes relations. */
    deps: string[];
    /** Further fields kept in the task record (for example a completion percentage). */
    extra?: Record<string, unknown>;
}
/**
 * Write scheduled tasks as SBN text (timeline.basic@1). Shared with the PlantUML gantt converter. `calendar` is the business
 * calendar the axis skips (ISO weekdays that work, and holiday dates); `withTime` writes UTC timestamps instead of dates.
 */
export declare function writeSchedule(heading: string | undefined, done: ScheduledTask[], known: Map<string, ScheduledTask>, calendar: {
    working: number[];
    holidays: string[];
} | undefined, withTime: boolean): string;
