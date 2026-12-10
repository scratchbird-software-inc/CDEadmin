// A small, tolerant, dependency-free XML reader for the BPMN converter. It never throws, never fetches anything and never
// expands entities declared in a DOCTYPE: only the five predefined entities and numeric references are decoded.
// Every element records the 1-based line where it starts. Runs in Node and in the browser (no DOMParser).
export const XML_LIMITS = { bytes: 5_000_000, depth: 100, elements: 20_000 };
const NAMED = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };
/** Decode the five predefined entities and numeric references; anything else stays as written. */
export function decodeEntities(text, bad) {
    if (!text.includes('&'))
        return text;
    return text.replace(/&(#x[0-9A-Fa-f]+|#[0-9]+|[A-Za-z_][\w.-]*);/g, (whole, body) => {
        if (body[0] === '#') {
            const code = body[1] === 'x' ? parseInt(body.slice(2), 16) : parseInt(body.slice(1), 10);
            if (Number.isFinite(code) && code >= 0 && code <= 0x10ffff && !(code >= 0xd800 && code <= 0xdfff))
                return String.fromCodePoint(code);
            bad?.(whole);
            return whole;
        }
        if (Object.hasOwn(NAMED, body))
            return NAMED[body];
        bad?.(whole);
        return whole;
    });
}
const isNameStart = (c) => /[A-Za-z_:À-￿]/.test(c);
const isNameChar = (c) => /[A-Za-z0-9_:.\-·À-￿]/.test(c);
export function parseXml(input) {
    const problems = [];
    let doctype = false;
    let text = input.replace(/^﻿/, '').replace(/\r\n?/g, '\n');
    if (text.length > XML_LIMITS.bytes) {
        problems.push({ line: 1, message: `The file is larger than ${XML_LIMITS.bytes / 1_000_000} MB; only the first ${XML_LIMITS.bytes / 1_000_000} MB was read` });
        text = text.slice(0, XML_LIMITS.bytes);
    }
    const n = text.length;
    let i = 0, line = 1, elements = 0, root, depthReported = false, entityReported = false;
    const stack = [];
    // Elements deeper than the limit are skipped, with their content; this counts how many such elements are open.
    let skipping = 0;
    const advance = (to) => { for (let k = i; k < to && k < n; k++)
        if (text.charCodeAt(k) === 10)
            line++; i = Math.min(to, n); };
    const badEntity = (entity, at) => { if (!entityReported) {
        entityReported = true;
        problems.push({ line: at, message: `Entity ${entity} is not defined (only the five predefined entities and numeric references are read); it is kept as text` });
    } };
    const addText = (raw, cdata, at) => {
        const top = stack[stack.length - 1];
        if (!top || skipping)
            return;
        top.text += cdata ? raw : decodeEntities(raw, e => badEntity(e, at));
    };
    while (i < n) {
        const lt = text.indexOf('<', i);
        if (lt < 0) {
            addText(text.slice(i), false, line);
            advance(n);
            break;
        }
        if (lt > i) {
            addText(text.slice(i, lt), false, line);
            advance(lt);
        }
        // i is at "<".
        if (text.startsWith('<!--', i)) {
            const end = text.indexOf('-->', i + 4);
            if (end < 0) {
                problems.push({ line, message: 'A comment is not closed' });
                advance(n);
                break;
            }
            advance(end + 3);
            continue;
        }
        if (text.startsWith('<![CDATA[', i)) {
            const end = text.indexOf(']]>', i + 9);
            const stop = end < 0 ? n : end;
            if (end < 0)
                problems.push({ line, message: 'A CDATA section is not closed' });
            addText(text.slice(i + 9, stop), true, line);
            advance(end < 0 ? n : end + 3);
            continue;
        }
        if (text.startsWith('<?', i)) {
            const end = text.indexOf('?>', i + 2);
            if (end < 0) {
                problems.push({ line, message: 'A processing instruction is not closed' });
                advance(n);
                break;
            }
            advance(end + 2);
            continue;
        }
        if (text.startsWith('<!', i)) {
            // DOCTYPE (with an optional internal subset in brackets) or another declaration: skipped, never interpreted.
            const startLine = line;
            let j = i + 2, bracket = 0, quote = '';
            for (; j < n; j++) {
                const c = text[j];
                if (quote) {
                    if (c === quote)
                        quote = '';
                    continue;
                }
                if (c === '"' || c === "'")
                    quote = c;
                else if (c === '[')
                    bracket++;
                else if (c === ']')
                    bracket = Math.max(0, bracket - 1);
                else if (c === '>' && !bracket)
                    break;
            }
            const body = text.slice(i, j + 1);
            if (/^<!DOCTYPE/i.test(body)) {
                doctype = true;
                problems.push({ line: startLine, message: /<!ENTITY/i.test(body) ? 'A DOCTYPE with entity declarations was ignored (entities are never expanded or fetched)' : 'A DOCTYPE was ignored' });
            }
            advance(j + 1);
            continue;
        }
        if (text[i + 1] === '/') {
            let j = i + 2;
            while (j < n && isNameChar(text[j]))
                j++;
            const name = text.slice(i + 2, j);
            const gt = text.indexOf('>', j);
            const closeLine = line;
            advance(gt < 0 ? n : gt + 1);
            if (skipping) {
                skipping--;
                continue;
            }
            // Find the open element it closes; anything opened inside it and left open is closed with a note.
            let k = stack.length - 1;
            while (k >= 0 && stack[k].name !== name)
                k--;
            if (k < 0) {
                problems.push({ line: closeLine, message: `Closing tag </${name}> has no matching start tag; ignored` });
                continue;
            }
            while (stack.length - 1 > k) {
                const open = stack.pop();
                problems.push({ line: open.line, message: `Element <${open.name}> is not closed before </${name}>` });
            }
            stack.pop();
            continue;
        }
        // Start tag.
        const tagLine = line;
        let j = i + 1;
        if (j >= n || !isNameStart(text[j])) {
            problems.push({ line: tagLine, message: 'A "<" that does not start a tag; kept as text' });
            addText('<', true, tagLine);
            advance(i + 1);
            continue;
        }
        while (j < n && isNameChar(text[j]))
            j++;
        const name = text.slice(i + 1, j);
        const attrs = Object.create(null); // no inherited names such as "constructor"
        let selfClose = false, closed = false;
        for (;;) {
            while (j < n && /\s/.test(text[j]))
                j++;
            if (j >= n)
                break;
            const c = text[j];
            if (c === '>') {
                j++;
                closed = true;
                break;
            }
            if (c === '/' && text[j + 1] === '>') {
                selfClose = true;
                closed = true;
                j += 2;
                break;
            }
            if (c === '/' || c === '?') {
                j++;
                continue;
            }
            if (c === '<') {
                break;
            } // a new tag starts: this one was never finished
            if (!isNameStart(c)) {
                j++;
                continue;
            }
            let k = j;
            while (k < n && isNameChar(text[k]))
                k++;
            const key = text.slice(j, k);
            j = k;
            while (j < n && /\s/.test(text[j]))
                j++;
            if (text[j] !== '=') {
                problems.push({ line: tagLine, message: `Attribute "${key}" has no value; ignored` });
                continue;
            }
            j++;
            while (j < n && /\s/.test(text[j]))
                j++;
            const quote = text[j];
            let value;
            if (quote === '"' || quote === "'") {
                const end = text.indexOf(quote, j + 1);
                if (end < 0) {
                    value = text.slice(j + 1);
                    j = n;
                }
                else {
                    value = text.slice(j + 1, end);
                    j = end + 1;
                }
            }
            else {
                let e = j;
                while (e < n && !/[\s>]/.test(text[e]) && !(text[e] === '/' && text[e + 1] === '>'))
                    e++;
                value = text.slice(j, e);
                j = e;
                problems.push({ line: tagLine, message: `Attribute "${key}" is not quoted; read anyway` });
            }
            // Attribute-value normalisation: literal tabs and newlines are spaces; character references (&#10;) are kept.
            const decoded = decodeEntities(value.replace(/[\t\n]/g, ' '), e => badEntity(e, tagLine));
            if (!(key in attrs))
                attrs[key] = decoded;
        }
        // Skip to the end of what was read (newlines inside the tag count).
        advance(j);
        if (!closed)
            problems.push({ line: tagLine, message: `Start tag <${name}> is not closed with ">"` });
        if (skipping) {
            if (!selfClose)
                skipping++;
            continue;
        }
        if (elements >= XML_LIMITS.elements) {
            problems.push({ line: tagLine, message: `The file has more than ${XML_LIMITS.elements} elements; the rest was not read` });
            break;
        }
        if (stack.length >= XML_LIMITS.depth) {
            if (!depthReported) {
                depthReported = true;
                problems.push({ line: tagLine, message: `Elements nested deeper than ${XML_LIMITS.depth} levels are not read` });
            }
            if (!selfClose)
                skipping = 1;
            continue;
        }
        elements++;
        const colon = name.indexOf(':');
        const node = { name, local: colon < 0 ? name : name.slice(colon + 1), attrs, children: [], text: '', line: tagLine };
        const parent = stack[stack.length - 1];
        if (parent) {
            node.parent = parent;
            parent.children.push(node);
        }
        else if (!root)
            root = node;
        else {
            problems.push({ line: tagLine, message: `A second root element <${name}> was ignored` });
            if (!selfClose)
                skipping = 1;
            continue;
        }
        if (!selfClose)
            stack.push(node);
        else if (!parent && root === node) { /* an empty root */ }
    }
    for (const open of stack)
        problems.push({ line: open.line, message: `Element <${open.name}> is not closed` });
    return { root, problems, doctype };
}
// ----- Helpers for reading the tree -----
/** The value of an attribute by its plain name (an unprefixed attribute). */
export const attr = (node, name) => node.attrs[name];
/** The children with this local name. */
export const kids = (node, local) => node.children.filter(child => child.local === local);
/** The first child with this local name. */
export const kid = (node, local) => node.children.find(child => child.local === local);
/** The text of an element with whitespace collapsed. */
export const textOf = (node) => node ? node.text.replace(/\s+/g, ' ').trim() : '';
//# sourceMappingURL=xml.js.map