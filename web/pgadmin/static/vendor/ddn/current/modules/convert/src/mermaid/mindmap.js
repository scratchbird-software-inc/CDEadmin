// Mermaid mindmap → SBN mind map (mindmap.basic@1): one root topic, each indented topic joined to its parent by an association.
import { label, Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'mindmap.basic@1';
/** Mermaid node shapes: opening and closing delimiters, longest first. */
const SHAPES = [
    ['((', '))', 'circle'], ['))', '((', 'bang'], [')', '(', 'cloud'], ['{{', '}}', 'hexagon'], ['(', ')', 'rounded'], ['[', ']', 'square'],
];
/** Split `id[text]` / `id((text))` / plain text into the node's text and its shape name. */
function parseNode(raw) {
    const m = /^[^\s()[\]{}"]*([()[{)].*)$/.exec(raw);
    if (m) {
        const rest = m[1];
        for (const [open, close, shape] of SHAPES) {
            if (rest.startsWith(open) && rest.endsWith(close) && rest.length >= open.length + close.length)
                return { text: label(rest.slice(open.length, rest.length - close.length)), shape };
        }
    }
    return { text: label(raw) };
}
export function mindmap(lines, title, notes) {
    const topics = [], stack = [];
    let root, skipIndent;
    for (const { n, text } of lines.slice(1)) {
        const indent = /^\s*/.exec(text.replace(/\t/g, '    '))[0].length, t = text.trim();
        let m;
        if ((m = /^::icon\((.*)\)$/i.exec(t))) {
            notes.dropped(n, `Icon ${m[1]} not carried`);
            continue;
        }
        if (/^:::/.test(t)) {
            notes.dropped(n, `Style class ${t.slice(3)} not carried`);
            continue;
        }
        if (skipIndent !== undefined) {
            if (indent > skipIndent) {
                notes.unsupported(n, `Skipped (it belongs to a second root): ${t}`);
                continue;
            }
            skipIndent = undefined;
        }
        let body = t;
        if ((m = /^(.*?)\s*:::([\w -]+)$/.exec(body))) {
            notes.dropped(n, `Style class ${m[2]} not carried`);
            body = m[1];
        }
        const node = parseNode(body);
        if (!node.text) {
            notes.unsupported(n, 'Topic with no text: ' + t);
            continue;
        }
        if (node.shape)
            notes.dropped(n, `${node.text}: ${node.shape} shape not carried (SBN draws every topic alike)`);
        while (stack.length && stack[stack.length - 1].indent >= indent)
            stack.pop();
        const parent = stack[stack.length - 1]?.topic;
        if (!parent && root) {
            notes.unsupported(n, `"${node.text}" is a second root; an SBN mind map has one root topic, so it and its branches are left out`);
            skipIndent = indent;
            continue;
        }
        const topic = { id: String(topics.length), title: node.text, ...(parent ? { parent } : {}), line: n };
        if (!parent)
            root = topic;
        topics.push(topic);
        stack.push({ indent, topic });
    }
    if (!root)
        return { sbn: '', diagram: 'mindmap', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The mindmap has no topics, so there is nothing to draw' }] };
    const names = new Names(), out = new Writer();
    const ids = new Map(topics.map(t => [t, names.fresh(t.title)]));
    const viewName = names.fresh(title ?? 'Mind map');
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    for (const t of topics)
        out.line(1, `element ${q(ids.get(t))} as object` + (ids.get(t) !== t.title ? ' : ' + q(t.title) : ''));
    for (const t of topics)
        if (t.parent)
            out.line(1, `connect ${q(ids.get(t.parent))} to ${q(ids.get(t))} as assoc`);
    return { sbn: out.toString(), diagram: 'mindmap', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=mindmap.js.map