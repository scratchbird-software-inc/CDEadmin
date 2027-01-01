/**
 * calendar.events@1 (catalogue C141, "Timelines and calendar views"): a calendar of one month that names things, shared by the verifier and the renderer. Every entry is an object with x_calevent (id, title, start, end, kind, status, link);
 * four view options (month, week_start, language, today) place and label the month. Everything is whole-day arithmetic on dates written year-month-day (no clock, no time zone, no locale): the grid of weeks, the pieces of each entry
 * within each week row (a bar split at the end of the week), the lane of each piece (first fit) and the "+k more" of a cell are computed here from what was written. The rules, the order and the bounds are in
 * standard/codex/CALENDAR-EVENTS-RULES.md. Nothing is scheduled, levelled, suggested or executed, and the id and the link are data: they are kept and never drawn as an identifier.
 */
/** At most this many entries are counted; the others are an error and are not drawn. */
export const CAL_MAX_ENTRIES = 120;
/** The number of lines of one day cell. When a week row needs more lanes than this, the last line of a cell holds "+k more". */
export const CAL_LINES = 4;
export const CAL_WEEK_STARTS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
export const CAL_LANGUAGES = ['en', 'cs', 'de', 'es', 'fr', 'hi', 'id', 'it', 'ja', 'ko', 'pa', 'pl', 'pt-BR', 'ru', 'sv', 'zh-Hans', 'zh-Hant'];
/** The weekday names of the header, Monday first (English for every language: open point of the rules). */
export const CAL_WEEKDAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
/** The colours of the kinds, in order of first appearance (rendering-chart-common.md, section 5); an entry with no kind has the neutral colour. */
export const CAL_PALETTE = ['#337DB7', '#34976E', '#AC6538', '#8259B1', '#967421', '#347D8E', '#AC5573'];
export const CAL_NEUTRAL = '#64748B';
const clean = (v) => typeof v === 'string' ? v.trim() : typeof v === 'number' && Number.isFinite(v) ? String(v) : '';
const same = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const written = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const pad = (n, width) => String(n).padStart(width, '0');
const floor = Math.floor;
const leap = (y) => y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
/** The number of days of a month (month 1 to 12) of a year. */
export const calDaysIn = (y, m) => [31, leap(y) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1];
/** The day number (days since 1970-01-01) of a civil date. */
export function calDay(y, m, d) {
    const yy = m <= 2 ? y - 1 : y, era = floor(yy / 400), yoe = yy - era * 400, doy = floor((153 * (m + (m > 2 ? -3 : 9)) + 2) / 5) + d - 1, doe = yoe * 365 + floor(yoe / 4) - floor(yoe / 100) + doy;
    return era * 146097 + doe - 719468;
}
/** The civil date [year, month 1 to 12, day] of a day number. */
export function calCivil(day) {
    const z = day + 719468, era = floor(z / 146097), doe = z - era * 146097, yoe = floor((doe - floor(doe / 1460) + floor(doe / 36524) - floor(doe / 146096)) / 365), doy = doe - (365 * yoe + floor(yoe / 4) - floor(yoe / 100)), mp = floor((5 * doy + 2) / 153);
    const d = doy - floor((153 * mp + 2) / 5) + 1, m = mp + (mp < 10 ? 3 : -9);
    return [yoe + era * 400 + (m <= 2 ? 1 : 0), m, d];
}
/** A day number as year-month-day. */
export function calIso(day) { const [y, m, d] = calCivil(day); return `${pad(y, 4)}-${pad(m, 2)}-${pad(d, 2)}`; }
/** The weekday of a day number, Monday 0 to Sunday 6 (1970-01-01 was a Thursday). */
export const calWeekday = (day) => (((day + 3) % 7) + 7) % 7;
/** A date written year-month-day that is a real calendar day, as a day number; undefined otherwise. */
export function calParseDate(v) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(typeof v === 'string' ? v.trim() : '');
    if (!m)
        return undefined;
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    return mo >= 1 && mo <= 12 && d >= 1 && d <= calDaysIn(y, mo) ? calDay(y, mo, d) : undefined;
}
/** A month written year-month with a month of 1 to 12; undefined otherwise. */
export function calParseMonth(v) {
    const m = /^(\d{4})-(\d{2})$/.exec(typeof v === 'string' ? v.trim() : '');
    return m && Number(m[2]) >= 1 && Number(m[2]) <= 12 ? { year: Number(m[1]), month: Number(m[2]) - 1 } : undefined;
}
/** "3 entries", "1 entry". */
export const calCount = (n) => `${n} ${n === 1 ? 'entry' : 'entries'}`;
const markOf = (status) => { const s = same(status); return s === '' ? '' : s === 'planned' || s === 'active' || s === 'done' || s === 'cancelled' ? s : 'other'; };
export function computeCalendar(entriesIn, options) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [];
    // The options.
    let language = 'en', weekStart = 0, today;
    const lang = written(options.language), ws = written(options.week_start), todayRaw = written(options.today);
    if (lang) {
        if (CAL_LANGUAGES.includes(lang))
            language = lang;
        else
            add('SBN-CALENDAR-OPTION', `language must be one of the interface languages, not ${lang}: English is used`, undefined, true);
    }
    if (ws) {
        const i = CAL_WEEK_STARTS.indexOf(ws);
        if (i >= 0)
            weekStart = i;
        else
            add('SBN-CALENDAR-OPTION', `week_start must be one of the seven days written in lower case, not ${ws}: monday is used`, undefined, true);
    }
    if (todayRaw) {
        today = calParseDate(options.today);
        if (today === undefined)
            add('SBN-CALENDAR-OPTION', `today must be a date as year-month-day, not ${todayRaw}: no day is marked`, undefined, true);
    }
    // The entries: the limit, the dates, the order of the dates.
    const total = entriesIn.length, counted = entriesIn.slice(0, CAL_MAX_ENTRIES);
    if (total > CAL_MAX_ENTRIES) {
        add('SBN-CALENDAR-LIMIT', `${total} entries are written: the limit is ${CAL_MAX_ENTRIES}, the other ${total - CAL_MAX_ENTRIES} are not drawn`, undefined, true);
        notDrawn.push(`${calCount(total - CAL_MAX_ENTRIES)} past the limit of ${CAL_MAX_ENTRIES}, not drawn`);
    }
    const placed = [], ids = new Set();
    counted.forEach((e, i) => {
        const number = i + 1, raw = clean(e.title) || clean(e.elementTitle), title = raw || `Entry ${number}`;
        if (!raw)
            add('SBN-CALENDAR-NAME', `Entry ${number} has no title`, e.key);
        const id = clean(e.id);
        if (id) {
            if (ids.has(id))
                add('SBN-CALENDAR-DUPLICATE', `Two entries have the id ${id}`, e.key);
            else
                ids.add(id);
        }
        const sRaw = written(e.start), eRaw = written(e.end);
        let start, end, ok = true;
        if (!sRaw) {
            add('SBN-CALENDAR-DATE', `${title} has no start`, e.key, false, true);
            notDrawn.push(`${title}: no start written, not drawn`);
            ok = false;
        }
        else if ((start = calParseDate(e.start)) === undefined) {
            add('SBN-CALENDAR-DATE', `The start of ${title} must be a date as year-month-day, not ${sRaw}`, e.key, true);
            notDrawn.push(`${title}: the start ${sRaw} is not a date, not drawn`);
            ok = false;
        }
        if (eRaw && (end = calParseDate(e.end)) === undefined) {
            add('SBN-CALENDAR-DATE', `The end of ${title} must be a date as year-month-day, not ${eRaw}`, e.key, true);
            notDrawn.push(`${title}: the end ${eRaw} is not a date, not drawn`);
            ok = false;
        }
        if (ok && start !== undefined && end !== undefined && end <= start) {
            add('SBN-CALENDAR-ORDER', `The end ${calIso(end)} of ${title} is not after its start ${calIso(start)}: the end is the first day after the entry`, e.key, true);
            notDrawn.push(`${title}: the end ${calIso(end)} is not after the start ${calIso(start)}, not drawn`);
            ok = false;
        }
        if (ok && start !== undefined)
            placed.push({ input: e, number, title, start, last: end === undefined ? start : end - 1 });
    });
    if (!total)
        add('SBN-CALENDAR-EMPTY', 'No entry is written');
    // The month: the option, or the month of the earliest start.
    let month;
    const monthRaw = written(options.month);
    if (monthRaw) {
        month = calParseMonth(options.month);
        if (!month)
            add('SBN-CALENDAR-MONTH', `month must be written year-month with a month from 01 to 12, for example 2026-03, not ${monthRaw}`, undefined, true);
    }
    if (!month && placed.length) {
        const [y, m] = calCivil(Math.min(...placed.map(p => p.start)));
        month = { year: y, month: m - 1 };
    }
    if (!month)
        return { month: undefined, language, weekStart, today, first: 0, days: 0, offset: 0, rows: [], entries: [], kinds: [], marks: [], outside: 0, notDrawn, issues };
    const first = calDay(month.year, month.month + 1, 1), days = calDaysIn(month.year, month.month + 1), end = first + days - 1;
    const offset = (((calWeekday(first) - weekStart) % 7) + 7) % 7, weeks = Math.ceil((offset + days) / 7);
    // The entries of the month, their kinds and their marks.
    const kinds = [], marks = [], entries = [];
    let outside = 0, named = 0;
    for (const p of placed) {
        if (p.last < first || p.start > end) {
            outside++;
            continue;
        }
        const kindName = clean(p.input.kind), statusName = clean(p.input.status), mark = markOf(statusName);
        let kind = kinds.findIndex(k => (kindName === '' ? k.none : !k.none && same(k.name) === same(kindName)));
        if (kind < 0) {
            kinds.push(kindName === '' ? { name: 'no kind', colour: CAL_NEUTRAL, none: true } : { name: kindName, colour: CAL_PALETTE[named++ % CAL_PALETTE.length], none: false });
            kind = kinds.length - 1;
        }
        if (mark !== '' && !marks.some(m => m.mark === mark && (mark !== 'other' || same(m.name) === same(statusName))))
            marks.push({ mark, name: mark === 'other' ? statusName : mark });
        entries.push({ key: p.input.key, number: p.number, title: p.title, id: clean(p.input.id), link: clean(p.input.link), kindName, statusName, kind, mark, start: p.start, last: p.last, startText: calIso(p.start), lastText: calIso(p.last) });
    }
    // The pieces of each week row: the part of an entry inside the row, sorted by first column, longer first, then the order written; first-fit lanes; the lines beyond the last visible one are counted in "+k more".
    const rows = [];
    for (let r = 0; r < weeks; r++) {
        const rowFirst = first - offset + 7 * r, raw = [];
        entries.forEach((e, i) => {
            const a = Math.max(e.start, first, rowFirst), b = Math.min(e.last, end, rowFirst + 6);
            if (a <= b)
                raw.push({ entry: i, c0: a - rowFirst, c1: b - rowFirst, contL: a > e.start, contR: b < e.last });
        });
        raw.sort((p, q) => p.c0 - q.c0 || (q.c1 - q.c0) - (p.c1 - p.c0) || p.entry - q.entry);
        const free = [], laned = raw.map(p => {
            let lane = 0;
            while (free[lane] && free[lane].some(c => c >= p.c0 && c <= p.c1))
                lane++;
            (free[lane] ??= []).push(...Array.from({ length: p.c1 - p.c0 + 1 }, (_, k) => p.c0 + k));
            return { ...p, lane };
        });
        const lanes = free.length, more = new Array(7).fill(0), pieces = [];
        for (const p of laned) {
            if (lanes <= CAL_LINES || p.lane < CAL_LINES - 1)
                pieces.push(p);
            else
                for (let c = p.c0; c <= p.c1; c++)
                    more[c]++;
        }
        rows.push({ first: rowFirst, pieces, lanes, more });
    }
    return { month, language, weekStart, today, first, days, offset, rows, entries, kinds, marks, outside, notDrawn, issues };
}
//# sourceMappingURL=calevents.js.map