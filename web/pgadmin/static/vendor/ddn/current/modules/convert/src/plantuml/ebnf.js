// PlantUML EBNF (@startebnf) → DDN railroad syntax diagram (railroad.syntax@1). Each rule `name = expression ;` becomes one rr.rule
// whose syntax is the EBNF-style expression of DDN: terminals, rule references, sequence, choice, ? * + and grouping.
// ISO EBNF forms map as: `,` sequence, `|` choice, [x] optional, {x} zero or more, {x}- one or more, n * x repeated n times.
// Exceptions (a - b) and special sequences (? text ?) have no railroad form and the rule that uses them is not carried.
import { Names, q, Writer } from '../common.js';
import {} from './common.js';
const wrap = (node, parent) => {
    const s = print(node);
    if (parent === 'suffix')
        return node.k === 'term' || node.k === 'ref' ? s : '(' + s + ')';
    if (parent === 'seq')
        return node.k === 'alt' ? '(' + s + ')' : s;
    return s;
};
function print(node) {
    switch (node.k) {
        case 'term': return node.text.includes("'") ? '"' + node.text + '"' : "'" + node.text + "'";
        case 'ref': return node.name;
        case 'alt': return node.items.map(i => wrap(i, 'alt')).join(' | ');
        case 'seq': return node.items.map(i => wrap(i, 'seq')).join(' ');
        default: return wrap(node.item, 'suffix') + (node.k === 'opt' ? '?' : node.k === 'star' ? '*' : '+');
    }
}
export function fromPlantUmlEbnf(lines, context) {
    const notes = context.notes, rules = [];
    if (context.header)
        notes.dropped(lines[0]?.n ?? 0, 'Header not carried');
    if (context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Footer not carried');
    const tokens = [];
    let comment = false, commentLine = 0;
    // Tokenise: (* comments *), "strings" and 'strings', ? special sequences ?, words (identifiers may hold spaces), operators.
    for (const { n, text } of lines) {
        let i = 0;
        const s = text;
        while (i < s.length) {
            if (comment) {
                const e = s.indexOf('*)', i);
                if (e < 0) {
                    i = s.length;
                    continue;
                }
                comment = false;
                i = e + 2;
                continue;
            }
            const c = s[i];
            if (/\s/.test(c)) {
                i++;
                continue;
            }
            if (s.startsWith('(*', i)) {
                comment = true;
                commentLine = n;
                i += 2;
                continue;
            }
            if (c === '"' || c === "'") {
                const e = s.indexOf(c, i + 1);
                if (e < 0) {
                    notes.unsupported(n, 'An unclosed terminal string');
                    i = s.length;
                    continue;
                }
                tokens.push({ t: 'str', v: s.slice(i + 1, e), n });
                i = e + 1;
                continue;
            }
            const word = /^[A-Za-z_][A-Za-z0-9_]*(?:-[A-Za-z0-9_]+)*(?: [A-Za-z_][A-Za-z0-9_]*(?:-[A-Za-z0-9_]+)*)*/.exec(s.slice(i));
            if (word) {
                tokens.push({ t: 'id', v: word[0], n });
                i += word[0].length;
                continue;
            }
            const num = /^\d+/.exec(s.slice(i));
            if (num) {
                tokens.push({ t: 'num', v: num[0], n });
                i += num[0].length;
                continue;
            }
            if (s.startsWith('::=', i)) {
                tokens.push({ t: 'op', v: '=', n });
                i += 3;
                continue;
            }
            if ('=,;|/()[]{}-*+?.:'.includes(c)) {
                tokens.push({ t: 'op', v: c === '/' ? '|' : c === ':' ? '=' : c, n });
                i++;
                continue;
            }
            notes.unsupported(n, `Character ${JSON.stringify(c)} not understood`);
            i++;
        }
    }
    if (comment)
        notes.dropped(commentLine, 'A comment is not closed with *)');
    let p = 0;
    const fail = (message, n) => { throw { message, n: n ?? tokens[p]?.n ?? lines[0]?.n ?? 0 }; };
    const op = (v) => tokens[p]?.t === 'op' && tokens[p].v === v;
    const startsRule = () => tokens[p]?.t === 'id' && tokens[p + 1]?.t === 'op' && tokens[p + 1].v === '=';
    const names = new Map();
    const ident = (raw, n) => {
        const clean = raw.replace(/ /g, '_');
        if (clean !== raw && !names.has(raw))
            notes.approximated(n, `Name "${raw}" holds spaces; DDN rule names do not, so it is written as "${clean}"`);
        names.set(raw, clean);
        return clean;
    };
    const expr = () => {
        const items = [concat()];
        while (op('|')) {
            p++;
            items.push(concat());
        }
        return items.length === 1 ? items[0] : { k: 'alt', items };
    };
    const concat = () => {
        const items = [factor()];
        while (op(',')) {
            p++;
            items.push(factor());
        }
        return items.length === 1 ? items[0] : { k: 'seq', items };
    };
    const factor = () => {
        let count;
        if (tokens[p]?.t === 'num' && tokens[p + 1]?.t === 'op' && tokens[p + 1].v === '*') {
            count = Number(tokens[p].v);
            p += 2;
        }
        let node = primary();
        for (;;) {
            if (op('?') || op('*') || op('+')) {
                const v = tokens[p].v;
                p++;
                node = { k: v === '?' ? 'opt' : v === '*' ? 'star' : 'plus', item: node };
                continue;
            }
            break;
        }
        if (op('-'))
            fail('An exception (a - b) has no railroad form');
        if (count !== undefined) {
            if (count < 1 || count > 16)
                fail(`The repetition count ${count} is outside 1 to 16`);
            node = count === 1 ? node : { k: 'seq', items: Array.from({ length: count }, () => node) };
        }
        return node;
    };
    const primary = () => {
        const t = tokens[p];
        if (!t)
            return fail('An item is missing at the end');
        if (t.t === 'str') {
            p++;
            if (!t.v)
                fail('An empty terminal has no railroad form', t.n);
            if (t.v.includes("'") && t.v.includes('"'))
                fail('A terminal holding both quote characters cannot be written', t.n);
            return { k: 'term', text: t.v };
        }
        if (t.t === 'id') {
            p++;
            return { k: 'ref', name: ident(t.v, t.n) };
        }
        if (t.t === 'op' && t.v === '(') {
            p++;
            const inner = expr();
            if (!op(')'))
                fail('A ( is not closed');
            p++;
            return inner;
        }
        if (t.t === 'op' && t.v === '[') {
            p++;
            const inner = expr();
            if (!op(']'))
                fail('A [ is not closed');
            p++;
            return { k: 'opt', item: inner };
        }
        if (t.t === 'op' && t.v === '{') {
            p++;
            const inner = expr();
            if (!op('}'))
                fail('A { is not closed');
            p++;
            if (op('-')) {
                p++;
                return { k: 'plus', item: inner };
            }
            return { k: 'star', item: inner };
        }
        if (t.t === 'op' && t.v === '?')
            fail('A special sequence (? text ?) has no railroad form');
        return fail(`${JSON.stringify(t.v)} cannot start an item`);
    };
    const skipRule = () => { while (p < tokens.length && !op(';') && !(p > 0 && startsRule()))
        p++; if (op(';'))
        p++; };
    while (p < tokens.length) {
        if (op(';') || op('.')) {
            p++;
            continue;
        }
        if (!startsRule()) {
            notes.unsupported(tokens[p].n, `Text outside a rule (expected "name = …"): ${tokens[p].v}`);
            p++;
            while (p < tokens.length && !startsRule())
                p++;
            continue;
        }
        const head = tokens[p];
        p += 2;
        const name = ident(head.v, head.n);
        try {
            const node = expr();
            if (op(';') || op('.'))
                p++;
            else if (p < tokens.length && !startsRule())
                fail(`${JSON.stringify(tokens[p].v)} is not expected here`);
            if (rules.some(r => r.name === name)) {
                notes.unsupported(head.n, `Rule "${name}" is defined twice; the later definition is not carried`);
                continue;
            }
            rules.push({ name, node, line: head.n });
        }
        catch (e) {
            const x = e;
            notes.unsupported(x.n ?? head.n, `Rule "${name}" is not carried: ${x.message ?? 'syntax not understood'}`);
            skipRule();
        }
    }
    if (!rules.length)
        return { ddn: '', diagram: 'ebnf', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The EBNF has no rules that could be converted' }] };
    const profile = 'railroad.syntax@1', ns = new Names(), out = new Writer();
    out.line(0, `view ${q(ns.fresh(context.title ?? 'Grammar'))} as ${profile}`);
    for (const r of rules) {
        out.line(1, `element ${q(ns.fresh(r.name))} as rr.rule`).line(2, 'with').block(3, { properties: { syntax: print(r.node) } });
    }
    return { ddn: out.toString(), diagram: 'ebnf', profile, report: notes.list };
}
//# sourceMappingURL=ebnf.js.map