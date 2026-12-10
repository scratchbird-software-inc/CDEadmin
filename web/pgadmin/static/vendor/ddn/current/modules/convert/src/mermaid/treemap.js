// Mermaid treemap-beta → DDN chart.treemap@1. Indented nodes become dotted paths; each valued leaf is one record.
import { label, Names, Notes, Writer } from '../common.js';
import { toNumber, writeChart } from './pie.js';
/** DDN splits a hierarchy path at ".", so a dot inside a name is written as a one-dot leader. */
const segment = (name) => name.replace(/\./g, '․');
export function treemap(lines, title, notes) {
    const first = lines[0]?.n ?? 0;
    let heading = title;
    const roots = [], stack = [];
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title(?:\s+(.*))?$/.exec(t))) {
            if (m[1])
                heading = label(m[1]);
            continue;
        }
        if (/^(classDef|accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/[\s:{]/)[0]}" not carried`);
            continue;
        }
        m = /^("[^"]*"|'[^']*')\s*(?::::?\s*([\w-]+))?\s*(?::\s*([^\s:]+))?\s*(?::::\s*([\w-]+))?$/.exec(t);
        if (!m) {
            notes.unsupported(n, 'Statement not understood: ' + t);
            continue;
        }
        if (m[2] || m[4])
            notes.dropped(n, `Style class on "${label(m[1])}" not carried`);
        const raw = m[3], value = raw === undefined ? undefined : toNumber(raw);
        if (raw !== undefined && value === undefined) {
            notes.unsupported(n, `Value of "${label(m[1])}" is not a number: ${raw}`);
        }
        const indent = text.length - text.trimStart().length;
        const node = { name: label(m[1]), ...(value !== undefined ? { value } : {}), indent, line: n, children: [] };
        while (stack.length && stack[stack.length - 1].indent >= indent)
            stack.pop();
        const parent = stack[stack.length - 1];
        (parent ? parent.children : roots).push(node);
        stack.push(node);
    }
    const rows = [], paths = new Set();
    const walk = (node, path) => {
        const here = [...path, segment(node.name)];
        if (!node.name.trim()) {
            notes.unsupported(node.line, 'A node with an empty name cannot be placed');
            return;
        }
        if (node.name.includes('.'))
            notes.approximated(node.line, `"." in "${node.name}" is written as a one-dot leader, because DDN reads "." as a level separator`);
        if (node.children.length) {
            if (node.value !== undefined)
                notes.dropped(node.line, `Value on "${node.name}" not carried: a group's size is the sum of what it holds`);
            node.children.forEach(c => walk(c, here));
            return;
        }
        if (node.value === undefined) {
            notes.dropped(node.line, `"${node.name}" has no value and no children, so it has no size to draw`);
            return;
        }
        if (here.length > 3) {
            notes.unsupported(node.line, `"${node.name}" is nested ${here.length} levels deep; DDN treemaps hold at most three levels`);
            return;
        }
        const key = here.join('.');
        if (paths.has(key)) {
            notes.unsupported(node.line, `"${node.name}" repeats an earlier leaf at the same place`);
            return;
        }
        paths.add(key);
        rows.push({ title: here.join(' / '), fields: { path: key, value: node.value } });
    };
    roots.forEach(r => walk(r, []));
    if (!rows.length) {
        notes.unsupported(first, 'The treemap has no valued leaves to draw');
        return { ddn: '', diagram: 'treemap-beta', report: notes.list };
    }
    const names = new Names(), out = new Writer();
    out.line(0, 'version ddn-next-1').blank();
    writeChart(out, names, {
        profile: 'chart.treemap@1', viewName: names.fresh(heading ?? 'Treemap'), ...(heading ? { title: heading } : {}), rows,
        options: { mark: 'treemap', x: 'metadata.x_record.path', y: 'metadata.x_record.value' },
    });
    return { ddn: out.toString(), diagram: 'treemap-beta', profile: 'chart.treemap@1', report: notes.list };
}
//# sourceMappingURL=treemap.js.map