// Mermaid gantt → SBN timeline (timeline.basic@1). The profile's family is "Gantt supplied dates": every task is a record with a start and
// an end date, and "after" links become analysis.precedes dependencies. SBN does no scheduling, so the converter works out the dates
// (from durations, "after" and "until") the way Mermaid does, and writes the results.
import { label, Names, Notes, q, Writer } from '../common.js';
export const PROFILE = 'timeline.basic@1', DAY = 86_400_000;
const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
const FLAGS = new Set(['done', 'active', 'crit', 'milestone', 'vert']);
const DURATION = /^(\d+(?:\.\d+)?)(ms|s|m|h|d|w|M|y)$/;
/** Build a date reader for a Mermaid (Moment-style) dateFormat; undefined when the format uses tokens this converter does not know. */
function dateReader(format) {
    const order = [];
    let pattern = '';
    for (let i = 0; i < format.length;) {
        const token = ['YYYY', 'YY', 'MM', 'DD', 'HH', 'mm', 'ss', 'M', 'D', 'H', 'm', 's', 'X', 'x'].find(t => format.startsWith(t, i));
        if (token) {
            order.push(token);
            i += token.length;
            pattern += token === 'YYYY' ? '(\\d{4})' : token === 'X' || token === 'x' ? '(\\d+)' : ['YY', 'MM', 'DD', 'HH', 'mm', 'ss'].includes(token) ? '(\\d{2})' : '(\\d{1,2})';
        }
        else if (/[A-Za-z]/.test(format[i]))
            return undefined;
        else {
            pattern += format[i].replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
            i++;
        }
    }
    const regex = new RegExp(`^${pattern}$`);
    return text => {
        const m = regex.exec(text.trim());
        if (!m)
            return undefined;
        const part = {};
        order.forEach((token, i) => { part[token] = Number(m[i + 1]); });
        if (part.X !== undefined)
            return part.X * 1000;
        if (part.x !== undefined)
            return part.x;
        const year = part.YYYY ?? (part.YY !== undefined ? 2000 + part.YY : 1970);
        const month = part.MM ?? part.M ?? 1, day = part.DD ?? part.D ?? 1, hour = part.HH ?? part.H ?? 0, minute = part.mm ?? part.m ?? 0, second = part.ss ?? part.s ?? 0;
        const value = Date.UTC(year, month - 1, day, hour, minute, second);
        const d = new Date(value);
        return d.getUTCMonth() === month - 1 && d.getUTCDate() === day && hour < 24 && minute < 60 && second < 60 ? value : undefined;
    };
}
function addDuration(from, amount, unit) {
    const fixed = { ms: 1, s: 1000, m: 60_000, h: 3_600_000, d: DAY, w: 7 * DAY };
    if (unit in fixed)
        return from + amount * fixed[unit];
    const d = new Date(from);
    if (unit === 'M')
        d.setUTCMonth(d.getUTCMonth() + amount);
    else
        d.setUTCFullYear(d.getUTCFullYear() + amount);
    return d.getTime();
}
const iso = (value, withTime) => withTime ? new Date(value).toISOString().replace(/\.\d{3}Z$/, 'Z') : new Date(value).toISOString().slice(0, 10);
export function gantt(lines, title, notes) {
    const tasks = [];
    let heading = title, section, format = 'YYYY-MM-DD', inclusive = false;
    let weekend = [6, 0];
    const excludedDays = new Set(), excludedDates = new Set(), includedDates = new Set();
    let excludeLine = 0, includeLine = 0;
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title\s+(.*)$/i.exec(t))) {
            heading = label(m[1]);
            continue;
        }
        if ((m = /^dateFormat\s+(.*)$/i.exec(t))) {
            format = m[1].trim();
            continue;
        }
        if ((m = /^section\s+(.*)$/i.exec(t))) {
            section = label(m[1]);
            continue;
        }
        if ((m = /^(excludes|includes)\s+(.*)$/i.exec(t))) {
            const exclude = m[1].toLowerCase() === 'excludes';
            for (const item of m[2].split(/[\s,]+/).filter(Boolean)) {
                const lower = item.toLowerCase();
                if (lower === 'weekends' || lower === 'weekend') {
                    if (exclude)
                        weekend.forEach(d => excludedDays.add(d));
                    else
                        weekend.forEach(d => excludedDays.delete(d));
                }
                else if (WEEKDAYS.includes(lower)) {
                    const d = WEEKDAYS.indexOf(lower);
                    if (exclude)
                        excludedDays.add(d);
                    else
                        excludedDays.delete(d);
                }
                else if (/^\d{4}-\d{2}-\d{2}$/.test(item)) {
                    if (exclude)
                        excludedDates.add(item);
                    else
                        includedDates.add(item);
                }
                else
                    notes.unsupported(n, `${m[1]} value not understood: ${item}`);
            }
            if (exclude)
                excludeLine = n;
            else
                includeLine = n;
            continue;
        }
        if ((m = /^weekend\s+(friday|saturday)$/i.exec(t))) {
            weekend = m[1].toLowerCase() === 'friday' ? [5, 6] : [6, 0];
            continue;
        }
        if (/^inclusiveEndDates$/i.test(t)) {
            inclusive = true;
            continue;
        }
        if (/^(axisFormat|tickInterval|todayMarker|topAxis|weekday|displayMode|click|accTitle|accDescr|accessibility)\b/i.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" not carried (SBN draws its own time axis)`);
            continue;
        }
        const colon = t.indexOf(':');
        if (colon < 1) {
            notes.unsupported(n, 'Statement not understood: ' + t);
            continue;
        }
        const tokens = t.slice(colon + 1).split(',').map(s => s.trim()).filter(s => s !== '');
        const flags = new Set();
        while (tokens.length && FLAGS.has(tokens[0].toLowerCase()))
            flags.add(tokens.shift().toLowerCase());
        if (!tokens.length || tokens.length > 3) {
            notes.unsupported(n, `Task needs 1 to 3 timing items after its flags: ${t}`);
            continue;
        }
        let id;
        if (tokens.length === 3)
            id = tokens.shift();
        tasks.push({ text: label(t.slice(0, colon)), ...(id ? { id } : {}), ...(section ? { section } : {}), flags, tokens, line: n, state: 0, deps: [] });
    }
    const read = dateReader(format);
    if (!read)
        return { sbn: '', diagram: 'gantt', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: `dateFormat "${format}" uses tokens this converter does not read, so no dates could be worked out` }] };
    const known = new Map(tasks.filter(t => t.id).map(t => [t.id, t]));
    const excluded = (day) => { const key = iso(day, false); return includedDates.has(key) ? false : excludedDates.has(key) ? true : excludedDays.has(new Date(day).getUTCDay()); };
    const fail = (task, message) => { task.failed = true; notes.unsupported(task.line, `${task.text}: ${message}; the task was left out`); return false; };
    const order = new Map(tasks.map((t, i) => [t, i]));
    const resolve = (task) => {
        if (task.failed)
            return false;
        if (task.state === 2)
            return true;
        if (task.state === 1)
            return fail(task, 'its dates depend on themselves');
        task.state = 1;
        const [first, second] = task.tokens.length === 1 ? [undefined, task.tokens[0]] : [task.tokens[0], task.tokens[1]];
        // Start.
        let start;
        if (first === undefined) {
            const before = tasks[(order.get(task) ?? 0) - 1];
            if (!before)
                return fail(task, 'it has no start date and no earlier task (Mermaid would start it today)');
            if (!resolve(before))
                return fail(task, `it starts after "${before.text}", which has no dates`);
            start = before.end;
        }
        else if ((/^after\s+/i.exec(first))) {
            const ids = first.replace(/^after\s+/i, '').split(/\s+/).filter(Boolean);
            const ends = [];
            for (const ref of ids) {
                const dep = known.get(ref);
                if (!dep)
                    return fail(task, `"after ${ref}" names no task`);
                if (!resolve(dep))
                    return fail(task, `"after ${ref}" refers to a task with no dates`);
                ends.push(dep.end);
                task.deps.push(ref);
            }
            start = Math.max(...ends);
        }
        else {
            start = read(first);
            if (start === undefined)
                return fail(task, `start "${first}" is not a date in the format ${format}`);
        }
        // End.
        let end;
        const duration = DURATION.exec(second);
        if ((/^until\s+/i.exec(second))) {
            const ref = second.replace(/^until\s+/i, '').trim(), dep = known.get(ref);
            if (!dep)
                return fail(task, `"until ${ref}" names no task`);
            if (!resolve(dep))
                return fail(task, `"until ${ref}" refers to a task with no dates`);
            end = dep.start;
            task.until = ref;
        }
        else if (duration) {
            const amount = Number(duration[1]);
            if (!/^(ms|s|m|h|d|w)$/.test(duration[2]) && !Number.isInteger(amount))
                return fail(task, `duration ${second} must be a whole number`);
            end = addDuration(start, amount, duration[2]);
            task.duration = second;
            if (excludedDays.size || excludedDates.size) {
                for (let day = start; day <= end; day += DAY)
                    if (excluded(day))
                        end += DAY;
            }
        }
        else {
            end = read(second);
            if (end === undefined)
                return fail(task, `"${second}" is neither a duration nor a date in the format ${format}`);
            if (inclusive)
                end += DAY;
        }
        if (end < start)
            return fail(task, 'it ends before it starts');
        task.start = start;
        task.end = end;
        task.state = 2;
        return true;
    };
    for (const task of tasks)
        resolve(task);
    const done = tasks.filter(t => t.state === 2);
    if (!done.length)
        return { sbn: '', diagram: 'gantt', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The gantt chart has no tasks with dates, so there is nothing to draw' }] };
    // Excluded days: SBN's timeline has a business calendar (working ISO weekdays and holidays) that the axis skips, which is the real equivalent.
    const working = [1, 2, 3, 4, 5, 6, 7].filter(iso7 => !excludedDays.has(iso7 % 7));
    const holidays = [...excludedDates].filter(d => !includedDates.has(d)).sort();
    const calendar = (excludedDays.size || excludedDates.size) && working.length > 0;
    if (excludedDays.size || excludedDates.size) {
        if (calendar)
            notes.approximated(excludeLine, `Excluded days are declared as an SBN business calendar (working weekdays ${working.join(', ')}${holidays.length ? '; holidays ' + holidays.join(', ') : ''}) and the axis skips them; end dates worked out from durations skip them as Mermaid does`);
        else
            notes.unsupported(excludeLine, 'Every weekday is excluded, so no business calendar was declared; end dates still skip the excluded days');
    }
    if (includedDates.size)
        notes.dropped(includeLine, `"includes" dates (${[...includedDates].sort().join(', ')}) only change the end dates; they are not part of the SBN calendar`);
    if (!/YY/.test(format) && !/[Xx]/.test(format))
        notes.approximated(done[0].line, `dateFormat "${format}" has no year; Mermaid would use today's date, so SBN dates are placed on 1970-01-01 (a date is required)`);
    if (done.some(t => t.duration || t.until || t.deps.length || t.tokens.length < 2))
        notes.approximated(done[0].line, 'SBN does no scheduling, so end dates (and starts given by "after" or implied) were worked out from durations, "after" and "until" and written as dates; the source duration is kept as a "duration" field');
    if (tasks.some(t => t.section))
        notes.approximated(done[0].line, 'Sections are kept as a "section" field on each task, not drawn as bands');
    if (done.some(t => ['done', 'active', 'crit', 'milestone'].some(f => t.flags.has(f))))
        notes.approximated(done.find(t => t.flags.size).line, 'Status flags (done, active, crit, milestone) are kept as fields on the task record; SBN does not colour or shape the bars by them');
    for (const t of done)
        if (t.flags.has('vert'))
            notes.dropped(t.line, `${t.text}: the vertical-marker flag (vert) is not carried`);
    const withTime = done.some(t => t.start % DAY !== 0 || t.end % DAY !== 0);
    if (withTime)
        notes.approximated(done[0].line, 'Times of day are written as UTC timestamps (SBN does not accept times without a zone)');
    return { sbn: writeSchedule(heading, done, known, calendar ? { working, holidays } : undefined, withTime), diagram: 'gantt', profile: PROFILE, report: notes.list };
}
/**
 * Write scheduled tasks as SBN text (timeline.basic@1). Shared with the PlantUML gantt converter. `calendar` is the business
 * calendar the axis skips (ISO weekdays that work, and holiday dates); `withTime` writes UTC timestamps instead of dates.
 */
export function writeSchedule(heading, done, known, calendar, withTime) {
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(heading ?? 'Schedule');
    const nameOf = new Map(done.map(t => [t, names.fresh(t.text)]));
    const relations = [];
    for (const t of done)
        for (const ref of t.deps) {
            const from = known.get(ref);
            relations.push({ from, to: t, name: names.fresh(`${nameOf.get(from)} before ${nameOf.get(t)}`) });
        }
    out.line(0, `view ${q(viewName)} as ${PROFILE}`).line(1, 'with');
    out.block(2, { ...(calendar ? { calendar: { weekdays: calendar.working, ...(calendar.holidays.length ? { holidays: calendar.holidays } : {}) } } : {}), projection: { options: { ...(calendar ? { calendar: 'business' } : {}), records: done.map(t => ({ id: nameOf.get(t) })), start: 'metadata.x_record.start', end: 'metadata.x_record.end', label: 'title', ...(relations.length ? { dependencies: relations.map(r => ({ id: r.name })) } : {}) } } });
    for (const t of done) {
        const name = nameOf.get(t), status = t.flags.has('done') ? 'done' : t.flags.has('active') ? 'active' : undefined;
        out.line(1, `element ${q(name)} as activity` + (name !== t.text ? ' : ' + q(t.text) : ''));
        out.line(2, 'with').block(3, { id: name, metadata: { x_record: { start: iso(t.start, withTime), end: iso(t.end, withTime), ...(status ? { status } : {}), ...(t.flags.has('crit') ? { critical: true } : {}), ...(t.flags.has('milestone') ? { milestone: true } : {}), ...(t.id ? { task_id: t.id } : {}), ...(t.duration ? { duration: t.duration } : {}), ...(t.until ? { until: t.until } : {}), ...(t.section ? { section: t.section } : {}), ...(t.extra ?? {}) } } });
    }
    for (const r of relations) {
        out.line(1, `connect ${q(nameOf.get(r.from))} to ${q(nameOf.get(r.to))} as analysis.precedes`);
        out.line(2, 'with').block(3, { id: r.name });
    }
    return out.toString();
}
//# sourceMappingURL=gantt.js.map