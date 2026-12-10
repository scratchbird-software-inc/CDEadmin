// Mermaid pie → DDN chart.basic@1 with the pie mark. Each slice is a data record; the view binds label and value.
import { label, Names, Notes, q, Writer } from '../common.js';
/** Write the data records and the chart view that selects them. `options` are the view's projection options. */
export function writeChart(out, names, spec) {
    const ids = spec.rows.map((_, i) => names.fresh(`data::${i + 1}`));
    spec.rows.forEach((row, i) => {
        out.line(0, `element ${q(ids[i])} as record`).line(1, 'with');
        out.block(2, { id: ids[i], title: row.title, metadata: { x_record: row.fields } });
        out.blank();
    });
    out.line(0, `view ${q(spec.viewName)} as ${spec.profile}`).line(1, 'with');
    out.block(2, {
        ...(spec.title ? { title: spec.title } : {}),
        ...(spec.legendNone ? { legend: { placement: 'none' } } : {}),
        projection: { options: { records: ids.map(id => ({ id })), ...spec.options } },
    });
}
/** Split a comma-separated list, keeping commas inside double or single quotes. */
export function splitList(text) {
    const parts = [];
    let current = '', quote = '';
    for (const ch of text) {
        if (quote) {
            current += ch;
            if (ch === quote)
                quote = '';
        }
        else if (ch === '"' || ch === "'") {
            quote = ch;
            current += ch;
        }
        else if (ch === ',') {
            parts.push(current.trim());
            current = '';
        }
        else
            current += ch;
    }
    if (current.trim() || parts.length)
        parts.push(current.trim());
    return parts;
}
/** A finite number from source text, or undefined. */
export function toNumber(text) {
    const t = text.trim();
    if (!/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t))
        return undefined;
    const n = Number(t);
    return Number.isFinite(n) ? n : undefined;
}
export function pie(lines, title, notes) {
    const head = lines[0], first = head?.n ?? 0;
    let showData = false, heading = title;
    const header = /^\s*pie\b\s*(.*)$/.exec(head?.text ?? '');
    if (header) {
        let rest = header[1].trim();
        const sd = /^showData\b\s*/.exec(rest);
        if (sd) {
            showData = true;
            rest = rest.slice(sd[0].length);
        }
        const t = /^title\s+(.*)$/.exec(rest);
        if (t)
            heading = label(t[1]);
        else if (rest)
            notes.unsupported(first, 'Header text not understood: ' + rest);
    }
    const slices = new Map();
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title(?:\s+(.*))?$/.exec(t))) {
            if (m[1])
                heading = label(m[1]);
            continue;
        }
        if (/^(accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/[\s:{]/)[0]}" not carried`);
            continue;
        }
        if (/^showData$/.test(t)) {
            showData = true;
            continue;
        }
        if ((m = /^"((?:[^"]|"")*)"\s*:\s*(\S+)$/.exec(t)) || (m = /^'([^']*)'\s*:\s*(\S+)$/.exec(t))) {
            const value = toNumber(m[2]);
            if (value === undefined) {
                notes.unsupported(n, `Slice value is not a number: ${m[2]}`);
                continue;
            }
            if (value < 0) {
                notes.unsupported(n, `Slice "${m[1]}" has a negative value, which a pie cannot show`);
                continue;
            }
            const name = m[1].replace(/""/g, '"');
            if (slices.has(name))
                notes.approximated(n, `Slice "${name}" is repeated; the later value replaces the earlier one, as Mermaid does`);
            slices.set(name, { value, line: n });
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (!slices.size) {
        notes.unsupported(first, 'The pie has no slices to draw');
        return { ddn: '', diagram: 'pie', report: notes.list };
    }
    if (!showData)
        notes.approximated(first, 'DDN lists each slice with its value in the legend; Mermaid shows values only with showData');
    const names = new Names(), out = new Writer();
    out.line(0, 'version ddn-next-1').blank();
    writeChart(out, names, {
        profile: 'chart.basic@1', viewName: names.fresh(heading ?? 'Pie'), ...(heading ? { title: heading } : {}),
        rows: [...slices].map(([name, s]) => ({ title: name, fields: { category: name, value: s.value } })),
        options: { mark: 'pie', x: 'metadata.x_record.category', y: 'metadata.x_record.value' },
    });
    return { ddn: out.toString(), diagram: 'pie', profile: 'chart.basic@1', report: notes.list };
}
//# sourceMappingURL=pie.js.map