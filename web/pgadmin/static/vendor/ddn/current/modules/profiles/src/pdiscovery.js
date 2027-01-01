import { buildEventLog } from './eventlog.js';
/**
 * process.discovery@1 (catalogue C145): the directly-follows graph, the start and end frequencies, the observed variants and the cases of one event log, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: events (objects with x_pdiscovery.kind event, a case, an activity and a finish time `at`, and optionally a `start` time and a note). The reading of the events (times, cases, order,
 * variants) is profiles/src/eventlog.ts, shared with the conformance and the performance profiles. The only derived values are counts (events of an activity, how often one activity directly followed another, cases that
 * began or ended at an activity, cases of a variant), shares of the cases in whole percent (a half rounded up) and the places of the activities in the graph (pdiscoveryLayout). Nothing is mined into a model, no BPMN is made,
 * no cause is looked for and nothing is judged: the picture says "Observed in this log; not a model of the process". The rules are in standard/codex/PROCESS-DISCOVERY-RULES.md.
 */
export const PDISCOVERY_KIND = 'event';
export const PDISCOVERY_STATEMENT = 'Observed in this log; not a model of the process';
export const PDISCOVERY_READING = 'An arrow joins an activity to the one that came directly after it in a case; its number is how many times, a thicker line is more times, and a dashed line goes back to the activity itself or to one above it.';
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 cases, 31 events, 8 activities, 3 variants" ("1 case", "1 event", "1 activity", "1 variant"). */
export const pdiscoveryCaption = (cases, events, activities, variants) => `${plural(cases, 'case', 'cases')}, ${plural(events, 'event', 'events')}, ${plural(activities, 'activity', 'activities')}, ${plural(variants, 'variant', 'variants')}`;
/** n of d as a whole percent, a half rounded up, by whole-number arithmetic (0% when d is 0): `3 of 8` is 38% (37.5). */
export const pdiscoveryPercent = (n, d) => d <= 0 ? '0%' : `${Math.floor((200 * n + d) / (2 * d))}%`;
const FATAL = {
    'no-case': 'no case written', 'no-activity': 'no activity written', 'bad-time': 'finish time not read', 'bad-start': 'start time not read', 'start-after-finish': 'start time after the finish time',
    'limit-events': 'over the limit of 500 events', 'limit-cases': 'over the limit of 60 cases', 'limit-activities': 'over the limit of 30 activities',
};
/**
 * The places of the activities in the graph. Rows run from top to bottom. The activities are walked depth first: the walk starts at the activities that began a case (in the order of the activities), then at every activity not
 * yet reached (in the order of the activities); from an activity the edges are taken in the order of the activity they lead to (the order of the edges when two lead to the same one). An edge that leads to an activity still being
 * walked (an activity that is above it on the current path, or the activity itself) is a back edge; every other edge is forward. The row of an activity is 0 when no forward edge leads to it, otherwise 1 more than the largest row
 * of the activities a forward edge leads from. Within a row the activities stand in the order of the activities.
 */
export function pdiscoveryLayout(activityCount, edges, starts) {
    const out = Array.from({ length: activityCount }, () => []);
    edges.forEach((e, i) => out[e.from].push(i));
    for (const list of out)
        list.sort((a, b) => edges[a].to - edges[b].to || a - b);
    const state = Array.from({ length: activityCount }, () => 0), back = edges.map(() => false), post = [];
    const walk = (u) => {
        state[u] = 1;
        for (const i of out[u]) {
            const v = edges[i].to;
            if (state[v] === 1)
                back[i] = true;
            else if (state[v] === 0)
                walk(v);
        }
        state[u] = 2;
        post.push(u);
    };
    const roots = [...starts.filter(s => s >= 0 && s < activityCount), ...Array.from({ length: activityCount }, (_, i) => i)];
    for (const r of roots)
        if (state[r] === 0)
            walk(r);
    const rank = Array.from({ length: activityCount }, () => 0), into = Array.from({ length: activityCount }, () => []);
    edges.forEach((e, i) => { if (!back[i])
        into[e.to].push(e.from); });
    for (const v of [...post].reverse())
        rank[v] = into[v].length ? 1 + Math.max(...into[v].map(u => rank[u])) : 0;
    const rowCount = activityCount ? Math.max(...rank) + 1 : 0;
    const rows = Array.from({ length: rowCount }, (_, r) => Array.from({ length: activityCount }, (_, i) => i).filter(i => rank[i] === r));
    return { rank, back, rows };
}
export function computeDiscovery(eventsIn, strays = []) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], notes = [];
    // What is written on an element that is not read, so that no authored text is lost.
    const written = (e) => {
        const parts = [text(e.title) && `title ${text(e.title)}`, text(e.case) && `case ${text(e.case)}`, text(e.activity) && `activity ${text(e.activity)}`, text(e.at) && `at ${text(e.at)}`, text(e.start) && `start ${text(e.start)}`].filter(Boolean);
        return (parts.length ? parts.join(', ') : 'nothing else written') + (text(e.note) ? `: ${text(e.note)}` : '');
    };
    for (const s of strays) {
        add('SBN-PDISCOVERY-OUTSIDE', s.what === 'container' ? 'A process-discovery view reads events only: a container is not read' : 'A process-discovery view reads events only: a relation is not read', s.key, true);
        notDrawn.push(`Not read (${s.what === 'container' ? 'a container' : 'a relation'}): ${s.title || 'no title'}`);
    }
    // The events: the kind, then the case, the activity and the finish time, then the readings of eventlog.ts.
    const inputs = [], byId = new Map();
    eventsIn.forEach((e, order) => {
        const kind = text(e.kind);
        if (kind === '') {
            add('SBN-PDISCOVERY-KIND', 'This element needs a kind (event)', e.key, false, true);
            notDrawn.push(`Not read (no kind written): ${written(e)}`);
            return;
        }
        if (kind !== PDISCOVERY_KIND) {
            add('SBN-PDISCOVERY-KIND', `An element kind must be event: ${kind}`, e.key, true);
            notDrawn.push(`Not read (kind written: ${kind}): ${written(e)}`);
            return;
        }
        const missing = [text(e.case) === '' && 'case', text(e.activity) === '' && 'activity', text(e.at) === '' && 'at'].filter(Boolean);
        if (missing.length) {
            add('SBN-PDISCOVERY-EVENT', `An event needs ${missing.map(m => m === 'at' ? 'its finish time (at)' : 'its ' + m).join(', ')}`, e.key, false, true);
            notDrawn.push(`Event not read (${missing.map(m => m === 'at' ? 'no finish time written' : 'no ' + m + ' written').join(', ')}): ${written(e)}`);
            return;
        }
        byId.set(e.key, e);
        inputs.push({ id: e.key, caseId: text(e.case), activity: text(e.activity), at: text(e.at), ...(text(e.start) ? { start: text(e.start) } : {}), order });
    });
    const log = buildEventLog(inputs);
    for (const err of log.errors) {
        const e = byId.get(err.eventId), limit = err.code.startsWith('limit-');
        add(limit ? 'SBN-PDISCOVERY-LIMIT' : 'SBN-PDISCOVERY-EVENT', err.message, e.key, true);
        notDrawn.push(`Event not read (${FATAL[err.code]}): ${written(e)}`);
    }
    const readIds = new Set(log.cases.flatMap(c => c.events.map(e => e.id)));
    // The activities, the starts and ends, and the edges (one for each ordered pair that was seen).
    const index = new Map(log.activities.map((a, i) => [a, i]));
    const events = log.activities.map(() => 0), starts = log.activities.map(() => 0), ends = log.activities.map(() => 0);
    const edgeAt = new Map(), edgeList = [];
    for (const c of log.cases) {
        for (const e of c.events)
            events[index.get(e.activity)]++;
        starts[index.get(c.trace[0])]++;
        ends[index.get(c.trace[c.trace.length - 1])]++;
        for (let i = 1; i < c.trace.length; i++) {
            const from = index.get(c.trace[i - 1]), to = index.get(c.trace[i]), k = `${from}:${to}`, at = edgeAt.get(k);
            if (at === undefined) {
                edgeAt.set(k, edgeList.length);
                edgeList.push({ from, to, count: 1 });
            }
            else
                edgeList[at].count++;
        }
    }
    const activities = log.activities.map((name, i) => ({ name, events: events[i], starts: starts[i], ends: ends[i] }));
    const total = log.cases.length;
    const variants = log.variants.map((v, i) => ({ id: `V${i + 1}`, trace: v.trace, cases: v.cases, count: v.count, share: pdiscoveryPercent(v.count, total) }));
    const variantOf = new Map();
    for (const v of variants)
        for (const c of v.cases)
            variantOf.set(c, v.id);
    const cases = log.cases.map(c => ({ id: c.id, events: c.events.length, variant: variantOf.get(c.id), first: c.events[0].atText, last: c.events[c.events.length - 1].atText }));
    // The checks of what was read: names that differ only in capitals or spacing, events with the same time, events written twice.
    for (const [list, what] of [[log.cases.map(c => c.id), 'cases'], [log.activities, 'activities']]) {
        const seen = new Map();
        for (const name of list) {
            const f = fold(name), prior = seen.get(f);
            if (prior !== undefined)
                add('SBN-PDISCOVERY-SIMILAR', `Two ${what} differ only in capital letters or spacing and are counted as two: ${prior} and ${name}`);
            else
                seen.set(f, name);
        }
    }
    for (const c of log.cases) {
        const byTime = new Map();
        for (const e of c.events) {
            const g = byTime.get(e.at);
            if (g)
                g.push(e);
            else
                byTime.set(e.at, [e]);
        }
        for (const g of byTime.values()) {
            if (g.length < 2)
                continue;
            const seenActivity = new Set();
            let tied = false;
            for (const e of g) {
                if (seenActivity.has(e.activity))
                    add('SBN-PDISCOVERY-DUPLICATE', `Case ${c.id} has the activity ${e.activity} twice at ${e.atText}; both are counted`, e.id);
                else {
                    if (seenActivity.size > 0 && !tied) {
                        tied = true;
                        add('SBN-PDISCOVERY-TIE', `Case ${c.id}: ${g.map(x => x.activity).join(' and ')} have the same finish time ${e.atText}; the order written is used`, e.id);
                    }
                    seenActivity.add(e.activity);
                }
            }
        }
    }
    if (log.eventCount === 0)
        add('SBN-PDISCOVERY-EMPTY', 'No event is read');
    // The notes of the events read, in the order written, and the two lines about what an event carries that this view does not draw.
    let titled = 0, started = 0;
    for (const e of eventsIn) {
        if (!readIds.has(e.key))
            continue;
        if (text(e.title))
            titled++;
        if (text(e.start))
            started++;
        if (text(e.note))
            notes.push(`Case ${text(e.case)}, ${text(e.activity)}: ${text(e.note)}`);
    }
    if (titled)
        notDrawn.push(`Event titles are not drawn (${plural(titled, 'event', 'events')} read ${titled === 1 ? 'has' : 'have'} one); an event is read from its case, activity and times`);
    if (started)
        notDrawn.push(`Start times are not used in this view (${plural(started, 'event', 'events')} read ${started === 1 ? 'carries' : 'carry'} one)`);
    const layout = pdiscoveryLayout(activities.length, edgeList, activities.map((a, i) => a.starts > 0 ? i : -1).filter(i => i >= 0));
    return { activities, edges: edgeList, variants, cases, eventsRead: log.eventCount, layout, notes, notDrawn, issues };
}
//# sourceMappingURL=pdiscovery.js.map