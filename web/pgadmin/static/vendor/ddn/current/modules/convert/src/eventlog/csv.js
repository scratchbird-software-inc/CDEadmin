// Event logs as CSV <-> the events of process.discovery@1, process.conformance@1 or process.performance@1.
// Import: a header row names the columns; the case, activity, finish time, optional start time and optional resource columns are
// found from a list of common names, or named with the `map` option. Export: header `case,activity,start,timestamp`, one row per event.
import { Notes } from '../common.js';
import { EVENT_VIEWS, eventsToSbn, isEventView, readEvents } from './events.js';
export const CSV_COLUMNS = {
    case: ['case', 'case id', 'caseid', 'case:concept:name', 'case concept name', 'case number', 'case key', 'trace', 'trace id', 'traceid', 'process instance', 'process instance id', 'instance', 'instance id', 'ticket', 'ticket id'],
    activity: ['activity', 'activity name', 'concept:name', 'concept name', 'event', 'event name', 'event type', 'task', 'task name', 'step', 'action', 'operation'],
    time: ['timestamp', 'time:timestamp', 'time timestamp', 'finish time', 'finish', 'finished', 'end time', 'end timestamp', 'end', 'end date', 'complete time', 'complete timestamp', 'completion time', 'complete', 'completed', 'datetime', 'date time', 'time', 'date'],
    start: ['start time', 'start timestamp', 'start', 'started', 'start date', 'begin time', 'begin'],
    resource: ['resource', 'org:resource', 'org resource', 'user', 'actor', 'performer', 'employee', 'owner', 'agent'],
};
const ROLES = Object.keys(CSV_COLUMNS);
const norm = (h) => h.trim().toLowerCase().replace(/[_\-\s]+/g, ' ');
const MAX_BYTES = 20_000_000;
/** Split CSV text into rows of fields (RFC 4180 quoting; the delimiter is the comma, semicolon or tab that the header uses most). */
export function parseCsv(input) {
    const text = input.replace(/^﻿/, '');
    const firstLine = text.split(/\r\n|\r|\n/, 1)[0] ?? '';
    const count = (d) => { let n = 0, inq = false; for (const c of firstLine) {
        if (c === '"')
            inq = !inq;
        else if (c === d && !inq)
            n++;
    } return n; };
    const best = [',', ';', '\t'].map(d => ({ d, n: count(d) })).sort((a, b) => b.n - a.n)[0];
    const delimiter = best.n > 0 ? best.d : ',';
    const rows = [];
    let fields = [], field = '', inq = false, line = 1, rowLine = 1, any = false;
    const endRow = () => { fields.push(field); if (any || fields.length > 1 || fields[0] !== '')
        rows.push({ line: rowLine, fields }); fields = []; field = ''; any = false; };
    for (let i = 0; i < text.length; i++) {
        const c = text[i];
        if (inq) {
            if (c === '"') {
                if (text[i + 1] === '"') {
                    field += '"';
                    i++;
                }
                else
                    inq = false;
            }
            else {
                if (c === '\n')
                    line++;
                field += c;
            }
            continue;
        }
        if (c === '"' && field === '') {
            inq = true;
            any = true;
        }
        else if (c === delimiter) {
            fields.push(field);
            field = '';
            any = true;
        }
        else if (c === '\r' || c === '\n') {
            if (c === '\r' && text[i + 1] === '\n')
                i++;
            endRow();
            line++;
            rowLine = line;
        }
        else {
            field += c;
            any = true;
        }
    }
    if (field !== '' || fields.length || any)
        endRow();
    return { rows, delimiter, unclosed: inq };
}
/** Convert an event log in CSV (with a header row) to SBN. Never throws. */
export function fromCsvEvents(source, options = {}) {
    const notes = new Notes();
    const view = options.view === undefined ? 'discovery' : isEventView(options.view) ? options.view : 'discovery';
    const empty = (message) => ({ sbn: '', diagram: 'csv-events', report: [...notes.list, { line: 0, kind: 'unsupported', message }] });
    try {
        if (options.view !== undefined && !isEventView(options.view))
            return empty(`"${options.view}" is not an event view; use discovery, conformance or performance`);
        let text = String(source ?? '');
        if (!text.trim())
            return empty('No event log found');
        if (text.length > MAX_BYTES) {
            notes.unsupported(1, `The file is larger than ${MAX_BYTES / 1_000_000} MB; only the first ${MAX_BYTES / 1_000_000} MB was read`);
            text = text.slice(0, MAX_BYTES);
        }
        const csv = parseCsv(text);
        if (csv.unclosed)
            notes.unsupported(csv.rows.at(-1)?.line ?? 1, 'A quoted field is not closed; the rest of the file is read as that field');
        const [head, ...body] = csv.rows;
        if (!head)
            return empty('No event log found');
        const headers = head.fields.map(h => h.trim());
        const column = {};
        for (const [key, name] of Object.entries(options.map ?? {})) {
            if (!ROLES.includes(key))
                return empty(`"${key}" is not a column role; use case, activity, time, start or resource`);
            const at = headers.findIndex(h => norm(h) === norm(name));
            if (at < 0)
                return empty(`The column "${name}" given for ${key} is not in the header (the columns are: ${headers.join(', ')})`);
            column[key] = at;
        }
        for (const role of ROLES) {
            if (column[role] !== undefined)
                continue;
            for (const candidate of CSV_COLUMNS[role]) {
                const at = headers.findIndex((h, i) => norm(h) === candidate && !Object.values(column).includes(i));
                if (at >= 0) {
                    column[role] = at;
                    break;
                }
            }
        }
        const missing = ['case', 'activity', 'time'].filter(r => column[r] === undefined);
        if (missing.length)
            return empty(`The header has no column for ${missing.join(', ')} (the columns are: ${headers.join(', ')}). Name them with the map option, for example case=Order,activity=Task,time=Finished. Common names read: ${missing.map(r => `${r}: ${CSV_COLUMNS[r].slice(0, 6).join(', ')}...`).join('; ')}`);
        const used = new Set(Object.values(column));
        notes.approximated(head.line, `Columns read: case = "${headers[column.case]}", activity = "${headers[column.activity]}", finish time = "${headers[column.time]}"${column.start !== undefined ? `, start time = "${headers[column.start]}"` : ''} (delimiter ${csv.delimiter === '\t' ? 'tab' : `"${csv.delimiter}"`})`);
        if (column.resource !== undefined)
            notes.dropped(head.line, `The resource column "${headers[column.resource]}" is not carried: an SBN event holds a case, an activity, a finish time and a start time only`);
        const other = headers.filter((h, i) => !used.has(i));
        if (other.length)
            notes.dropped(head.line, `Columns not carried: ${other.slice(0, 12).map(h => `"${h}"`).join(', ')}${other.length > 12 ? `, and ${other.length - 12} more` : ''}`);
        const events = [];
        let ragged = 0;
        for (const row of body) {
            if (row.fields.length !== headers.length)
                ragged++;
            const f = (i) => i === undefined ? '' : (row.fields[i] ?? '').trim();
            events.push({ line: row.line, caseId: f(column.case), activity: f(column.activity), at: f(column.time), ...(column.start !== undefined ? { start: f(column.start) } : {}) });
        }
        if (ragged)
            notes.approximated(0, `${ragged} row${ragged === 1 ? ' has' : 's have'} a different number of fields than the header; missing fields are read as empty and extra ones are ignored`);
        if (!events.length)
            return empty('The file has a header and no events');
        const result = eventsToSbn(events, view, options.title?.trim() || 'Event log', notes);
        if (!result.carried)
            return empty('No event could be carried');
        return { sbn: result.sbn, diagram: 'csv-events', profile: EVENT_VIEWS[view].profile, report: notes.list };
    }
    catch (error) {
        return empty('The file could not be read: ' + (error instanceof Error ? error.message : String(error)));
    }
}
const cell = (v) => /[",\r\n]|^\s|\s$/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
/** Export the events of the first event-log view of SBN text as CSV: `case,activity,start,timestamp` (no start column when no event has a start). Never throws. */
export function toCsvEvents(sbn) {
    const notes = new Notes();
    try {
        const read = readEvents(sbn, notes);
        if (!read)
            return { text: '', format: 'csv-events', report: [...notes.list, { line: 0, kind: 'unsupported', message: 'Nothing was exported' }] };
        if (!read.events.length)
            return { text: '', format: 'csv-events', profile: read.view.profile, report: [...notes.list, { line: 0, kind: 'unsupported', message: 'The view has no event to export' }] };
        const withStart = read.events.some(e => e.start !== undefined && e.start.trim() !== '');
        let text = ['case', 'activity', ...(withStart ? ['start'] : []), 'timestamp'].join(',') + '\n';
        for (const e of read.events)
            text += [cell(e.caseId.trim()), cell(e.activity.trim()), ...(withStart ? [cell((e.start ?? '').trim())] : []), cell(e.at.trim())].join(',') + '\n';
        return { text, format: 'csv-events', profile: read.view.profile, report: notes.list };
    }
    catch (error) {
        return { text: '', format: 'csv-events', report: [...notes.list, { line: 0, kind: 'unsupported', message: 'The SBN text could not be exported: ' + (error instanceof Error ? error.message : String(error)) }] };
    }
}
//# sourceMappingURL=csv.js.map