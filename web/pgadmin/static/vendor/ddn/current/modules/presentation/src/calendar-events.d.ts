import type { Bounds } from '@sbn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import type { ProjectedRecord } from './project-core.js';
/**
 * calendar.events@1 (catalogue C141): one month of a calendar that names things. A title (the month), a row of weekday names, a grid of week rows of seven day cells each 120 wide and 86 high with the day number; each entry is a chip (one day)
 * or a bar (several days, split at the end of each week row with a small chevron where it continues), coloured by kind (the palette of rendering-chart-common.md, section 5, in order of first appearance), with a mark for its status
 * (done a check, cancelled a struck title and a muted colour, active a filled dot, planned a hollow dot); four lines to a cell, the rest are "+k more"; a legend of the kinds and the marks used; a note line of the entries that are in
 * other months; and the lists of the entries (with every title in full) and of what is not drawn. The days, the pieces, the lanes and the checks come from computeCalendar (the rules are in CALENDAR-EVENTS-RULES.md). Every size is a fixed
 * constant or the label estimate (graphLabelBounds): the arithmetic is in rendering-calendar-events.md. Notes stand to the right. The id and the link of an entry are data: the link is written in the list of entries and the id is never drawn.
 */
export declare function calendarEvents(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[], frame: Bounds, viewProperties: DataRecord, view: LocatedRecord): ProjectedRecord[];
