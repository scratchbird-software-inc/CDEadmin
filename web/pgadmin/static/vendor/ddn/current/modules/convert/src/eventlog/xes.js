// Event logs as XES (IEEE 1849, the XML interchange format of process mining) <-> the events of process.discovery@1,
// process.conformance@1 or process.performance@1.
// Import: a trace is a case (its concept:name), an event's concept:name is the activity and its time:timestamp the finish time. A
// lifecycle:transition of "start" is paired with the next "complete" of the same activity in the same trace and becomes the start time.
// Export: one trace for each case; an event with a start time is written as a start event and a complete event.
import { Notes } from '../common.js';
import { attr, kid, kids, parseXml } from '../bpmn/xml.js';
import { EVENT_VIEWS, eventsToSbn, isEventView, readEvents } from './events.js';
const VALUE_TYPES = new Set(['string', 'date', 'int', 'float', 'boolean', 'id', 'list', 'container']);
/** The value of the attribute with this key among an element's direct children (any XES attribute type). */
const xesAttr = (node, key) => {
    for (const c of node.children)
        if (VALUE_TYPES.has(c.local) && attr(c, 'key') === key)
            return attr(c, 'value');
    return undefined;
};
/** Convert an XES event log to SBN. Never throws. */
export function fromXes(source, options = {}) {
    const notes = new Notes();
    const view = options.view === undefined ? 'discovery' : isEventView(options.view) ? options.view : 'discovery';
    const empty = (message) => ({ sbn: '', diagram: 'xes', report: [...notes.list, { line: 0, kind: 'unsupported', message }] });
    try {
        if (options.view !== undefined && !isEventView(options.view))
            return empty(`"${options.view}" is not an event view; use discovery, conformance or performance`);
        const text = String(source ?? '');
        if (!text.trim())
            return empty('No XES found');
        const xml = parseXml(text);
        for (const p of xml.problems)
            notes.unsupported(p.line, p.message);
        const root = xml.root;
        if (!root || root.local !== 'log')
            return empty(root ? `The file is "${root.name}", not XES (<log>)` : 'No XES found');
        const title = (xesAttr(root, 'concept:name') ?? '').trim() || 'Event log';
        for (const c of kids(root, 'classifier')) {
            const keys = (attr(c, 'keys') ?? '').trim();
            if (keys && keys !== 'concept:name')
                notes.approximated(c.line, `The classifier "${attr(c, 'name') ?? ''}" (${keys}) is not used: the activity is always the concept:name of the event`);
        }
        const traces = kids(root, 'trace');
        if (!traces.length)
            return empty('The file has no <trace>');
        const events = [];
        const dropped = new Map();
        const drop = (key, line) => { const e = dropped.get(key); if (e)
            e.count++;
        else
            dropped.set(key, { count: 1, line }); };
        const seenCases = new Set();
        let unnamed = 0, repeated = 0, resources = 0, extra = false;
        traces.forEach((trace, index) => {
            let caseId = (xesAttr(trace, 'concept:name') ?? '').trim();
            if (!caseId) {
                caseId = `trace ${index + 1}`;
                unnamed++;
            }
            else if (seenCases.has(caseId))
                repeated++;
            seenCases.add(caseId);
            const pending = new Map();
            for (const ev of kids(trace, 'event')) {
                const activity = (xesAttr(ev, 'concept:name') ?? '').trim(), stamp = xesAttr(ev, 'time:timestamp') ?? '';
                const transition = (xesAttr(ev, 'lifecycle:transition') ?? 'complete').trim().toLowerCase();
                if (xesAttr(ev, 'org:resource') !== undefined)
                    resources++;
                if (ev.children.some(c => !['concept:name', 'time:timestamp', 'lifecycle:transition', 'lifecycle:model', 'org:resource'].includes(attr(c, 'key') ?? '')))
                    extra = true;
                if (transition === 'start') {
                    const list = pending.get(activity) ?? [];
                    list.push({ at: stamp });
                    pending.set(activity, list);
                    continue;
                }
                if (transition !== 'complete') {
                    drop(`transition ${transition}`, ev.line);
                    continue;
                }
                const start = pending.get(activity)?.shift();
                events.push({ line: ev.line, caseId, activity, at: stamp, ...(start ? { start: start.at } : {}) });
            }
            for (const list of pending.values())
                for (const _ of list)
                    drop('start without complete', trace.line);
        });
        for (const [key, e] of dropped)
            notes.dropped(e.line, key === 'start without complete' ? `${e.count} start event${e.count === 1 ? '' : 's'} with no complete event after ${e.count === 1 ? 'it' : 'them'} ${e.count === 1 ? 'is' : 'are'} not carried (the first trace is reported here)` : `${e.count} event${e.count === 1 ? '' : 's'} with the lifecycle transition "${key.slice(11)}" ${e.count === 1 ? 'is' : 'are'} not carried: only start and complete are read (the first is reported here)`);
        if (unnamed)
            notes.approximated(0, `${unnamed} trace${unnamed === 1 ? ' has' : 's have'} no concept:name and ${unnamed === 1 ? 'is' : 'are'} called "trace N" by position`);
        if (repeated)
            notes.approximated(0, `${repeated} trace${repeated === 1 ? ' has' : 's have'} the same concept:name as an earlier trace; SBN joins events with one case name into one case`);
        if (resources)
            notes.dropped(0, `The org:resource of ${resources} event${resources === 1 ? '' : 's'} is not carried: an SBN event holds a case, an activity, a finish time and a start time only`);
        if (extra)
            notes.dropped(0, 'Other attributes of events (and attributes of traces and of the log) are not carried');
        if (!events.length)
            return empty('The log has no event that can be carried');
        const result = eventsToSbn(events, view, title, notes);
        if (!result.carried)
            return empty('No event could be carried');
        return { sbn: result.sbn, diagram: 'xes', profile: EVENT_VIEWS[view].profile, report: notes.list };
    }
    catch (error) {
        return empty('The file could not be read: ' + (error instanceof Error ? error.message : String(error)));
    }
}
const esc = (v) => v.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/\t/g, '&#9;').replace(/\n/g, '&#10;').replace(/\r/g, '&#13;').replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g, ' ');
/** Export the events of the first event-log view of SBN text as XES. Never throws. */
export function toXes(sbn) {
    const notes = new Notes();
    const fail = (message, profile) => ({ text: '', format: 'xes', ...(profile ? { profile } : {}), report: [...notes.list, { line: 0, kind: 'unsupported', message }] });
    try {
        const read = readEvents(sbn, notes);
        if (!read)
            return fail('Nothing was exported');
        if (!read.log.cases.length)
            return fail('The view has no event to export', read.view.profile);
        const byName = new Map(read.events.map(e => [e.name, e]));
        const lifecycle = read.log.cases.some(c => c.events.some(e => e.start !== undefined));
        const stamp = (ms) => new Date(ms).toISOString();
        let title = read.view.title?.trim();
        if (!title)
            title = 'Event log';
        let x = '<?xml version="1.0" encoding="UTF-8"?>\n<log xes.version="1.0" xes.features="" xmlns="http://www.xes-standard.org/">\n';
        x += '    <extension name="Concept" prefix="concept" uri="http://www.xes-standard.org/concept.xesext"/>\n    <extension name="Time" prefix="time" uri="http://www.xes-standard.org/time.xesext"/>\n';
        if (lifecycle)
            x += '    <extension name="Lifecycle" prefix="lifecycle" uri="http://www.xes-standard.org/lifecycle.xesext"/>\n';
        x += '    <global scope="trace">\n        <string key="concept:name" value="__INVALID__"/>\n    </global>\n    <global scope="event">\n        <string key="concept:name" value="__INVALID__"/>\n        <date key="time:timestamp" value="1970-01-01T00:00:00.000Z"/>\n';
        if (lifecycle)
            x += '        <string key="lifecycle:transition" value="complete"/>\n';
        x += '    </global>\n    <classifier name="Activity" keys="concept:name"/>\n';
        x += `    <string key="concept:name" value="${esc(title)}"/>\n`;
        for (const c of read.log.cases) {
            x += `    <trace>\n        <string key="concept:name" value="${esc(c.id)}"/>\n`;
            const rows = [];
            for (const e of c.events) {
                const src = byName.get(e.id);
                const order = src?.order ?? e.order;
                const one = (t, transition) => `        <event>\n            <string key="concept:name" value="${esc(e.activity)}"/>\n            <date key="time:timestamp" value="${stamp(t)}"/>\n${transition ? `            <string key="lifecycle:transition" value="${transition}"/>\n` : ''}        </event>\n`;
                if (e.start !== undefined)
                    rows.push({ t: e.start, seq: order * 2, xml: one(e.start, 'start') });
                rows.push({ t: e.at, seq: order * 2 + 1, xml: one(e.at, lifecycle ? 'complete' : undefined) });
            }
            rows.sort((a, b) => a.t - b.t || a.seq - b.seq);
            for (const r of rows)
                x += r.xml;
            x += '    </trace>\n';
        }
        x += '</log>\n';
        if (lifecycle)
            notes.approximated(0, 'An event with a start time is written as a start event and a complete event; reading it back pairs each start with the next complete of the same activity in the case (events of one activity that overlap in a case may be paired differently)');
        return { text: x, format: 'xes', profile: read.view.profile, report: notes.list };
    }
    catch (error) {
        return fail('The SBN text could not be exported: ' + (error instanceof Error ? error.message : String(error)));
    }
}
//# sourceMappingURL=xes.js.map