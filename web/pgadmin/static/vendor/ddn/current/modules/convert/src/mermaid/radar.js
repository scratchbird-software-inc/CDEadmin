// Mermaid radar-beta → DDN chart.radar@1. Each (curve, axis) value becomes one record: x = axis, y = score, series = curve.
import { label, Names, Notes, Writer } from '../common.js';
import { splitList, toNumber, writeChart } from './pie.js';
/** "id" or id["Label"] or id["Label"]{...}: returns the id, the optional label, and the text after it. */
function head(text) {
    const m = /^([\w-]+)\s*(?:\[\s*("[^"]*"|'[^']*'|[^\]]*?)\s*\])?\s*([\s\S]*)$/.exec(text.trim());
    return m ? { id: m[1], ...(m[2] !== undefined ? { name: label(m[2]) } : {}), rest: m[3] } : undefined;
}
export function radar(lines, title, notes) {
    const first = lines[0]?.n ?? 0;
    let heading = title, legend = true;
    const axes = [], curves = [];
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title(?:\s+(.*))?$/.exec(t))) {
            if (m[1])
                heading = label(m[1]);
            continue;
        }
        if ((m = /^axis\s+(.*)$/.exec(t))) {
            for (const part of splitList(m[1])) {
                const h = head(part);
                if (!h || h.rest)
                    notes.unsupported(n, 'Axis not understood: ' + part);
                else
                    axes.push({ id: h.id, name: h.name ?? h.id });
            }
            continue;
        }
        if ((m = /^curve\s+(.*)$/.exec(t))) {
            // Curves may be separated by commas outside the braces.
            const specs = [];
            let depth = 0, current = '', quote = '';
            for (const ch of m[1]) {
                if (quote) {
                    if (ch === quote)
                        quote = '';
                }
                else if (ch === '"' || ch === "'")
                    quote = ch;
                else if (ch === '{')
                    depth++;
                else if (ch === '}')
                    depth--;
                else if (ch === ',' && depth === 0) {
                    specs.push(current);
                    current = '';
                    continue;
                }
                current += ch;
            }
            if (current.trim())
                specs.push(current);
            for (const spec of specs) {
                const h = head(spec), body = /^\{([\s\S]*)\}\s*$/.exec(h?.rest ?? '');
                if (!h || !body) {
                    notes.unsupported(n, 'Curve not understood: ' + spec.trim());
                    continue;
                }
                curves.push({ id: h.id, name: h.name ?? h.id, entries: splitList(body[1]), line: n });
            }
            continue;
        }
        if ((m = /^showLegend\s+(true|false)$/i.exec(t))) {
            legend = m[1].toLowerCase() === 'true';
            continue;
        }
        if ((m = /^(max|min|ticks|graticule)\b\s*(.*)$/.exec(t))) {
            notes.dropped(n, `"${m[1]} ${m[2]}" not carried (DDN draws one shared scale from 0 to the largest value, with its own rings)`);
            continue;
        }
        if (/^(classDef|accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/[\s:{]/)[0]}" not carried`);
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (!axes.length || !curves.length) {
        notes.unsupported(first, !axes.length ? 'The radar has no axes to draw' : 'The radar has no curves to draw');
        return { ddn: '', diagram: 'radar-beta', report: notes.list };
    }
    const rows = [];
    const names = new Names();
    for (const c of curves) {
        const scores = new Map();
        let bad = false;
        c.entries.forEach((entry, i) => {
            const keyed = /^([\w-]+)\s*:\s*(.+)$/.exec(entry), axis = keyed ? axes.find(a => a.id === keyed[1]) : axes[i], value = toNumber(keyed ? keyed[2] : entry);
            if (!axis) {
                notes.unsupported(c.line, `Curve "${c.name}": ${keyed ? `no axis "${keyed[1]}"` : `more values than the ${axes.length} axes`}`);
                bad = true;
            }
            else if (value === undefined) {
                notes.unsupported(c.line, `Curve "${c.name}": value "${entry}" is not a number`);
                bad = true;
            }
            else if (value < 0) {
                notes.unsupported(c.line, `Curve "${c.name}": negative value ${value} cannot be drawn on DDN's zero-based radar scale`);
                bad = true;
            }
            else
                scores.set(axis.id, value);
        });
        const missing = axes.filter(a => !scores.has(a.id));
        if (!bad && missing.length) {
            notes.unsupported(c.line, `Curve "${c.name}" has no value for ${missing.map(a => a.name).join(', ')}; DDN radar needs every axis for every curve`);
            bad = true;
        }
        if (bad) {
            notes.unsupported(c.line, `Curve "${c.name}" is left out`);
            continue;
        }
        const series = names.name(c.name);
        for (const a of axes)
            rows.push({ title: `${series} / ${a.name}`, fields: { axis: a.name, score: scores.get(a.id), curve: series } });
    }
    if (!rows.length) {
        notes.unsupported(first, 'No curve could be converted');
        return { ddn: '', diagram: 'radar-beta', report: notes.list };
    }
    const dup = axes.find((a, i) => axes.findIndex(b => b.name === a.name) !== i);
    if (dup)
        notes.approximated(first, `Axis name "${dup.name}" is used twice; DDN joins their values`);
    const viewNames = new Names(), out = new Writer();
    out.line(0, 'version ddn-next-1').blank();
    writeChart(out, viewNames, {
        profile: 'chart.radar@1', viewName: viewNames.fresh(heading ?? 'Radar'), ...(heading ? { title: heading } : {}), ...(legend ? {} : { legendNone: true }), rows,
        options: { mark: 'radar', x: 'metadata.x_record.axis', y: 'metadata.x_record.score', series: 'metadata.x_record.curve' },
    });
    return { ddn: out.toString(), diagram: 'radar-beta', profile: 'chart.radar@1', report: notes.list };
}
//# sourceMappingURL=radar.js.map