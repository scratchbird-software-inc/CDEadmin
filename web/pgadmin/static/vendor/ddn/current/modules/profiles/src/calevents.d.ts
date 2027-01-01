/**
 * calendar.events@1 (catalogue C141, "Timelines and calendar views"): a calendar of one month that names things, shared by the verifier and the renderer. Every entry is an object with x_calevent (id, title, start, end, kind, status, link);
 * four view options (month, week_start, language, today) place and label the month. Everything is whole-day arithmetic on dates written year-month-day (no clock, no time zone, no locale): the grid of weeks, the pieces of each entry
 * within each week row (a bar split at the end of the week), the lane of each piece (first fit) and the "+k more" of a cell are computed here from what was written. The rules, the order and the bounds are in
 * standard/codex/CALENDAR-EVENTS-RULES.md. Nothing is scheduled, levelled, suggested or executed, and the id and the link are data: they are kept and never drawn as an identifier.
 */
/** At most this many entries are counted; the others are an error and are not drawn. */
export declare const CAL_MAX_ENTRIES = 120;
/** The number of lines of one day cell. When a week row needs more lanes than this, the last line of a cell holds "+k more". */
export declare const CAL_LINES = 4;
export declare const CAL_WEEK_STARTS: readonly ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];
export declare const CAL_LANGUAGES: readonly ["en", "cs", "de", "es", "fr", "hi", "id", "it", "ja", "ko", "pa", "pl", "pt-BR", "ru", "sv", "zh-Hans", "zh-Hant"];
/** The weekday names of the header, Monday first (English for every language: open point of the rules). */
export declare const CAL_WEEKDAY_NAMES: readonly ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
/** The colours of the kinds, in order of first appearance (rendering-chart-common.md, section 5); an entry with no kind has the neutral colour. */
export declare const CAL_PALETTE: readonly ["#337DB7", "#34976E", "#AC6538", "#8259B1", "#967421", "#347D8E", "#AC5573"];
export declare const CAL_NEUTRAL = "#64748B";
export type CalMark = '' | 'planned' | 'active' | 'done' | 'cancelled' | 'other';
export interface CalEntryInput {
    readonly key: string;
    readonly title?: unknown;
    readonly elementTitle?: unknown;
    readonly id?: unknown;
    readonly start?: unknown;
    readonly end?: unknown;
    readonly kind?: unknown;
    readonly status?: unknown;
    readonly link?: unknown;
}
export interface CalOptions {
    readonly month?: unknown;
    readonly week_start?: unknown;
    readonly language?: unknown;
    readonly today?: unknown;
}
export type CalCode = 'SBN-CALENDAR-MONTH' | 'SBN-CALENDAR-DATE' | 'SBN-CALENDAR-ORDER' | 'SBN-CALENDAR-NAME' | 'SBN-CALENDAR-OPTION' | 'SBN-CALENDAR-DUPLICATE' | 'SBN-CALENDAR-LIMIT' | 'SBN-CALENDAR-EMPTY';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface CalIssue {
    readonly code: CalCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface CalKind {
    readonly name: string;
    readonly colour: string;
    readonly none: boolean;
}
export interface CalMarkUse {
    readonly mark: Exclude<CalMark, ''>;
    readonly name: string;
}
export interface CalEntry {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    /** The id as written: data for the program that reads the file, never drawn. */
    readonly id: string;
    readonly link: string;
    readonly kindName: string;
    readonly statusName: string;
    /** The index in `kinds` and the mark of the status. */
    readonly kind: number;
    readonly mark: CalMark;
    /** The first and the last day (inclusive) as day numbers (days since 1970-01-01), and as written year-month-day. */
    readonly start: number;
    readonly last: number;
    readonly startText: string;
    readonly lastText: string;
}
export interface CalPiece {
    readonly entry: number;
    readonly c0: number;
    readonly c1: number;
    readonly lane: number;
    readonly contL: boolean;
    readonly contR: boolean;
}
export interface CalRow {
    readonly first: number;
    readonly pieces: readonly CalPiece[];
    readonly lanes: number; /** For each of the 7 columns, the number of pieces hidden in "+k more" (0 when none). */
    readonly more: readonly number[];
}
export interface CalResult {
    /** The month shown (month 0 to 11), or undefined when there is nothing to show. */
    readonly month: {
        readonly year: number;
        readonly month: number;
    } | undefined;
    readonly language: string;
    readonly weekStart: number;
    readonly today: number | undefined;
    readonly first: number;
    readonly days: number;
    readonly offset: number;
    readonly rows: readonly CalRow[];
    readonly entries: readonly CalEntry[];
    readonly kinds: readonly CalKind[];
    readonly marks: readonly CalMarkUse[];
    readonly outside: number;
    readonly notDrawn: readonly string[];
    readonly issues: readonly CalIssue[];
}
/** The number of days of a month (month 1 to 12) of a year. */
export declare const calDaysIn: (y: number, m: number) => number;
/** The day number (days since 1970-01-01) of a civil date. */
export declare function calDay(y: number, m: number, d: number): number;
/** The civil date [year, month 1 to 12, day] of a day number. */
export declare function calCivil(day: number): [number, number, number];
/** A day number as year-month-day. */
export declare function calIso(day: number): string;
/** The weekday of a day number, Monday 0 to Sunday 6 (1970-01-01 was a Thursday). */
export declare const calWeekday: (day: number) => number;
/** A date written year-month-day that is a real calendar day, as a day number; undefined otherwise. */
export declare function calParseDate(v: unknown): number | undefined;
/** A month written year-month with a month of 1 to 12; undefined otherwise. */
export declare function calParseMonth(v: unknown): {
    year: number;
    month: number;
} | undefined;
/** "3 entries", "1 entry". */
export declare const calCount: (n: number) => string;
export declare function computeCalendar(entriesIn: readonly CalEntryInput[], options: CalOptions): CalResult;
