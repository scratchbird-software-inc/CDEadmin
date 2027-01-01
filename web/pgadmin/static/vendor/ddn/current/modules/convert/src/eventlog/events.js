// Shared by the event-log converters (CSV and XES): reading a time, applying the log limits, writing the events into one SBN view
// of process.discovery@1, process.conformance@1 or process.performance@1, and reading the events back out of such a view.
// The log rules (times, cases, limits) are the shared module of the profiles, so the converters and the diagrams agree.
import { Names, Writer, q } from '../common.js';
import { EVENTLOG_MAX_ACTIVITIES, EVENTLOG_MAX_CASES, EVENTLOG_MAX_EVENTS, buildEventLog, parseTimestamp } from '../../../profiles/src/eventlog.js';
import { readSbnView, field } from '../sbn-read.js';
export const EVENT_VIEWS = {
    discovery: { profile: 'process.discovery@1', bag: 'x_pdiscovery' },
    conformance: { profile: 'process.conformance@1', bag: 'x_pconformance' },
    performance: { profile: 'process.performance@1', bag: 'x_pperformance' },
};
export const isEventView = (value) => typeof value === 'string' && Object.hasOwn(EVENT_VIEWS, value);
const TIME = /^(\d{4})[-/](\d{2})[-/](\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d+))?)?\s*(Z|[+-]\d{2}(?::?\d{2})?)?)?$/i;
/**
 * Read a time as the sources write it (ISO 8601 with a T or a space, a date alone, seconds and fractions, Z or an offset) and write it
 * as SBN reads it: UTC, `YYYY-MM-DD`, `YYYY-MM-DDTHH:MM` or `YYYY-MM-DDTHH:MM:SS` (seconds only when not zero). Fractions of a second are cut. A time with no zone is
 * taken as UTC. Undefined when the text is not a time or the date does not exist.
 */
export function readTime(raw) {
    const m = TIME.exec(raw.trim());
    if (!m)
        return undefined;
    const [, y, mo, d, h, mi, s, frac, zone] = m;
    const date = `${y}-${mo}-${d}`;
    if (h === undefined)
        return parseTimestamp(date).ok ? { text: date, fraction: false, shifted: false, assumedUtc: false } : undefined;
    const base = parseTimestamp(`${date}T${h}:${mi}:${s ?? '00'}`);
    if (!base.ok)
        return undefined;
    let offset = 0, shifted = false;
    if (zone && zone.toUpperCase() !== 'Z') {
        const z = /^([+-])(\d{2}):?(\d{2})?$/.exec(zone);
        const hours = Number(z[2]), minutes = Number(z[3] ?? '0');
        if (hours > 23 || minutes > 59)
            return undefined;
        offset = (z[1] === '-' ? -1 : 1) * (hours * 60 + minutes);
        shifted = offset !== 0;
    }
    const when = new Date(base.ms - offset * 60000);
    const p2 = (n) => String(n).padStart(2, '0');
    // Seconds are written only when they are not zero: the same instant, and the form the SBN samples use.
    const text = `${when.getUTCFullYear()}-${p2(when.getUTCMonth() + 1)}-${p2(when.getUTCDate())}T${p2(when.getUTCHours())}:${p2(when.getUTCMinutes())}${when.getUTCSeconds() ? ':' + p2(when.getUTCSeconds()) : ''}`;
    return { text, fraction: !!frac && /[1-9]/.test(frac), shifted, assumedUtc: !zone };
}
/** Collects what is cut, by reason, so each reason is one note with a count and the first line, never silent and never a flood. */
class Tally {
    map = new Map();
    add(key, line, message) { const e = this.map.get(key); if (e)
        e.count++;
    else
        this.map.set(key, { count: 1, line, message }); }
    flush(notes, kind = 'dropped') {
        for (const e of this.map.values())
            notes[kind](e.line, e.count === 1 ? e.message : `${e.message} (${e.count} times; the first is reported here)`);
    }
}
const oneLine = (v) => v.replace(/\s*[\r\n]+\s*/g, ' ').trim();
const ms = (text) => { const t = parseTimestamp(text); return t.ok ? t.ms : NaN; };
/**
 * Write events as SBN: one view of the asked type holding one object for each event. Events are checked as the profiles check them
 * (case, activity, readable times, start not after finish, 500 events, 60 cases, 30 activities); each one that cannot be carried is
 * reported with the line of the source it came from.
 */
export function eventsToSbn(events, view, title, notes) {
    const cut = new Tally(), soft = new Tally(), lines = new Tally();
    const cases = new Set(), activities = new Set();
    const kept = [];
    let offsets = 0, fractions = 0, assumed = 0;
    for (const e of events) {
        if (/[\r\n]/.test(e.caseId + e.activity))
            lines.add('breaks', e.line, 'A line break inside a case or an activity is written as a space (an SBN value is one line)');
        const caseId = oneLine(e.caseId), activity = oneLine(e.activity);
        if (!caseId) {
            cut.add('no-case', e.line, 'An event with no case is not carried');
            continue;
        }
        if (!activity) {
            cut.add('no-activity', e.line, 'An event with no activity is not carried');
            continue;
        }
        const at = readTime(e.at);
        if (!at) {
            cut.add('bad-time', e.line, `An event whose time cannot be read ("${e.at.slice(0, 40)}") is not carried; SBN reads YYYY-MM-DD, YYYY-MM-DDTHH:MM or YYYY-MM-DDTHH:MM:SS, with a space or T, with an optional Z or offset`);
            continue;
        }
        let start;
        if (e.start !== undefined && e.start.trim() !== '') {
            start = readTime(e.start);
            if (!start) {
                soft.add('bad-start', e.line, `A start time that cannot be read ("${e.start.slice(0, 40)}") is not carried; the event is kept with its finish time`);
            }
            else if (ms(start.text) > ms(at.text)) {
                soft.add('start-after', e.line, 'A start time after the finish time is not carried; the event is kept with its finish time');
                start = undefined;
            }
        }
        if (kept.length >= EVENTLOG_MAX_EVENTS) {
            cut.add('limit-events', e.line, `Events past the limit of ${EVENTLOG_MAX_EVENTS} are not carried (the log is read in the order of the file)`);
            continue;
        }
        if (!cases.has(caseId) && cases.size >= EVENTLOG_MAX_CASES) {
            cut.add('limit-cases', e.line, `Events of cases past the limit of ${EVENTLOG_MAX_CASES} cases are not carried`);
            continue;
        }
        if (!activities.has(activity) && activities.size >= EVENTLOG_MAX_ACTIVITIES) {
            cut.add('limit-activities', e.line, `Events of activities past the limit of ${EVENTLOG_MAX_ACTIVITIES} different activities are not carried`);
            continue;
        }
        cases.add(caseId);
        activities.add(activity);
        for (const t of [at, start])
            if (t) {
                if (t.shifted)
                    offsets++;
                if (t.fraction)
                    fractions++;
                if (t.assumedUtc)
                    assumed++;
            }
        kept.push({ caseId, activity, at: at.text, ...(start ? { start: start.text } : {}) });
    }
    cut.flush(notes);
    soft.flush(notes);
    lines.flush(notes, 'approximated');
    if (offsets)
        notes.approximated(0, `${offsets} time${offsets === 1 ? '' : 's'} with a zone offset ${offsets === 1 ? 'was' : 'were'} converted to UTC, which is how SBN reads every time`);
    if (fractions)
        notes.approximated(0, `${fractions} time${fractions === 1 ? '' : 's'} with fractions of a second ${fractions === 1 ? 'was' : 'were'} cut to whole seconds`);
    if (assumed)
        notes.approximated(0, `${assumed} time${assumed === 1 ? ' has' : 's have'} no zone and ${assumed === 1 ? 'is' : 'are'} read as UTC`);
    const { profile, bag } = EVENT_VIEWS[view];
    const out = new Writer(), names = new Names();
    out.line(0, 'version sbnd_v1.00').blank();
    const heading = oneLine(title) || 'Event log';
    out.line(0, `view ${q(names.fresh(heading))} as ${profile}`);
    out.line(1, 'with').block(2, { title: heading });
    kept.forEach((e, i) => {
        out.line(1, `element ${q('E' + (i + 1))} as object`);
        out.line(2, 'with').block(3, { metadata: { [bag]: { kind: 'event', case: e.caseId, activity: e.activity, at: e.at, ...(e.start ? { start: e.start } : {}) } } });
    });
    if (view === 'conformance' && kept.length)
        notes.unsupported(0, 'The conformance view needs a model (states and steps) and a log only gives events: write the states and steps in SBN; until then a review reports that there is no state');
    if (view === 'discovery' && kept.some(e => e.start))
        notes.approximated(0, 'Start times are carried but the discovery view does not use them (the performance view does)');
    return { sbn: out.toString(), carried: kept.length };
}
/**
 * Read the events of the first event-log view (discovery, conformance or performance) of SBN text. Events the profile would not read
 * (no case, activity or time, a time that cannot be read, past a limit) are left out and reported; the rest are in the order written.
 */
export function readEvents(sbn, notes) {
    const view = readSbnView(sbn, Object.values(EVENT_VIEWS).map(v => v.profile), { problem: (line, message) => notes.unsupported(line, message) });
    if (!view)
        return undefined;
    const entry = Object.values(EVENT_VIEWS).find(v => v.profile === view.profile);
    const all = [];
    let titles = 0, others = 0, noted = 0;
    for (const item of view.items) {
        if (item.role === 'note') {
            noted++;
            continue;
        }
        if (field(item, entry.bag, 'kind') !== 'event') {
            others++;
            continue;
        }
        if (item.title?.trim())
            titles++;
        if (field(item, entry.bag, 'note'))
            noted++;
        all.push({ name: item.name, line: item.line, caseId: field(item, entry.bag, 'case') ?? '', activity: field(item, entry.bag, 'activity') ?? '', at: field(item, entry.bag, 'at') ?? '', ...(field(item, entry.bag, 'start') !== undefined ? { start: field(item, entry.bag, 'start') } : {}), order: all.length });
    }
    const log = buildEventLog(all.map(e => ({ id: e.name, caseId: e.caseId, activity: e.activity, at: e.at, ...(e.start !== undefined ? { start: e.start } : {}), order: e.order })));
    const bad = new Set(log.errors.map(e => e.eventId));
    for (const e of log.errors)
        notes.dropped(all.find(a => a.name === e.eventId)?.line ?? 0, `An event is not exported: ${e.message}`);
    if (others)
        notes.dropped(0, `${others} element${others === 1 ? ' that is' : 's that are'} not events (states, or other elements) ${others === 1 ? 'is' : 'are'} not exported: a log file holds events only`);
    if (view.relations)
        notes.dropped(0, `${view.relations} connector${view.relations === 1 ? '' : 's'} (the steps of a model) not exported: a log file holds events only`);
    if (noted)
        notes.dropped(0, `${noted} note${noted === 1 ? '' : 's'} on events or in the drawing not exported`);
    if (titles)
        notes.dropped(0, `${titles} event title${titles === 1 ? '' : 's'} not exported (the profiles do not use an event's title)`);
    return { view, events: all.filter(e => !bad.has(e.name)), log };
}
//# sourceMappingURL=events.js.map