/** Read one scalar token or quoted text ('...' or "..." with the quote doubled to write it) from the start of `text`; returns the value and the rest. */
function token(text) {
    const t = text.trimStart();
    const quote = t[0];
    if (quote === '"' || quote === "'") {
        let out = '';
        for (let i = 1; i < t.length; i++) {
            if (t[i] === quote) {
                if (t[i + 1] === quote) {
                    out += quote;
                    i++;
                }
                else
                    return { value: out, quoted: true, rest: t.slice(i + 1) };
            }
            else
                out += t[i];
        }
        return undefined;
    }
    const m = /^(\S+)(.*)$/.exec(t);
    return m ? { value: m[1], quoted: false, rest: m[2] } : undefined;
}
/** The text after a header's ` : ` (outside quotes), and the head before it. */
function splitTitle(text) {
    let quote = '';
    for (let i = 0; i < text.length; i++) {
        const c = text[i];
        if (quote) {
            if (c === quote) {
                if (text[i + 1] === quote)
                    i++;
                else
                    quote = '';
            }
            continue;
        }
        if ((c === '"' || c === "'") && (i === 0 || /\s/.test(text[i - 1]))) {
            quote = c;
            continue;
        }
        if (c === ':' && /\s/.test(text[i - 1] ?? ' ') && /\s|$/.test(text[i + 1] ?? ''))
            return { head: text.slice(0, i), title: text.slice(i + 1) };
    }
    return { head: text };
}
/** A title: quoted text is decoded, plain text is taken whole (a title may be several words). */
const titleText = (raw) => { const t = token(raw); return t && t.quoted && !t.rest.trim() ? t.value : raw.trim(); };
const scalar = (raw) => {
    const t = token(raw);
    if (!t)
        return raw.trim();
    if (t.quoted || t.rest.trim())
        return t.quoted ? t.value : raw.trim();
    if (/^-?\d+(\.\d+)?$/.test(t.value))
        return Number(t.value);
    return t.value === 'true' ? true : t.value === 'false' ? false : t.value;
};
function rowsOf(source) {
    const root = { n: 0, indent: -1, text: '', children: [] };
    const stack = [root];
    source.replace(/^\uFEFF/, '').split(/\r\n|\r|\n/).forEach((raw, i) => {
        if (!raw.trim() || raw.trimStart().startsWith('//'))
            return;
        const lead = /^[ \t]*/.exec(raw)[0];
        const indent = lead.replace(/\t/g, '    ').length;
        const row = { n: i + 1, indent, text: raw.trim(), children: [] };
        while (stack.length > 1 && stack[stack.length - 1].indent >= indent)
            stack.pop();
        stack[stack.length - 1].children.push(row);
        stack.push(row);
    });
    return root.children;
}
const UNSAFE = new Set(['__proto__', 'constructor', 'prototype']);
const bag = (parent, key) => {
    const next = parent[key];
    return (parent[key] = typeof next === 'object' && next !== null && !Array.isArray(next) ? next : {});
};
/** Put the properties written under a `with` row into `into`: `key value` lines, dotted keys, nested blocks and `item` lists. */
function readProps(rows, into, problem) {
    const listOf = (row) => {
        const kids = row.children;
        if (kids.length && kids.every(k => /^item(\s|$)/.test(k.text)))
            return kids.map(k => { const rest = k.text.slice(4).trim(); if (k.children.length) {
                const o = {};
                readProps(k.children, o, problem);
                return o;
            } return scalar(rest); });
        return undefined;
    };
    for (const row of rows) {
        const k = token(row.text);
        if (!k || k.quoted) {
            problem(row.n, 'A property line is not understood and is ignored: ' + row.text.slice(0, 60));
            continue;
        }
        const keys = k.value.split('.');
        if (keys.some(x => UNSAFE.has(x))) {
            problem(row.n, 'A property name is not allowed and is ignored: ' + k.value.slice(0, 40));
            continue;
        }
        let at = into;
        for (const key of keys.slice(0, -1))
            at = bag(at, key);
        const last = keys[keys.length - 1];
        if (k.rest.trim())
            at[last] = scalar(k.rest);
        else if (row.children.length) {
            const list = listOf(row);
            if (list !== undefined)
                at[last] = list;
            else
                readProps(row.children, bag(at, last), problem);
        }
        else
            at[last] = {};
    }
}
const isConnector = (text) => /^(connect|relation)\b/.test(text);
/** Read one `element` row (and the elements nested in it). */
function readElement(row, problem, count) {
    const t = token(row.text.replace(/^element\s+/, ''));
    if (!t) {
        problem(row.n, 'An element line is not understood and is ignored');
        return undefined;
    }
    const split = splitTitle(t.rest);
    const asMatch = /^\s*as\s+(.*)$/s.exec(split.head);
    const word = asMatch ? token(asMatch[1])?.value : undefined;
    const props = {};
    const children = [];
    for (const c of row.children) {
        if (c.text === 'with')
            readProps(c.children, props, problem);
        else if (/^element\s/.test(c.text)) {
            const child = readElement(c, problem, count);
            if (child)
                children.push(child);
        }
        else if (isConnector(c.text))
            count.relations++;
        else
            problem(c.n, 'A line inside an element is not understood and is ignored: ' + c.text.slice(0, 60));
    }
    const header = split.title === undefined ? undefined : titleText(split.title);
    const title = header ?? (typeof props.title === 'string' ? props.title : undefined);
    const id = typeof props.id === 'string' ? props.id : t.value;
    const listed = Array.isArray(props.members) ? props.members.map(m => typeof m === 'object' && m !== null ? String(m.id ?? '') : String(m)) : [];
    const meta = typeof props.metadata === 'object' && props.metadata !== null && !Array.isArray(props.metadata) ? props.metadata : {};
    return { name: t.value, id, ...(title !== undefined ? { title } : {}), role: word || (children.length ? 'container' : 'object'), props, meta, children, members: [...children.map(c => c.id), ...listed], line: row.n };
}
const viewHeader = (row) => {
    const t = token(row.text.slice(4));
    const split = splitTitle(t ? t.rest : '');
    const asMatch = /^\s*as\s+(.*)$/s.exec(split.head);
    const title = split.title === undefined ? undefined : titleText(split.title);
    return { name: t?.value ?? '', profile: (asMatch ? token(asMatch[1])?.value : undefined) ?? '', ...(title !== undefined ? { title } : {}) };
};
/** The elements a view owns: those listed in its `selection.include` (from the elements written outside it), else those nested in it, else every one written outside it. */
function selectOwned(props, own, outside) {
    const sel = props.selection?.include;
    if (Array.isArray(sel)) {
        const ids = new Set(sel.map(s => String(s.id ?? s)));
        return outside.filter(e => ids.has(e.id));
    }
    return [...(own.length ? own : outside)];
}
/**
 * Read the first view of one of the given diagram types from SBN text. Problems with the text, and any other views, are written to
 * `notes`; undefined when the text has no such view.
 */
export function readSbnView(text, profiles, notes) {
    const source = String(text ?? '');
    if (!source.trim()) {
        notes.problem(0, 'There is no SBN text');
        return undefined;
    }
    const rows = rowsOf(source);
    const views = rows.filter(r => /^view\s/.test(r.text));
    if (!views.length) {
        notes.problem(0, 'The SBN text has no view');
        return undefined;
    }
    let chosen, header;
    for (const v of views) {
        const h = viewHeader(v);
        if (!chosen && profiles.includes(h.profile)) {
            chosen = v;
            header = h;
        }
        else
            notes.problem(v.n, `The view "${h.name}" (${h.profile || 'no diagram type'}) is not exported: one view is exported at a time (the first of the right type is used)`);
    }
    if (!chosen || !header) {
        notes.problem(0, `The SBN text has no ${profiles.join(' or ')} view`);
        return undefined;
    }
    const props = {};
    const count = { relations: 0 };
    const items = [];
    for (const c of chosen.children) {
        if (c.text === 'with')
            readProps(c.children, props, notes.problem);
        else if (/^element\s/.test(c.text)) {
            const item = readElement(c, notes.problem, count);
            if (item)
                items.push(item);
        }
        else if (isConnector(c.text))
            count.relations++;
        else
            notes.problem(c.n, 'A line inside the view is not understood and is ignored: ' + c.text.slice(0, 60));
    }
    // A long-form view lists its elements in `selection.include`, written outside the view.
    if (Array.isArray(props.selection?.include)) {
        const outside = [];
        for (const r of rows)
            if (/^element\s/.test(r.text)) {
                const item = readElement(r, () => { }, { relations: 0 });
                if (item)
                    outside.push(item);
            }
        items.splice(0, items.length, ...selectOwned(props, items, outside));
    }
    return { profile: header.profile, name: header.name, ...(typeof props.title === 'string' ? { title: props.title } : header.title !== undefined ? { title: header.title } : {}), items, relations: count.relations };
}
/** Every view of the SBN text, with the elements of each (a long-form view lists them in `selection.include`), for the exporters that choose among views. */
export function readSbn(text) {
    const problems = [];
    const problem = (line, message) => { problems.push({ line, message }); };
    const count = { relations: 0 };
    const flat = (items) => items.flatMap(i => [{ id: i.id, name: i.name, role: i.role, title: i.title ?? '', line: i.line, props: i.props, members: i.members }, ...flat(i.children)]);
    const topElements = [];
    const views = [];
    for (const row of rowsOf(String(text ?? ''))) {
        if (/^view\s/.test(row.text)) {
            const h = viewHeader(row);
            const props = {};
            const own = [];
            for (const c of row.children) {
                if (c.text === 'with')
                    readProps(c.children, props, problem);
                else if (/^element\s/.test(c.text)) {
                    const item = readElement(c, problem, count);
                    if (item)
                        own.push(item);
                }
            }
            views.push({ id: typeof props.id === 'string' ? props.id : h.name, name: h.name, profile: h.profile, title: typeof props.title === 'string' ? props.title : h.title ?? '', line: row.n, props, elements: flat(own) });
        }
        else if (/^element\s/.test(row.text)) {
            const item = readElement(row, problem, count);
            if (item)
                topElements.push(...flat([item]));
        }
    }
    return { views: views.map(v => ({ ...v, elements: selectOwned(v.props, v.elements, topElements) })), problems };
}
/** A metadata value (in the bag of the diagram type) as text: strings as written, numbers and words as written; undefined when not written. */
export function field(item, bagName, key) {
    const b = item.meta[bagName];
    if (typeof b !== 'object' || b === null)
        return undefined;
    const v = b[key];
    return typeof v === 'string' ? v : typeof v === 'number' || typeof v === 'boolean' ? String(v) : undefined;
}
//# sourceMappingURL=sbn-read.js.map