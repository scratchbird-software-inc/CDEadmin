// Mermaid xychart-beta → DDN chart.basic@1 (bar and line marks; several series of different kinds use one layer each).
import { label, Names, Notes, Writer } from '../common.js';
import { splitList, toNumber, writeChart } from './pie.js';
export function xychart(lines, title, notes) {
    const first = lines[0]?.n ?? 0;
    let heading = title, categories, yTitle;
    const series = [];
    const header = /^\s*xychart(?:-beta)?\b\s*(.*)$/.exec(lines[0]?.text ?? '');
    const horizontal = /^horizontal\b/.test(header?.[1]?.trim() ?? '');
    if (header?.[1]?.trim() && !horizontal)
        notes.unsupported(first, 'Header text not understood: ' + header[1].trim());
    if (horizontal)
        notes.dropped(first, 'Horizontal orientation is not carried; DDN draws the chart upright');
    /** The optional quoted or bare title, then what follows it. */
    const titled = (rest) => {
        const m = /^("[^"]*"|'[^']*'|[^\[\d"'-][^\[]*?)?\s*(\[.*|-?[\d.].*)?$/.exec(rest.trim());
        const name = m?.[1] ? label(m[1]) : undefined;
        return { ...(name ? { name } : {}), tail: (m?.[2] ?? '').trim() };
    };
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
        if ((m = /^x-axis\b\s*(.*)$/.exec(t))) {
            const { name, tail } = titled(m[1]);
            if (name)
                notes.dropped(n, `x-axis title "${name}" not carried (DDN has no x-axis title)`);
            if (tail.startsWith('[') && tail.endsWith(']'))
                categories = splitList(tail.slice(1, -1)).map(c => label(c));
            else if (tail)
                notes.approximated(n, 'The x-axis range is not carried; points are labelled by position');
            continue;
        }
        if ((m = /^y-axis\b\s*(.*)$/.exec(t))) {
            const { name, tail } = titled(m[1]);
            if (name) {
                yTitle = name;
                notes.approximated(n, 'y-axis title is shown as the chart unit label');
            }
            if (tail)
                notes.dropped(n, `y-axis range ${tail} not carried (DDN scales the axis from the data)`);
            continue;
        }
        if ((m = /^(bar|line)\b\s*(.*)$/.exec(t))) {
            const { name, tail } = titled(m[2]);
            if (!tail.startsWith('[') || !tail.endsWith(']')) {
                notes.unsupported(n, `${m[1]} series needs a [value, ...] list`);
                continue;
            }
            const parts = splitList(tail.slice(1, -1)), values = parts.map(toNumber);
            if (!parts.length || values.some(v => v === undefined)) {
                notes.unsupported(n, `${m[1]} series has a value that is not a number`);
                continue;
            }
            series.push({ kind: m[1], ...(name ? { name } : {}), values: values, line: n });
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    const points = Math.max(0, ...series.map(s => s.values.length));
    if (!points) {
        notes.unsupported(first, 'The chart has no bar or line data to draw');
        return { ddn: '', diagram: 'xychart-beta', report: notes.list };
    }
    // One category label per position; unlabelled or repeated positions get distinct labels so the records stay separate.
    const labels = [], seen = new Set();
    if (!categories)
        notes.approximated(first, 'No x-axis categories are given; points are labelled 1, 2, 3 ...');
    else if (categories.length < points)
        notes.approximated(first, `The x-axis has ${categories.length} labels for ${points} points; the rest are labelled by position`);
    else if (categories.length > points)
        notes.approximated(first, `The x-axis has ${categories.length} labels but the data has ${points} points; unused labels are not drawn`);
    for (let i = 0; i < points; i++) {
        const base = categories?.[i] || String(i + 1);
        let name = base, k = 2;
        while (seen.has(name))
            name = `${base} (${k++})`;
        if (name !== base && categories?.[i])
            notes.approximated(first, `Repeated x-axis label "${base}" is written as "${name}"`);
        seen.add(name);
        labels.push(name);
    }
    const multiple = series.length > 1, kinds = new Set(series.map(s => s.kind));
    const used = new Set(), counters = { bar: 0, line: 0 };
    const seriesNames = series.map(s => {
        counters[s.kind]++;
        let name = s.name ?? `${s.kind} ${counters[s.kind]}`, k = 2;
        while (used.has(name))
            name = `${s.name ?? `${s.kind} ${counters[s.kind]}`} (${k++})`;
        used.add(name);
        if (multiple && !s.name)
            notes.approximated(s.line, `Series has no name in Mermaid; it is called "${name}"`);
        return name;
    });
    const rows = [];
    series.forEach((s, si) => s.values.forEach((value, i) => rows.push({
        title: multiple ? `${seriesNames[si]} / ${labels[i]}` : labels[i],
        fields: { category: labels[i], value, ...(multiple ? { series: seriesNames[si] } : {}) },
    })));
    const ragged = new Set(series.map(s => s.values.length)).size > 1;
    const names = new Names(), out = new Writer();
    out.line(0, 'version ddn-next-1').blank();
    writeChart(out, names, {
        profile: 'chart.basic@1', viewName: names.fresh(heading ?? 'Chart'), ...(heading ? { title: heading } : {}),
        rows,
        options: {
            mark: series[0].kind,
            x: 'metadata.x_record.category', y: 'metadata.x_record.value',
            ...(multiple ? { series: 'metadata.x_record.series' } : {}),
            ...(kinds.size > 1 ? { layers: series.map(s => ({ mark: s.kind })) } : {}),
            ...(ragged ? { series_missing: 'gap' } : {}),
            // DDN always labels the y axis; without a Mermaid y-axis title it would show the raw field path, so say "Value".
            unit: yTitle ?? 'Value',
        },
    });
    if (!yTitle)
        notes.approximated(lines[0]?.n ?? 0, 'DDN always labels the y axis; with no y-axis title in Mermaid it is labelled "Value"');
    return { ddn: out.toString(), diagram: 'xychart-beta', profile: 'chart.basic@1', report: notes.list };
}
//# sourceMappingURL=xychart.js.map