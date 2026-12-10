export function parseRailroad(source) {
    const tokens = [];
    for (let i = 0; i < source.length;) {
        const c = source[i];
        if (/\s/.test(c)) {
            i++;
            continue;
        }
        if (c === "'" || c === '"') {
            const end = source.indexOf(c, i + 1);
            if (end < 0)
                return { ok: false, error: 'An unclosed quoted terminal', at: i };
            if (end === i + 1)
                return { ok: false, error: 'An empty quoted terminal', at: i };
            tokens.push({ t: 'terminal', v: source.slice(i + 1, end), at: i });
            i = end + 1;
            continue;
        }
        const name = /^[A-Za-z_][\w-]*/.exec(source.slice(i));
        if (name) {
            tokens.push({ t: 'name', v: name[0], at: i });
            i += name[0].length;
            continue;
        }
        if ('|?*+()'.includes(c)) {
            tokens.push({ t: c, v: c, at: i });
            i++;
            continue;
        }
        return { ok: false, error: `Unexpected character ${JSON.stringify(c)}`, at: i };
    }
    let p = 0;
    const fail = (error) => { throw { error, at: tokens[p]?.at ?? source.length }; };
    const alternatives = () => {
        const items = [sequence()];
        while (tokens[p]?.t === '|') {
            p++;
            items.push(sequence());
        }
        return items.length === 1 ? items[0] : { kind: 'choice', items };
    };
    const sequence = () => {
        const items = [];
        while (p < tokens.length && !['|', ')'].includes(tokens[p].t))
            items.push(item());
        return items.length === 1 ? items[0] : { kind: 'sequence', items };
    };
    const item = () => {
        const node = atom(), suffix = tokens[p]?.t;
        if (suffix === '?' || suffix === '*' || suffix === '+') {
            p++;
            return { kind: suffix === '?' ? 'optional' : suffix === '*' ? 'zeroOrMore' : 'oneOrMore', item: node };
        }
        return node;
    };
    const atom = () => {
        const token = tokens[p];
        if (!token)
            return fail('An item is missing at the end');
        if (token.t === 'terminal') {
            p++;
            return { kind: 'terminal', text: token.v };
        }
        if (token.t === 'name') {
            p++;
            return { kind: 'rule', name: token.v };
        }
        if (token.t === '(') {
            p++;
            const inner = alternatives();
            if (tokens[p]?.t !== ')')
                fail('A ( is not closed');
            p++;
            return inner;
        }
        return fail(`${JSON.stringify(token.v)} cannot start an item`);
    };
    try {
        const node = alternatives();
        if (p < tokens.length)
            fail(`${JSON.stringify(tokens[p].v)} is not expected here`);
        return { ok: true, node };
    }
    catch (e) {
        const x = e;
        return { ok: false, error: x.error, at: x.at };
    }
}
/** The rule names an expression refers to. */
export function railroadReferences(node) {
    switch (node.kind) {
        case 'terminal': return [];
        case 'rule': return [node.name];
        case 'sequence':
        case 'choice': return node.items.flatMap(railroadReferences);
        default: return railroadReferences(node.item);
    }
}
//# sourceMappingURL=railroad.js.map