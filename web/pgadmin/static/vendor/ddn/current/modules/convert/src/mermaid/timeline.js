// Mermaid timeline → DDN. Periods that are all years or ISO dates become dated records on a time axis (timeline.basic@1);
// any other periods ("Industrial Revolution", "17th century") become ordered panels (panels.basic@1), which keep the labels exactly.
import { label, Names, Notes, q, Writer } from '../common.js';
const YEAR = /^\d{4}$/, DATE = /^\d{4}-\d{2}-\d{2}$/;
const validDate = (text) => { const d = new Date(text + 'T00:00:00Z'); return !isNaN(d.getTime()) && d.toISOString().slice(0, 10) === text; };
export function timeline(lines, title, notes) {
    const periods = [];
    let heading = title, section, previous;
    const events = (text) => text.split(':').map(label).filter(Boolean);
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title\s+(.*)$/i.exec(t))) {
            heading = label(m[1]);
            continue;
        }
        if ((m = /^section\s+(.*)$/i.exec(t))) {
            section = label(m[1]);
            previous = undefined;
            continue;
        }
        if (/^(accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/[\s:]/)[0]}" not carried`);
            continue;
        }
        if (t.startsWith(':')) {
            if (!previous) {
                notes.unsupported(n, 'Events with no period before them: ' + t);
                continue;
            }
            previous.events.push(...events(t.slice(1)));
            continue;
        }
        const colon = t.indexOf(':');
        const period = label(colon < 0 ? t : t.slice(0, colon));
        if (!period) {
            notes.unsupported(n, 'Statement not understood: ' + t);
            continue;
        }
        previous = { text: period, events: colon < 0 ? [] : events(t.slice(colon + 1)), ...(section ? { section } : {}), line: n };
        periods.push(previous);
    }
    if (!periods.length)
        return { ddn: '', diagram: 'timeline', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The timeline has no periods, so there is nothing to draw' }] };
    const dated = periods.every(p => YEAR.test(p.text) || (DATE.test(p.text) && validDate(p.text)));
    return dated ? asDates(periods, heading, notes) : asPanels(periods, heading, notes);
}
function asDates(periods, heading, notes) {
    const profile = 'timeline.basic@1', names = new Names(), out = new Writer();
    const viewName = names.fresh(heading ?? 'Timeline');
    const records = [];
    for (const p of periods) {
        const date = YEAR.test(p.text) ? p.text + '-01-01' : p.text;
        if (YEAR.test(p.text))
            notes.approximated(p.line, `Period ${p.text} is a year; its events are placed on ${date}`);
        for (const text of p.events.length ? p.events : [p.text])
            records.push({ name: names.fresh(text), text, date, period: p });
    }
    const sorted = records.every((r, i) => i === 0 || records[i - 1].date <= r.date);
    if (!sorted)
        notes.approximated(periods[0].line, 'The periods are not in date order; DDN places them on the time axis by date, not by source order');
    out.line(0, `view ${q(viewName)} as ${profile}`).line(1, 'with');
    out.block(2, { projection: { options: { records: records.map(r => ({ id: r.name })), start: 'metadata.x_record.start', end: 'metadata.x_record.end', label: 'title' } } });
    for (const r of records) {
        out.line(1, `element ${q(r.name)} as activity` + (r.name !== r.text ? ' : ' + q(r.text) : ''));
        out.line(2, 'with').block(3, { id: r.name, metadata: { x_record: { start: r.date, end: r.date, period: r.period.text, ...(r.period.section ? { section: r.period.section } : {}) } } });
    }
    return { ddn: out.toString(), diagram: 'timeline', profile, report: notes.list };
}
function asPanels(periods, heading, notes) {
    const profile = 'panels.basic@1', names = new Names(), out = new Writer();
    const viewName = names.fresh(heading ?? 'Timeline');
    // Each section is a row group: a full-width header panel, then its periods left to right, wrapping at the column count.
    const groups = [];
    for (const p of periods) {
        const last = groups[groups.length - 1];
        if (last && last.section === p.section)
            last.periods.push(p);
        else
            groups.push({ ...(p.section ? { section: p.section } : {}), periods: [p] });
    }
    const columns = Math.max(1, Math.min(12, ...[Math.max(...groups.map(g => g.periods.length))]));
    const panels = [], notesOut = [];
    let row = 0;
    for (const g of groups) {
        if (g.section)
            panels.push({ id: names.fresh(`${viewName}::panel::${g.section}`), title: g.section, row: row++, column: 0, span: columns, items: [] });
        g.periods.forEach((p, i) => {
            const items = p.events.map(text => { const note = { name: names.fresh(text), text }; notesOut.push(note); return note.name; });
            panels.push({ id: names.fresh(`${viewName}::panel::${p.text}`), title: p.text, row: row + Math.floor(i / columns), column: i % columns, span: 1, items });
        });
        row += Math.ceil(g.periods.length / columns);
    }
    if (panels.length > 80 || row > 101) {
        return { ddn: '', diagram: 'timeline', report: [...notes.list, { line: periods[0].line, kind: 'unsupported', message: 'The timeline is too large for one DDN panel view (at most 80 panels)' }] };
    }
    notes.approximated(periods[0].line, 'Periods are not dates, so they are drawn as ordered panels, not on a time axis');
    out.line(0, `view ${q(viewName)} as ${profile}`).line(1, 'with');
    out.block(2, { projection: { options: { columns, panels: panels.map(p => ({ target: { id: p.id }, kind: 'text', title: p.title })) } } });
    for (const note of notesOut) {
        out.line(1, `element ${q(note.name)} as note` + (note.name !== note.text ? ' : ' + q(note.text) : ''));
        out.line(2, 'with').block(3, { id: note.name });
    }
    for (const p of panels) {
        out.line(1, `element ${q(p.id)} as note : ${q(p.title)}`);
        out.line(2, 'with').block(3, { id: p.id, metadata: { x_record: { id: p.id, row: p.row, column: p.column, rowspan: 1, colspan: p.span, items: p.items.map(id => ({ id })) } } });
    }
    return { ddn: out.toString(), diagram: 'timeline', profile, report: notes.list };
}
//# sourceMappingURL=timeline.js.map