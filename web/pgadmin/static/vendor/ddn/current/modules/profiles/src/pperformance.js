import { buildEventLog, EVENTLOG_MAX_ACTIVITIES, EVENTLOG_MAX_CASES, EVENTLOG_MAX_EVENTS } from './eventlog.js';
/**
 * process.performance@1 (catalogue C147): the times of an event log. Everything comes from what the author wrote: events (objects of kind `event`) with a case, an activity, a finish time `at` and optionally a `start` time.
 * The only derived values are, for each case, the elapsed time (first start-or-finish to last finish), for each variant (distinct activity sequence) the count of cases and the minimum, mean and maximum elapsed time, and, for each
 * activity, the count of events and of events that carry both `start` and `at` (measured) with the minimum, mean and maximum of finish minus start. An activity with no start evidence is "not measured": nothing is estimated, no waiting
 * or service time is inferred from events that only record a completion, and no bottleneck is named. Reading the log is the shared eventlog.ts. The rules are in standard/codex/PROCESS-PERFORMANCE-RULES.md.
 */
export const PPERF_KIND = 'event';
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "12 events, 5 cases, 3 variants" ("1 event", "1 case", "1 variant"). */
export const pperfCaption = (events, cases, variants) => `${plural(events, 'event', 'events')}, ${plural(cases, 'case', 'cases')}, ${plural(variants, 'variant', 'variants')}`;
const LIMIT_TEXT = { 'limit-events': `past the limit of ${EVENTLOG_MAX_EVENTS} events`, 'limit-cases': `past the limit of ${EVENTLOG_MAX_CASES} cases`, 'limit-activities': `past the limit of ${EVENTLOG_MAX_ACTIVITIES} activities` };
export function computePerformance(inputs) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const keys = new Set(inputs.map(o => o.key)), flagged = new Set();
    for (const o of inputs)
        for (const m of o.members ?? [])
            if (keys.has(m) && !flagged.has(m)) {
                flagged.add(m);
                add('SBN-PPERF-OUTSIDE', 'No object inside an object', m, true);
            }
    // What is not read, by authored position (so that the lines under the picture stand in the order written).
    const rejected = new Map(), label = (o) => [text(o.title), text(o.case), text(o.activity)].filter(Boolean).join(', ') || 'an event with nothing written';
    const reject = (i, o, why) => rejected.set(i, `Event not read (${why}): ${label(o)}${text(o.note) ? ': ' + text(o.note) : ''}`);
    const ready = [];
    inputs.forEach((o, i) => {
        const kind = text(o.kind);
        if (kind === '') {
            add('SBN-PPERF-KIND', 'This element needs a kind (event)', o.key, false, true);
            reject(i, o, 'no kind written');
            return;
        }
        if (kind !== PPERF_KIND) {
            add('SBN-PPERF-KIND', `An element kind must be event: ${kind}`, o.key, true);
            reject(i, o, `kind written: ${kind}`);
            return;
        }
        const why = [];
        if (!text(o.case)) {
            add('SBN-PPERF-CASE', 'An event needs its case', o.key, false, true);
            why.push('case not written');
        }
        if (!text(o.activity)) {
            add('SBN-PPERF-ACTIVITY', 'An event needs its activity', o.key, false, true);
            why.push('activity not written');
        }
        if (!text(o.at)) {
            add('SBN-PPERF-TIME', 'An event needs its finish time (at)', o.key, false, true);
            why.push('finish time not written');
        }
        if (why.length) {
            reject(i, o, why.join(', '));
            return;
        }
        ready.push({ o, i, input: { id: o.key, caseId: text(o.case), activity: text(o.activity), at: text(o.at), ...(text(o.start) ? { start: text(o.start) } : {}), order: i } });
    });
    const log = buildEventLog(ready.map(r => r.input)), byKey = new Map(ready.map(r => [r.o.key, r]));
    for (const e of log.errors) {
        const r = byKey.get(e.eventId);
        const why = e.code === 'bad-time' ? `finish time not read: ${text(r.o.at)}` : e.code === 'bad-start' ? `start time not read: ${text(r.o.start)}` : e.code === 'start-after-finish' ? 'start is after finish' : LIMIT_TEXT[e.code] ?? e.message;
        if (e.code.startsWith('limit-'))
            add('SBN-PPERF-LIMIT', `${LIMIT_TEXT[e.code]}: this event is not read`, e.eventId);
        else
            add('SBN-PPERF-TIME', e.code === 'bad-time' ? `The finish time cannot be read: ${text(r.o.at)}` : e.code === 'bad-start' ? `The start time cannot be read: ${text(r.o.start)}` : 'The start time is after the finish time', e.eventId, true);
        reject(r.i, r.o, why);
    }
    if (!inputs.length)
        add('SBN-PPERF-EMPTY', 'No event is written');
    const variantOf = new Map(log.variants.flatMap((v, i) => v.cases.map(c => [c, i])));
    const cases = log.cases.map(c => {
        const firstEvent = c.events.find(e => (e.start ?? e.at) === c.first);
        for (let k = 1; k < c.events.length; k++)
            if (c.events[k].at === c.events[k - 1].at)
                add('SBN-PPERF-TIE', `Two events of the case ${c.id} have the same finish time (${c.events[k].atText}); they stand in the order written`, c.events[k].id);
        return { id: c.id, variant: variantOf.get(c.id), events: c.events.length, from: firstEvent.startText ?? firstEvent.atText, to: c.events[c.events.length - 1].atText, elapsed: c.elapsed };
    });
    const stats = (xs) => ({ min: Math.min(...xs), mean: xs.reduce((a, b) => a + b, 0) / xs.length, max: Math.max(...xs) });
    const variants = log.variants.map((v, i) => ({ label: 'V' + (i + 1), trace: v.trace, cases: v.count, ...stats(cases.filter(c => c.variant === i).map(c => c.elapsed)) }));
    const all = cases.length ? { cases: cases.length, ...stats(cases.map(c => c.elapsed)) } : undefined;
    const events = log.cases.flatMap(c => c.events);
    const activities = log.activities.map(name => {
        const mine = events.filter(e => e.activity === name), d = mine.filter(e => e.start !== undefined).map(e => e.at - e.start);
        return { name, events: mine.length, measured: d.length, ...(d.length ? stats(d) : {}) };
    });
    const rows = events.map(e => ({ key: e.id, caseId: e.caseId, activity: e.activity, start: e.startText ?? '', finish: e.atText, ...(e.start === undefined ? {} : { duration: e.at - e.start }) }));
    const notes = ready.filter(r => !rejected.has(r.i)).filter(r => text(r.o.title) || text(r.o.note)).map(r => {
        const e = events.find(x => x.id === r.o.key);
        return `${e.caseId}, ${e.activity}, ${e.atText}: ${text(r.o.title)}${text(r.o.title) && text(r.o.note) ? ' - ' : ''}${text(r.o.note)}`;
    });
    // Non-event elements and events not read: in the order written.
    const notDrawn = [...rejected.entries()].sort((a, b) => a[0] - b[0]).map(x => x[1]);
    return { events: events.length, cases, variants, all, activities, rows, notes, notDrawn, issues };
}
//# sourceMappingURL=pperformance.js.map