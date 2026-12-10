// Mermaid quadrantChart → DDN quadrant.chart@1. Axis ends and quadrant names are projection options; points are objects with x_quadrant scores.
import { label, Names, Notes, q, Writer } from '../common.js';
import { toNumber } from './pie.js';
export function quadrant(lines, title, notes) {
    const first = lines[0]?.n ?? 0;
    let heading = title;
    const options = {};
    const points = [];
    const axis = (key, text, n) => {
        const parts = text.split(/\s*-->\s*/);
        if (parts.length > 2) {
            notes.unsupported(n, `${key}-axis has more than two labels`);
            return;
        }
        const [low, high] = parts;
        if (low?.trim())
            options[`${key}_low`] = label(low);
        if (high?.trim())
            options[`${key}_high`] = label(high);
    };
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title(?:\s+(.*))?$/.exec(t))) {
            if (m[1])
                heading = label(m[1]);
            continue;
        }
        if ((m = /^([xy])-axis\b\s*(.*)$/.exec(t))) {
            axis(m[1], m[2], n);
            continue;
        }
        if ((m = /^quadrant-([1-4])\b\s*(.*)$/.exec(t))) {
            if (m[2].trim())
                options[`q${m[1]}`] = label(m[2]);
            continue;
        }
        if (/^(classDef|accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/[\s:{]/)[0]}" not carried`);
            continue;
        }
        if ((m = /^("[^"]*"|[^:]+?)\s*(:::[\w-]+)?\s*:\s*\[\s*([^,\]\s]+)\s*,\s*([^,\]\s]+)\s*\]\s*(.*)$/.exec(t))) {
            const name = label(m[1]), x = toNumber(m[3]), y = toNumber(m[4]);
            if (x === undefined || y === undefined) {
                notes.unsupported(n, `Point "${name}" has a score that is not a number`);
                continue;
            }
            if (x < 0 || x > 1 || y < 0 || y > 1) {
                notes.unsupported(n, `Point "${name}" has a score outside 0 to 1 and cannot be placed`);
                continue;
            }
            if (m[2])
                notes.dropped(n, `Style class ${m[2]} on "${name}" not carried`);
            if (m[5].trim())
                notes.dropped(n, `Point style "${m[5].trim()}" on "${name}" not carried`);
            points.push({ name, x, y, line: n });
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (!points.length && !Object.keys(options).length) {
        notes.unsupported(first, 'The quadrant chart has nothing to draw');
        return { ddn: '', diagram: 'quadrantChart', report: notes.list };
    }
    const names = new Names(), out = new Writer();
    out.line(0, 'version ddn-next-1').blank();
    out.line(0, `view ${q(names.fresh(heading ?? 'Quadrant chart'))} as quadrant.chart@1`);
    const view = { ...(heading ? { title: heading } : {}) };
    if (Object.keys(options).length)
        view.projection = { options };
    if (Object.keys(view).length)
        out.line(1, 'with').block(2, view);
    for (const p of points) {
        const name = names.fresh(p.name);
        if (name !== p.name)
            notes.approximated(p.line, `Point name "${p.name}" is repeated; this one is called "${name}"`);
        out.line(1, `element ${q(name)} as object`).line(2, 'with').block(3, { metadata: { x_quadrant: { x: p.x, y: p.y } } });
    }
    return { ddn: out.toString(), diagram: 'quadrantChart', profile: 'quadrant.chart@1', report: notes.list };
}
//# sourceMappingURL=quadrant.js.map