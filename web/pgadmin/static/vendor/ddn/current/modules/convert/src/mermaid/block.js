// Mermaid block-beta / block → DDN block grid (block.grid@1): blocks fill a column grid, group blocks hold their own grid, arrows join blocks.
import { label, Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'block.grid@1';
// Shape delimiters, longest opener first. All of them are drawn as boxes in DDN.
const SHAPES = [
    ['(((', ')))', 'double circle'], ['((', '))', 'circle'], ['([', '])', 'stadium'], ['[(', ')]', 'cylinder'], ['[[', ']]', 'subroutine'],
    ['{{', '}}', 'hexagon'], ['[/', '/]', 'parallelogram'], ['[\\', '\\]', 'parallelogram'], ['[/', '\\]', 'trapezoid'], ['[\\', '/]', 'trapezoid'],
    ['(', ')', 'rounded box'], ['{', '}', 'diamond'], ['>', ']', 'flag'], ['[', ']', ''],
];
function tokens(text, fail) {
    const out = [];
    let i = 0;
    const rest = () => text.slice(i);
    while (i < text.length) {
        if (/\s/.test(text[i])) {
            i++;
            continue;
        }
        let m;
        // arrows with text first:  -- text -->
        if ((m = /^--\s+("[^"]*"|[^>\-=.][^>]*?)\s+(-->|---)/.exec(rest()))) {
            out.push({ kind: 'arrow', style: 'solid', both: false, none: m[2] === '---', text: label(m[1]) });
            i += m[0].length;
            continue;
        }
        // arrows:  -->  ---  ==>  -.->  <-->  with optional  |text|
        if ((m = /^(<?)(-\.+-|=+|-+)(>?)(?:\|"?([^|]*?)"?\|)?/.exec(rest())) && (m[3] || m[1] || m[2].length >= 3)) {
            out.push({ kind: 'arrow', style: m[2].startsWith('-.') ? 'dotted' : m[2].startsWith('=') ? 'thick' : 'solid', both: !!m[1] && !!m[3], none: !m[3] && !m[1], ...(m[4]?.trim() ? { text: m[4].trim() } : {}) });
            i += m[0].length;
            continue;
        }
        if ((m = /^space(?::(\d+))?(?![\w-])/.exec(rest()))) {
            out.push({ kind: 'space', span: m[1] ? Number(m[1]) : 1 });
            i += m[0].length;
            continue;
        }
        if ((m = /^([A-Za-z0-9_][\w.-]*?)(?=[\s\[({>:<]|$)/.exec(rest()))) {
            const id = m[1];
            i += m[0].length;
            let title, shape = '';
            const here = rest();
            const found = SHAPES.find(([open, close]) => here.startsWith(open) && closes(here, open, close));
            if (found) {
                const [open, close, name] = found;
                const end = here.indexOf(close, open.length + (here.startsWith(open + '"') ? here.indexOf('"', open.length + 1) - open.length : 0));
                title = label(here.slice(open.length, end));
                shape = name;
                i += end + close.length;
            }
            else if ((m = /^<\[("[^"]*"|[^\]]*)\]>\(\w+(?:,\w+)*\)/.exec(here))) {
                title = label(m[1]);
                shape = 'block arrow';
                i += m[0].length;
            }
            let span = 1;
            if ((m = /^:(\d+)/.exec(rest()))) {
                span = Number(m[1]);
                i += m[0].length;
            }
            out.push({ kind: 'block', id, span, shape, ...(title !== undefined ? { title } : {}) });
            continue;
        }
        fail('Not understood: ' + rest().split(/\s/)[0]);
        i += rest().split(/\s/)[0].length || 1;
    }
    return out;
}
const closes = (here, open, close) => here.indexOf(close, open.length) > 0;
export function block(lines, title, notes) {
    const top = { id: '', span: 1, group: true, members: [], line: lines[0]?.n ?? 0 };
    const all = new Map(), arrows = [], stack = [top];
    let anonymous = 0;
    const scope = () => stack[stack.length - 1];
    const place = (id, n, extra = {}) => {
        const known = all.get(id);
        if (known) {
            Object.assign(known, extra.title !== undefined ? { title: extra.title } : {});
            return known;
        }
        const b = { id, span: 1, group: false, members: [], line: n, ...extra };
        all.set(id, b);
        scope().members.push(b);
        return b;
    };
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^columns\s+(\d+|auto)$/i.exec(t))) {
            if (m[1].toLowerCase() !== 'auto')
                scope().columns = Number(m[1]);
            continue;
        }
        if ((m = /^block(?::([A-Za-z0-9_][\w.-]*))?(?::(\d+))?$/.exec(t))) {
            let id = m[1];
            if (!id) {
                id = `group ${++anonymous}`;
                notes.approximated(n, `A block group with no name is called "${id}"`);
            }
            const g = place(id, n, {});
            g.group = true;
            if (m[2])
                g.span = Number(m[2]);
            stack.push(g);
            continue;
        }
        if (t === 'end') {
            if (stack.length > 1)
                stack.pop();
            else
                notes.unsupported(n, '"end" with no open block group');
            continue;
        }
        if (/^(classDef|class|style|linkStyle|accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" not carried`);
            continue;
        }
        const found = tokens(t, message => notes.unsupported(n, message));
        let previous, pending;
        for (const tok of found) {
            if (tok.kind === 'space') {
                notes.dropped(n, `space${tok.span > 1 ? ':' + tok.span : ''}: DDN has no empty cells; the blocks after it move up`);
                continue;
            }
            if (tok.kind === 'arrow') {
                pending = tok;
                continue;
            }
            const b = place(tok.id, n, tok.title !== undefined ? { title: tok.title } : {});
            if (tok.span > 1)
                b.span = tok.span;
            if (tok.shape)
                notes.approximated(n, `${tok.id}: the ${tok.shape} shape is drawn as a plain box`);
            if (pending && previous) {
                if (pending.both)
                    notes.approximated(n, `${previous.id} <--> ${b.id}: a two-way arrow is drawn one-way`);
                if (pending.none)
                    notes.approximated(n, `${previous.id} --- ${b.id}: a line with no arrowhead is drawn as an arrow`);
                if (pending.style !== 'solid')
                    notes.dropped(n, `${previous.id} to ${b.id}: ${pending.style} line style not carried`);
                arrows.push({ from: previous.id, to: b.id, line: n, ...(pending.text ? { text: pending.text } : {}) });
            }
            else if (pending)
                notes.unsupported(n, `An arrow to ${b.id} has nothing before it`);
            pending = undefined;
            previous = b;
        }
        if (pending)
            notes.unsupported(n, 'An arrow has nothing after it');
    }
    if (stack.length > 1)
        notes.unsupported(0, `The block group "${scope().id}" is not closed with "end"`);
    if (!all.size)
        return { ddn: '', diagram: 'block-beta', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The block diagram has no blocks to convert' }] };
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(title ?? 'Blocks');
    const ids = new Map([...all.keys()].map(id => [id, names.name(id)]));
    const width = (list) => list.reduce((sum, b) => sum + b.span, 0);
    const columnsOf = (g) => g.columns ?? Math.max(1, width(g.members));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    out.line(1, 'with').block(2, { layout: { columns: columnsOf(top) } });
    const write = (list, depth, grid, nested) => {
        for (const b of list) {
            if (b.span > grid) {
                notes.approximated(b.line, `${b.id}: spans ${b.span} columns but its grid has ${grid}; the span is cut to ${grid}`);
                b.span = grid;
            }
            const name = ids.get(b.id), shown = b.title !== undefined && b.title !== name ? ' : ' + q(b.title) : '';
            out.line(depth, `element ${q(name)}` + (nested && !b.group ? '' : b.group ? ' as container' : ' as object') + shown);
            const grid_ = {};
            if (b.span > 1)
                grid_['span'] = b.span;
            if (b.group)
                grid_['columns'] = columnsOf(b);
            if (Object.keys(grid_).length)
                out.line(depth + 1, 'with').line(depth + 2, 'metadata').line(depth + 3, 'x_grid').block(depth + 4, grid_);
            if (b.group)
                write(b.members, depth + 1, columnsOf(b), true);
        }
    };
    write(top.members, 1, columnsOf(top), false);
    for (const a of arrows) {
        out.line(1, `connect ${q(ids.get(a.from))} to ${q(ids.get(a.to))}`);
        if (a.text)
            out.line(2, 'with').line(3, `title ${q(a.text)}`);
    }
    return { ddn: out.toString(), diagram: 'block-beta', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=block.js.map