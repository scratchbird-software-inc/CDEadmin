import { isContainerData, parseJson, stripHighlights, writeData } from './json.js';
class YamlError extends Error {
    line;
    constructor(line, message) {
        super(message);
        this.line = line;
    }
}
/** A YAML scalar's value: null, boolean, number or string. */
function scalar(text, n) {
    const t = text.trim();
    if (t === '' || t === '~' || /^null$/i.test(t))
        return null;
    if (/^(true|yes|on)$/i.test(t) && /^true$/i.test(t))
        return true;
    if (/^false$/i.test(t))
        return false;
    if (/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(t))
        return Number(t);
    if (/^0x[0-9a-f]+$/i.test(t))
        return parseInt(t, 16);
    if (/^"/.test(t)) {
        try {
            return JSON.parse(t);
        }
        catch {
            throw new YamlError(n, 'Quoted text not understood: ' + t);
        }
    }
    if (/^'/.test(t)) {
        if (!/^'(?:[^']|'')*'$/.test(t))
            throw new YamlError(n, 'Quoted text not understood: ' + t);
        return t.slice(1, -1).replace(/''/g, "'");
    }
    if (/^[&*]\w|^!/.test(t))
        throw new YamlError(n, 'Anchors, aliases and tags are not supported: ' + t);
    return t;
}
/** A flow collection `[...]` / `{...}` at the start of `text`, as Data. */
function flow(text, n) {
    let i = 0;
    const ws = () => { while (i < text.length && /\s/.test(text[i]))
        i++; };
    const value = () => {
        ws();
        const c = text[i];
        if (c === '[') {
            i++;
            const out = [];
            ws();
            if (text[i] === ']') {
                i++;
                return out;
            }
            for (;;) {
                out.push(value());
                ws();
                if (text[i] === ',') {
                    i++;
                    ws();
                    if (text[i] === ']') {
                        i++;
                        return out;
                    }
                    continue;
                }
                if (text[i] === ']') {
                    i++;
                    return out;
                }
                throw new YamlError(n, 'Flow list not understood: ' + text);
            }
        }
        if (c === '{') {
            i++;
            const out = new Map();
            ws();
            if (text[i] === '}') {
                i++;
                return out;
            }
            for (;;) {
                ws();
                const k = token(true);
                ws();
                if (text[i] !== ':')
                    throw new YamlError(n, 'Flow mapping not understood: ' + text);
                i++;
                out.set(String(scalar(k, n) ?? ''), value());
                ws();
                if (text[i] === ',') {
                    i++;
                    ws();
                    if (text[i] === '}') {
                        i++;
                        return out;
                    }
                    continue;
                }
                if (text[i] === '}') {
                    i++;
                    return out;
                }
                throw new YamlError(n, 'Flow mapping not understood: ' + text);
            }
        }
        return scalar(token(false), n);
    };
    const token = (key) => {
        ws();
        const start = i;
        if (text[i] === '"' || text[i] === "'") {
            const quote = text[i];
            i++;
            while (i < text.length && (text[i] !== quote || (quote === "'" && text[i + 1] === "'") || (quote === '"' && text[i - 1] === '\\')))
                i += text[i] === "'" && text[i + 1] === "'" ? 2 : 1;
            i++;
            return text.slice(start, i);
        }
        while (i < text.length && !(key ? ':,[]{}' : ',[]{}').includes(text[i]))
            i++;
        return text.slice(start, i);
    };
    const v = value();
    ws();
    if (i < text.length)
        throw new YamlError(n, 'Text after a flow collection: ' + text.slice(i));
    return v;
}
/** YAML text (one document) to Data. Throws YamlError. */
export function parseYaml(lines) {
    const rows = [];
    let seenDoc = false;
    for (const { n, text } of lines) {
        if (/^---\s*$/.test(text.trim()) && !seenDoc && !rows.length) {
            seenDoc = true;
            continue;
        }
        if (/^(---|\.\.\.)\s*$/.test(text.trim()))
            throw new YamlError(n, 'A second YAML document is not supported');
        const stripped = text.replace(/\t/g, '    ');
        rows.push({ n, indent: /^ */.exec(stripped)[0].length, text: stripped.trim() });
    }
    let pos = 0;
    const inline = (text, n) => /^[[{]/.test(text) ? flow(text, n) : scalar(text, n);
    const block = (indent) => {
        const row = rows[pos];
        if (row.text.startsWith('- ') || row.text === '-') {
            const list = [];
            while (pos < rows.length && rows[pos].indent === indent && (rows[pos].text.startsWith('- ') || rows[pos].text === '-')) {
                const r = rows[pos], rest = r.text.slice(1).trim();
                if (!rest) {
                    pos++;
                    list.push(pos < rows.length && rows[pos].indent > indent ? block(rows[pos].indent) : null);
                    continue;
                }
                // `- key: value` starts a mapping whose later keys are indented to the key.
                if (/^[^"'[{\s][^:]*:(\s|$)|^"[^"]*"\s*:(\s|$)|^'[^']*'\s*:(\s|$)/.test(rest) && !/^[[{]/.test(rest)) {
                    const inner = indent + (r.text.length - rest.length);
                    rows[pos] = { n: r.n, indent: inner, text: rest };
                    list.push(block(inner));
                    continue;
                }
                pos++;
                list.push(scalarBlock(rest, r.n, indent) ?? inline(rest, r.n));
            }
            return list;
        }
        const map = new Map();
        while (pos < rows.length && rows[pos].indent === indent && !rows[pos].text.startsWith('- ')) {
            const r = rows[pos];
            const m = /^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^:]+?)\s*:(?:\s+(.*))?$/.exec(r.text);
            if (!m)
                throw new YamlError(r.n, 'Line not understood: ' + r.text);
            if (/^<<$|^[&*!?]/.test(m[1]))
                throw new YamlError(r.n, 'Merge keys, anchors and complex keys are not supported: ' + r.text);
            const key = String(scalar(m[1], r.n) ?? ''), rest = (m[2] ?? '').trim();
            pos++;
            if (!rest) {
                const next = rows[pos];
                if (next && next.indent > indent)
                    map.set(key, block(next.indent));
                else if (next && next.indent === indent && next.text.startsWith('- '))
                    map.set(key, block(indent));
                else
                    map.set(key, null);
            }
            else
                map.set(key, scalarBlock(rest, r.n, indent) ?? inline(rest, r.n));
        }
        if (pos < rows.length && rows[pos].indent > indent)
            throw new YamlError(rows[pos].n, 'Unexpected indentation: ' + rows[pos].text);
        return map;
    };
    /** `|` and `>` text blocks: the more-indented lines that follow. */
    const scalarBlock = (rest, _n, indent) => {
        const m = /^([|>])[-+]?\d*$/.exec(rest);
        if (!m)
            return undefined;
        const parts = [];
        while (pos < rows.length && rows[pos].indent > indent) {
            parts.push(rows[pos].text);
            pos++;
        }
        return parts.join(m[1] === '|' ? '\n' : ' ');
    };
    if (!rows.length)
        return null;
    const first = rows[0];
    const value = block(first.indent);
    if (pos < rows.length)
        throw new YamlError(rows[pos].n, 'Unexpected line: ' + rows[pos].text);
    return value;
}
export function fromPlantUmlYaml(lines, context) {
    const notes = context.notes, body = stripHighlights(lines, notes);
    const first = body[0]?.n ?? lines[0]?.n ?? 0;
    if (!body.length)
        return { ddn: '', diagram: 'yaml', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The YAML diagram is empty, so there is nothing to draw' }] };
    let data;
    try {
        const text = body.map(l => l.text).join('\n').trim();
        data = /^[[{]/.test(text) && !/\n/.test(text) ? parseJson(text) : parseYaml(body);
    }
    catch (error) {
        const line = error instanceof YamlError ? error.line : first;
        return { ddn: '', diagram: 'yaml', report: [...notes.list, { line, kind: 'unsupported', message: 'The YAML could not be read, so nothing was converted: ' + (error instanceof Error ? error.message : String(error)) }] };
    }
    if (!isContainerData(data))
        return { ddn: '', diagram: 'yaml', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The YAML is a single value, not a mapping or list, so there is nothing to draw as a tree' }] };
    if (context.header || context.footer)
        notes.dropped(first, 'Header or footer not carried');
    return writeData(data, 'YAML', 'yaml', first, notes, context.title);
}
//# sourceMappingURL=yaml.js.map