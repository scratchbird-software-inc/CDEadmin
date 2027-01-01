// PlantUML gantt diagram → SBN timeline (timeline.basic@1, "Gantt supplied dates"). PlantUML schedules from durations and
// dependencies; SBN draws dates, so the converter works the dates out (as the Mermaid gantt converter does) and writes
// them, keeping each task's duration, completion and section as fields and each dependency as analysis.precedes.
import {} from '../common.js';
import { writeSchedule, PROFILE } from '../mermaid/gantt.js';
import { plain } from './common.js';
const DAY = 86_400_000;
const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
/** A calendar date in one of the forms PlantUML accepts here, as UTC milliseconds. */
function parseDate(text) {
    const t = text.trim();
    let m = /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$/.exec(t), y, mo, d;
    if (m) {
        y = +m[1];
        mo = +m[2];
        d = +m[3];
    }
    else if ((m = /^(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]{3,9})\s+(\d{4})$/i.exec(t)) && MONTHS.includes(m[2].slice(0, 3).toLowerCase())) {
        d = +m[1];
        mo = MONTHS.indexOf(m[2].slice(0, 3).toLowerCase()) + 1;
        y = +m[3];
    }
    else
        return undefined;
    const value = Date.UTC(y, mo - 1, d), date = new Date(value);
    return date.getUTCFullYear() === y && date.getUTCMonth() === mo - 1 && date.getUTCDate() === d ? value : undefined;
}
const iso = (value) => new Date(value).toISOString().slice(0, 10);
const DATE = String.raw `(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?[A-Za-z]{3,9}\s+\d{4})`;
export function fromPlantUmlGantt(lines, context) {
    const notes = context.notes;
    const tasks = [], byName = new Map();
    let projectStart, projectLine = 0, section, previous, last;
    const closedDays = new Set(), closedDates = new Set(), openDates = new Set();
    let closedLine = 0, openLine = 0, noteBlock = false;
    const task = (name, line, alias) => {
        const known = byName.get(name) ?? (alias ? byName.get(alias) : undefined);
        if (known) {
            if (alias && !known.alias) {
                known.alias = alias;
                byName.set(alias, known);
            }
            return known;
        }
        const t = { name, ...(alias ? { alias } : {}), line, key: String(tasks.length), ...(section ? { section } : {}), milestone: false, after: new Set(), state: 0, deps: [] };
        tasks.push(t);
        byName.set(name, t);
        if (alias)
            byName.set(alias, t);
        return t;
    };
    const dayRange = (from, to) => { const out = []; for (let d = from; d <= to && out.length < 800; d += DAY)
        out.push(d); return out; };
    const refOf = (text) => { const m = /^\[([^\]]+)\]\s*'s\s+(start|end)$/i.exec(text.trim()); return m ? { name: m[1].trim(), at: m[2].toLowerCase() } : undefined; };
    for (const { n, text: raw } of lines) {
        const t = raw.trim();
        let m;
        if (noteBlock) {
            if (/^end\s*note$/i.test(t))
                noteBlock = false;
            continue;
        }
        if (/^note\b/i.test(t)) {
            notes.dropped(n, 'Note not carried');
            if (!/^note\b.*:/i.test(t))
                noteBlock = true;
            continue;
        }
        if ((m = new RegExp(`^(?:the\\s+)?project\\s+starts?\\s+(?:at\\s+|on\\s+)?(${DATE})\\s*$`, 'i').exec(t))) {
            const d = parseDate(m[1]);
            if (d === undefined)
                notes.unsupported(n, 'Project start date not understood: ' + t);
            else {
                projectStart = d;
                projectLine = n;
            }
            continue;
        }
        if ((m = /^[-=]{2,}\s*(.*?)\s*[-=]{2,}$/.exec(t))) {
            section = plain(m[1]) || undefined;
            continue;
        }
        if (/^(printscale|ganttscale|language|today\s+is|weekly|monthly|daily|zoom|hide|show|footbox|title|header|footer|legend|caption)\b/i.test(t) || /^\[?[\w\s]*\]?\s*(is\s+)?colored\b/i.test(t) && !t.startsWith('[')) {
            notes.dropped(n, `"${t.split(/\s+/)[0]}" setting not carried`);
            continue;
        }
        // Calendar: closed and open days.
        if ((m = new RegExp(`^(.+?)\\s+(?:is|are)\\s+(closed|opened?)\\s*$`, 'i').exec(t)) && !t.startsWith('[')) {
            const closed = m[2].toLowerCase() === 'closed';
            const parts = m[1].split(/\s*(?:,|\band\b)\s*/i).filter(Boolean);
            for (const part of parts) {
                const range = new RegExp(`^(${DATE})\\s+to\\s+(${DATE})$`, 'i').exec(part), lower = part.toLowerCase().replace(/s$/, '');
                if (range) {
                    const a = parseDate(range[1]), b = parseDate(range[2]);
                    if (a === undefined || b === undefined || b < a) {
                        notes.unsupported(n, 'Date range not understood: ' + part);
                        continue;
                    }
                    if (b - a > 800 * DAY) {
                        notes.unsupported(n, `Date range ${part} is longer than 800 days and is not carried`);
                        continue;
                    }
                    for (const d of dayRange(a, b))
                        (closed ? closedDates : openDates).add(d);
                }
                else if (parseDate(part) !== undefined)
                    (closed ? closedDates : openDates).add(parseDate(part));
                else if (WEEKDAYS.includes(lower)) {
                    const wd = WEEKDAYS.indexOf(lower);
                    if (closed)
                        closedDays.add(wd);
                    else
                        closedDays.delete(wd);
                }
                else {
                    notes.unsupported(n, 'Closed/open day not understood: ' + part);
                    continue;
                }
            }
            if (closed)
                closedLine ||= n;
            else
                openLine ||= n;
            continue;
        }
        if (new RegExp(`^(${DATE}|\\d+|[A-Za-z]+)(\\s+to\\s+\\S+)?\\s+is\\s+colou?red\\b`, 'i').test(t) && !t.startsWith('[')) {
            notes.dropped(n, 'Day colouring not carried');
            continue;
        }
        // Dependency arrows: [A] -> [B]
        if ((m = /^\[([^\]]+)\]\s*-+>+\s*\[([^\]]+)\]\s*(.*)$/.exec(t))) {
            const from = task(m[1].trim(), n), to = task(m[2].trim(), n);
            to.after.add(from.name);
            last = to;
            if (m[3])
                notes.unsupported(n, 'Text after a dependency arrow not understood: ' + m[3]);
            continue;
        }
        let rest, subject, then = false;
        if ((m = /^then\s+\[([^\]]+)\](?:\s+as\s+\[([^\]]+)\])?\s*(.*)$/i.exec(t))) {
            then = true;
            subject = task(m[1].trim(), n, m[2]?.trim());
            rest = m[3];
            if (previous)
                subject.after.add(previous.name);
            else
                notes.unsupported(n, '"then" with no earlier task: ' + t);
        }
        else if ((m = /^\[([^\]]+)\](?:\s+as\s+\[([^\]]+)\])?\s*(.*)$/.exec(t))) {
            subject = task(m[1].trim(), n, m[2]?.trim());
            rest = m[3];
        }
        else {
            notes.unsupported(n, 'Statement not understood: ' + t);
            continue;
        }
        void then;
        const subj = subject;
        previous = subj;
        last = subj;
        if (!rest.trim())
            continue;
        rest = rest.replace(/(?:^|\s+)on\s+\{[^}]*\}/gi, () => { notes.dropped(n, `${subj.name}: resource assignment not carried`); return ''; });
        for (const clause of rest.split(/\s+and\s+/i).map(c => c.trim()).filter(Boolean)) {
            let c;
            if ((c = /^(?:lasts?|requires?)\s+(\d+)\s+(day|week)s?$/i.exec(clause))) {
                subj.days = +c[1];
                subj.unit = c[2].toLowerCase() === 'week' ? 'w' : 'd';
            }
            else if ((c = /^(starts?|ends?|happens?)\s+(?:at\s+|on\s+)?(.+)$/i.exec(clause))) {
                const verb = c[1].toLowerCase().replace(/s$/, ''), arg = c[2].trim(), date = parseDate(arg), ref = refOf(arg);
                if (verb === 'happen') {
                    subj.milestone = true;
                    if (date !== undefined)
                        subj.happens = date;
                    else if (ref)
                        subj.happens = ref;
                    else
                        notes.unsupported(n, `${subj.name}: "happens" needs a date or [task]'s start/end: ${clause}`);
                }
                else if (verb === 'start') {
                    if (date !== undefined)
                        subj.startDate = date;
                    else if (ref)
                        subj.startRef = ref;
                    else
                        notes.unsupported(n, `${subj.name}: start not understood (${clause}); relative days such as D+3 are not read`);
                }
                else {
                    if (date !== undefined)
                        subj.endDate = date;
                    else if (ref)
                        subj.endRef = ref;
                    else
                        notes.unsupported(n, `${subj.name}: end not understood: ${clause}`);
                }
            }
            else if ((c = /^is\s+(\d+)\s*%\s*(?:complete|completed)$/i.exec(clause)))
                subj.percent = Math.min(100, +c[1]);
            else if (/^is\s+colou?red\b/i.test(clause))
                notes.dropped(n, `${subj.name}: colour not carried`);
            else if (/^is\s+deleted$/i.test(clause))
                notes.dropped(n, `${subj.name}: "is deleted" (struck-through) not carried; the task is kept`);
            else if (/^(displays?\s+on\s+same\s+row\s+as|links?\s+to|is\s+displayed)\b/i.test(clause))
                notes.dropped(n, `${subj.name}: "${clause}" not carried`);
            else
                notes.unsupported(n, `${subj.name}: clause not understood: ${clause}`);
        }
    }
    void last;
    if (!tasks.length)
        return { sbn: '', diagram: 'gantt', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The gantt chart has no tasks, so there is nothing to draw' }] };
    const isClosed = (day) => openDates.has(day) ? false : closedDates.has(day) ? true : closedDays.has(new Date(day).getUTCDay());
    const anyClosed = closedDays.size > 0 || closedDates.size > 0;
    const nextOpen = (day) => { let d = day, guard = 0; while (isClosed(d) && guard++ < 4000)
        d += DAY; return d; };
    /** The day after the last of `count` open days counted from `start` (a closed start day waits for the next open day). */
    const advance = (start, count) => {
        if (!anyClosed)
            return start + count * DAY;
        let d = nextOpen(start), left = count;
        for (let guard = 0; left > 0 && guard < 100000; guard++) {
            if (!isClosed(d))
                left--;
            d += DAY;
        }
        return d;
    };
    const fail = (t, message) => { t.failed = true; notes.unsupported(t.line, `${t.name}: ${message}; the task was left out`); return false; };
    let usedDefaultStart = false, usedPeriod = false;
    const resolveRef = (t, ref) => {
        const target = byName.get(ref.name);
        if (!target) {
            fail(t, `"${ref.name}" names no task`);
            return undefined;
        }
        if (!resolve(target)) {
            fail(t, `"${ref.name}" has no dates`);
            return undefined;
        }
        return ref.at === 'start' ? target.start : target.end;
    };
    const resolve = (t) => {
        if (t.failed)
            return false;
        if (t.state === 2)
            return true;
        if (t.state === 1)
            return fail(t, 'its dates depend on themselves');
        t.state = 1;
        // Start.
        let start;
        const afterEnds = [];
        for (const name of t.after) {
            const dep = byName.get(name);
            if (!dep)
                return fail(t, `"${name}" names no task`);
            if (!resolve(dep))
                return fail(t, `it follows "${name}", which has no dates`);
            afterEnds.push(dep.end);
            t.deps.push(dep.key);
        }
        const milestoneAt = typeof t.happens === 'object' ? t.happens : undefined;
        if (t.happens !== undefined && !milestoneAt)
            start = t.happens;
        else if (milestoneAt) {
            const v = resolveRef(t, milestoneAt);
            if (v === undefined)
                return false;
            start = v;
            if (milestoneAt.at === 'end')
                t.deps.push(byName.get(milestoneAt.name).key);
        }
        else if (t.startDate !== undefined)
            start = t.startDate;
        else if (t.startRef) {
            const v = resolveRef(t, t.startRef);
            if (v === undefined)
                return false;
            start = v;
            if (t.startRef.at === 'end')
                t.deps.push(byName.get(t.startRef.name).key);
        }
        else if (afterEnds.length)
            start = Math.max(...afterEnds);
        if (start !== undefined && !t.milestone && t.startDate === undefined && !isFinite(start))
            return fail(t, 'it has no usable start');
        let end;
        if (t.milestone) {
            if (start === undefined)
                return fail(t, 'a milestone needs "happens" with a date or a task reference');
            end = start;
        }
        else if (t.endDate !== undefined || t.endRef) {
            const e = t.endDate !== undefined ? t.endDate + DAY : resolveRef(t, t.endRef);
            if (e === undefined)
                return false;
            end = e;
            if (start === undefined && t.days !== undefined)
                return fail(t, 'it gives an end and a duration but no start (the start would have to be counted backwards)');
        }
        else if (t.days !== undefined) {
            if (start === undefined) {
                start = projectStart;
                if (start === undefined) {
                    start = Date.UTC(1970, 0, 1);
                    usedDefaultStart = true;
                }
            }
            const days = t.unit === 'w' ? t.days * 7 : t.days;
            if (t.unit === 'w')
                usedPeriod = true;
            end = advance(start, days);
        }
        else
            return fail(t, 'it has no duration, end or "happens" (PlantUML\'s default length is not assumed)');
        if (start === undefined) {
            start = projectStart;
            if (start === undefined) {
                start = Date.UTC(1970, 0, 1);
                usedDefaultStart = true;
            }
        }
        if (end < start)
            return fail(t, 'it ends before it starts');
        t.start = start;
        t.end = end;
        t.state = 2;
        return true;
    };
    for (const t of tasks)
        resolve(t);
    const done = tasks.filter(t => t.state === 2);
    if (!done.length)
        return { sbn: '', diagram: 'gantt', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The gantt chart has no tasks with dates, so there is nothing to draw' }] };
    const working = [1, 2, 3, 4, 5, 6, 7].filter(d => !closedDays.has(d % 7));
    const holidays = [...closedDates].filter(d => !openDates.has(d)).sort((a, b) => a - b).map(iso);
    const calendar = anyClosed && working.length > 0;
    if (anyClosed) {
        if (calendar)
            notes.approximated(closedLine, `Closed days are declared as an SBN business calendar (working weekdays ${working.join(', ')}${holidays.length ? '; ' + holidays.length + ' holiday date(s)' : ''}) and the axis skips them; durations count open days only`);
        else
            notes.unsupported(closedLine, 'Every weekday is closed, so no business calendar was declared; durations still skip the closed days');
    }
    if (openDates.size)
        notes.dropped(openLine, 'Dates marked open only change the dates worked out here; they are not part of the SBN calendar');
    if (usedDefaultStart)
        notes.approximated(done[0].line, 'The chart has no "Project starts" date (PlantUML counts days from 1); the first tasks are placed on 1970-01-01 because SBN needs a date');
    else if (projectStart !== undefined && done.some(t => t.startDate === undefined))
        void projectLine;
    notes.approximated(done[0].line, 'SBN does no scheduling, so start and end dates were worked out from durations and dependencies and written as dates; an end date is the day after the last day the task occupies, and the duration is kept as a "duration" field');
    if (usedPeriod)
        notes.approximated(done.find(t => t.unit === 'w').line, 'A duration in weeks is taken as 7 days per week');
    if (tasks.some(t => t.section))
        notes.approximated(done[0].line, 'Separators ("-- name --") are kept as a "section" field on each task, not drawn as bands');
    if (done.some(t => t.percent !== undefined))
        notes.approximated(done.find(t => t.percent !== undefined).line, 'Completion ("is N% complete") is kept as a "percent_complete" field on the task record; SBN does not fill the bar by it');
    if (done.some(t => t.milestone))
        notes.approximated(done.find(t => t.milestone).line, 'Milestones are kept as a zero-length task with a "milestone" field');
    for (const t of done)
        if (t.startRef?.at === 'start')
            notes.approximated(t.line, `${t.name}: "starts at [${t.startRef.name}]'s start" fixes the date only; no dependency is drawn (a dependency means finish-to-start)`);
    if (context.header || context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Header or footer not carried');
    const sched = new Map(), known = new Map();
    for (const t of done) {
        const s = {
            text: t.name, ...(t.alias ? { id: t.alias } : {}), ...(t.section ? { section: t.section } : {}), flags: new Set(t.milestone ? ['milestone'] : []),
            start: t.start, end: t.end, ...(t.days !== undefined && !t.milestone && t.endDate === undefined && !t.endRef ? { duration: `${t.days}${t.unit}` } : {}),
            deps: [...new Set(t.deps)], ...(t.percent !== undefined ? { extra: { percent_complete: t.percent } } : {}),
        };
        sched.set(t, s);
        known.set(t.key, s);
    }
    const sbn = writeSchedule(context.title, [...sched.values()], known, calendar ? { working, holidays } : undefined, false);
    return { sbn, diagram: 'gantt', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=gantt.js.map