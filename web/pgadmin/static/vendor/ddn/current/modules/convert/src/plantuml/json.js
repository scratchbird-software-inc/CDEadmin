// PlantUML JSON (and YAML) data diagram → SBN generic diagram (sbn@1). Each JSON object or array becomes one element whose
// data table lists its plain values (key, type, value); a nested object or array is its own element, joined to its parent by
// an association labelled with the key. No SBN profile is a better fit: table.records@1 needs flat records bound to a
// projection and the tree profiles (org, wbs, chart.*) carry roles with fixed meanings that JSON keys do not have.
import { Names, q, Writer } from '../common.js';
export const DATA_PROFILE = 'sbn@1';
const MAX_NODES = 2000, MAX_DEPTH = 40;
/** JSON text to Data. Throws SyntaxError on invalid JSON. */
export function parseJson(text) {
    const convert = (v) => Array.isArray(v) ? v.map(convert) : v !== null && typeof v === 'object' ? new Map(Object.entries(v).map(([k, x]) => [k, convert(x)])) : v;
    return convert(JSON.parse(text));
}
const kindOf = (v) => v === null ? 'null' : typeof v === 'string' ? 'string' : typeof v === 'number' ? 'number' : typeof v === 'boolean' ? 'boolean' : Array.isArray(v) ? 'array' : 'object';
export const isContainerData = (v) => typeof v === "object" && v !== null;
const isContainer = (v) => typeof v === 'object' && v !== null;
/** Write Data as an SBN element tree. `line` is the source line used for reports. */
export function writeData(value, title, diagram, line, notes, viewTitle) {
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(viewTitle ?? title);
    let count = 0, truncated = false, multiline = false;
    const elements = [], links = [];
    const visit = (v, key, path, depth) => {
        const name = names.fresh(path || title);
        const element = { name, title: key, rows: [] };
        elements.push(element);
        count++;
        const entries = Array.isArray(v) ? v.map((x, i) => [`[${i}]`, x]) : v instanceof Map ? [...v] : [];
        for (const [k, x] of entries) {
            if (!isContainer(x)) {
                if (typeof x === 'string' && /[\r\n]/.test(x))
                    multiline = true;
                element.rows.push([k, kindOf(x), x === null ? '' : String(x).replace(/\s*[\r\n]+\s*/g, ' ')]);
                continue;
            }
            if (count >= MAX_NODES || depth >= MAX_DEPTH) {
                truncated = true;
                continue;
            }
            const child = visit(x, k, (path ? path + ' ' : '') + k, depth + 1);
            links.push({ from: name, to: child, text: k });
        }
        return name;
    };
    visit(value, title, '', 0);
    if (truncated)
        notes.unsupported(line, `The data is larger or deeper than ${MAX_NODES} nodes / ${MAX_DEPTH} levels; the rest is left out`);
    if (multiline)
        notes.approximated(line, 'Line breaks inside a text value are written as spaces (an SBN table row is one line)');
    notes.approximated(line, 'Drawn as a tree of data elements: each object or array is an element with a table of its plain values (key, type, value) and each nested one is joined to its parent by an association labelled with the key; PlantUML draws nested boxes');
    out.line(0, `view ${q(viewName)} as ${DATA_PROFILE}`);
    for (const e of elements) {
        out.line(1, `element ${q(e.name)} as object` + (e.name !== e.title ? ' : ' + q(e.title) : ''));
        if (!e.rows.length)
            continue;
        out.line(2, 'data').line(3, 'key.type.value');
        for (const [k, t, v] of e.rows)
            out.line(3, [q(k), t, v === '' && t === 'null' ? '' : q(v)].join('.'));
    }
    for (const l of links)
        out.line(1, `connect ${q(l.from)} to ${q(l.to)} as assoc : ${q(l.text)}`);
    return { sbn: out.toString(), diagram, profile: DATA_PROFILE, report: notes.list };
}
/** `#highlight "a" / "b"` lines: reported, then removed from the text. */
export function stripHighlights(lines, notes) {
    return lines.filter(l => { if (/^\s*#\s*highlight\b/i.test(l.text)) {
        notes.dropped(l.n, 'Highlight not carried');
        return false;
    } return true; });
}
export function fromPlantUmlJson(lines, context) {
    const notes = context.notes, body = stripHighlights(lines, notes);
    const first = body[0]?.n ?? lines[0]?.n ?? 0;
    if (!body.length)
        return { sbn: '', diagram: 'json', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The JSON diagram is empty, so there is nothing to draw' }] };
    let data;
    try {
        data = parseJson(body.map(l => l.text).join('\n'));
    }
    catch (error) {
        return { sbn: '', diagram: 'json', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The text is not valid JSON, so nothing was converted: ' + (error instanceof Error ? error.message : String(error)) }] };
    }
    if (!isContainer(data))
        return { sbn: '', diagram: 'json', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The JSON is a single value, not an object or array, so there is nothing to draw as a tree' }] };
    if (context.header || context.footer)
        notes.dropped(first, 'Header or footer not carried');
    return writeData(data, 'JSON', 'json', first, notes, context.title);
}
//# sourceMappingURL=json.js.map