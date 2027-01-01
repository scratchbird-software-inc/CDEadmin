// PlantUML mindmap diagram → SBN mind map (mindmap.basic@1): one root topic, each branch joined to its parent by an association.
// The outline reader here is shared with the WBS converter (wbs.ts), which reads the same `*` / `+` / `-` level notation.
import { Names, q, Writer } from '../common.js';
import { plain } from './common.js';
const PROFILE = 'mindmap.basic@1';
/** Text of one node: creole, icons, sprites, links and code tags removed; reports what was lost. */
function nodeText(raw, line, notes) {
    let text = raw;
    if (/<(&|\$)[^>]*>|<img[^>]*>/i.test(text)) {
        notes.dropped(line, 'Icon, sprite or image in a topic not carried');
        text = text.replace(/<(?:&|\$)[^>]*>|<img[^>]*>/gi, '');
    }
    text = text.replace(/\[\[([^\]]*)\]\]/g, (_all, inner) => { notes.dropped(line, 'Link not carried'); const parts = /^(\S+)(?:\s+(.*))?$/.exec(inner.trim()); return parts?.[2] ?? parts?.[1] ?? ''; });
    text = text.replace(/<<[^>]*>>/g, () => { notes.dropped(line, 'Stereotype not carried'); return ''; });
    text = text.replace(/<\/?(?:code|pre|plain|nowiki|math|latex)>/gi, '');
    return plain(text.replace(/\\n/g, ' '));
}
/**
 * Read the outline notation shared by mindmap and WBS: `*`, `+`, `-` repeated for the level (`**`, `++`, `--`), an optional
 * `<` or `>` direction, an optional `[#colour]`, `_` for no box, and `:text;` for text over several lines. Indented single
 * bullets (the Markdown form) take their level from indentation. Returns the nodes in source order.
 */
export function readOutline(lines, notes, kind) {
    const nodes = [], indentStack = [];
    let root, skipLevel, sideMode = 'right';
    const stack = [];
    for (let i = 0; i < lines.length; i++) {
        const { n, text: rawLine } = lines[i];
        const t = rawLine.trim();
        let m;
        if ((m = /^(left|right)\s+side$/i.exec(t))) {
            sideMode = m[1].toLowerCase();
            continue;
        }
        if (/^(center|left|right)?\s*(header|footer)\b|^caption\b|^(top|bottom|left|right)\s+to\s+(top|bottom|left|right)\s+direction$/i.test(t)) {
            notes.dropped(n, `"${t.split(/\s+/)[0]}" setting not carried`);
            continue;
        }
        m = /^\s+[*+-]\s/.test(rawLine) && indentStack.length ? null : /^(\*+|\++|-+|#+)(<|>)?(\[[^\]]*\])?(_)?(:)?\s*(.*)$/.exec(t);
        let marker = m?.[1], level = marker?.length ?? 0;
        let bullet = false;
        if (!m || (marker[0] === '#' && kind !== 'wbs' && !/^#+\s/.test(t))) {
            const b = /^(\s*)([*+-])(\[[^\]]*\])?(_)?(:)?\s+(.*)$/.exec(rawLine.replace(/\t/g, '    '));
            if (b && indentStack.length) {
                m = [b[0], b[2], '', b[3] ?? '', b[4] ?? '', b[5] ?? '', b[6]];
                marker = b[2];
                bullet = true;
                const indent = b[1].length;
                while (indentStack.length && indentStack[indentStack.length - 1].indent >= indent)
                    indentStack.pop();
                level = (indentStack[indentStack.length - 1]?.level ?? 0) + 1;
                indentStack.push({ indent, level });
            }
            else if (b && !indentStack.length && /^[*+-]/.test(t) && b[1].length === 0) {
                notes.unsupported(n, 'Statement not understood: ' + t);
                continue;
            }
            else {
                notes.unsupported(n, 'Statement not understood: ' + t);
                continue;
            }
        }
        const dir = m[2], colour = m[3], boxless = m[4], multi = m[5];
        let body = m[6] ?? '';
        if (marker[0] === '#') {
            notes.unsupported(n, 'Statement not understood: ' + t);
            continue;
        }
        if (!bullet && !/^\s/.test(rawLine)) {
            indentStack.length = 0;
            indentStack.push({ indent: 0, level });
        }
        if (colour)
            notes.dropped(n, `Colour ${colour} not carried`);
        if (boxless)
            notes.dropped(n, 'Boxless topic (_) is drawn as a normal topic');
        if (dir)
            kind === 'mindmap' ? notes.dropped(n, `"${dir}" direction mark not carried`) : notes.approximated(n, `"${dir}" direction mark not carried; an SBN work breakdown tree always grows downward`);
        if (multi) {
            const parts = [];
            let cur = body, endLine = n;
            for (;;) {
                if (cur.trimEnd().endsWith(';')) {
                    parts.push(cur.trimEnd().slice(0, -1));
                    break;
                }
                parts.push(cur);
                const next = lines[i + 1];
                if (!next) {
                    notes.unsupported(n, 'Multi-line text is not closed with ";"');
                    break;
                }
                i++;
                cur = next.text.trim();
                endLine = next.n;
            }
            void endLine;
            body = parts.join(' ');
            notes.approximated(n, 'Multi-line topic text is joined onto one line');
        }
        const text = nodeText(body, n, notes);
        if (!text) {
            notes.unsupported(n, 'Topic with no text: ' + t);
            continue;
        }
        if (skipLevel !== undefined) {
            if (level > skipLevel) {
                notes.unsupported(n, `Skipped (it belongs to a second root): ${text}`);
                continue;
            }
            skipLevel = undefined;
        }
        while (stack.length && stack[stack.length - 1].level >= level)
            stack.pop();
        const parent = stack[stack.length - 1];
        if (!parent && root) {
            notes.unsupported(n, `"${text}" is a second root; an SBN ${kind === 'mindmap' ? 'mind map' : 'work breakdown'} has one root, so it and its branches are left out`);
            skipLevel = level;
            continue;
        }
        const node = { id: nodes.length, text, level, ...(parent ? { parent } : {}), line: n };
        if (parent && level > parent.level + 1)
            notes.approximated(n, `"${text}" skips a level; it is placed under "${parent.text}"`);
        if (!parent) {
            root = node;
            if (level !== 1)
                notes.approximated(n, `The root "${text}" is not at level 1`);
        }
        else if (!parent.parent) {
            // A branch of the root: the side comes from `+` / `-`, else from the current `left side` / `right side` mode.
            node.side = marker[0] === '-' ? 'left' : marker[0] === '+' ? 'right' : sideMode;
        }
        else {
            node.side = parent.side;
            const own = marker[0] === '-' ? 'left' : marker[0] === '+' ? 'right' : undefined;
            if (own && own !== node.side)
                notes.approximated(n, `"${text}" is marked for the ${own} but its branch is on the ${node.side}; descendants continue outward`);
        }
        nodes.push(node);
        stack.push(node);
    }
    return { nodes, ...(root ? { root } : {}) };
}
export function fromPlantUmlMindmap(lines, context) {
    const notes = context.notes;
    const { nodes, root } = readOutline(lines, notes, 'mindmap');
    if (!root)
        return { sbn: '', diagram: 'mindmap', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The mindmap has no topics, so there is nothing to draw' }] };
    if (context.header || context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Header or footer not carried');
    const names = new Names(), out = new Writer();
    const ids = new Map(nodes.map(t => [t, names.fresh(t.text)]));
    const viewName = names.fresh(context.title ?? 'Mind map');
    const branches = nodes.filter(t => t.parent);
    const routed = new Map();
    for (const t of branches)
        if (t.parent === root)
            routed.set(t, names.fresh(`branch ${ids.get(t)}`));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    for (const t of nodes)
        out.line(1, `element ${q(ids.get(t))} as object` + (ids.get(t) !== t.text ? ' : ' + q(t.text) : ''));
    for (const t of branches) {
        out.line(1, `connect ${q(ids.get(t.parent))} to ${q(ids.get(t))} as assoc`);
        const id = routed.get(t);
        if (id)
            out.line(2, 'with').block(3, { id });
    }
    for (const t of branches) {
        const id = routed.get(t);
        if (id)
            out.line(1, `use ${q(id)} named ${q('appearance:' + id)}`).line(2, 'with').block(3, { id: 'appearance:' + id, 'route.source_side': t.side === 'left' ? 'west' : 'east' });
    }
    return { sbn: out.toString(), diagram: 'mindmap', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=mindmap.js.map