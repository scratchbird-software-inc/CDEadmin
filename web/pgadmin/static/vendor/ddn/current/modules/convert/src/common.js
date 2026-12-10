// Shared parts of the converters into DDN: the result, the report, and a small DDN text writer.
export class Notes {
    list = [];
    approximated(line, message) { this.list.push({ line, kind: 'approximated', message }); }
    dropped(line, message) { this.list.push({ line, kind: 'dropped', message }); }
    unsupported(line, message) { this.list.push({ line, kind: 'unsupported', message }); }
}
/** Quote a value for DDN: always quoted, with the delimiter doubled. */
export const q = (value) => '"' + value.replace(/"/g, '""') + '"';
/** Give every source name one file-unique DDN name; names are always written quoted. */
export class Names {
    used = new Set();
    map = new Map();
    name(source) {
        const known = this.map.get(source);
        if (known)
            return known;
        const base = source.trim() || 'item';
        let name = base, i = 2;
        while (this.used.has(name))
            name = `${base} ${i++}`;
        this.used.add(name);
        this.map.set(source, name);
        return name;
    }
    has(source) { return this.map.has(source); }
    /** A fresh name that no source name maps to. */
    fresh(base) { let name = base, i = 2; while (this.used.has(name))
        name = `${base} ${i++}`; this.used.add(name); return name; }
}
/** Indented DDN text. */
export class Writer {
    lines = [];
    line(depth, text) { this.lines.push('    '.repeat(depth) + text); return this; }
    blank() { if (this.lines.length && this.lines[this.lines.length - 1] !== '')
        this.lines.push(''); return this; }
    /** A nested property block written from a plain object; arrays become `item` lists. */
    block(depth, value) {
        for (const [key, entry] of Object.entries(value)) {
            if (entry === undefined)
                continue;
            if (Array.isArray(entry)) {
                this.line(depth, key);
                for (const item of entry) {
                    if (item !== null && typeof item === 'object') {
                        this.line(depth + 1, 'item');
                        this.block(depth + 2, item);
                    }
                    else
                        this.line(depth + 1, 'item ' + scalar(item));
                }
            }
            else if (entry !== null && typeof entry === 'object') {
                this.line(depth, key);
                this.block(depth + 1, entry);
            }
            else
                this.line(depth, key + ' ' + scalar(entry));
        }
        return this;
    }
    comment(depth, text) { for (const part of text.split('\n'))
        this.line(depth, '// ' + part); return this; }
    toString() { return this.lines.join('\n').replace(/\n+$/, '') + '\n'; }
}
const scalar = (value) => typeof value === 'string' ? q(value) : String(value);
/**
 * Split Mermaid source into lines, removing `%%` comments, the `---` front matter and `%%{init}%%` directives.
 * Returns the title from front matter when one is given.
 */
export function prepare(text, notes) {
    const raw = text.replace(/^﻿/, '').replace(/\r\n?/g, '\n').split('\n');
    const lines = [];
    let title, i = 0;
    while (i < raw.length && raw[i].trim() === '')
        i++;
    if (raw[i]?.trim() === '---') {
        const start = i++;
        for (; i < raw.length && raw[i].trim() !== '---'; i++) {
            const match = /^\s*title\s*:\s*(.*?)\s*$/.exec(raw[i]);
            if (match)
                title = unquote(match[1]);
            else if (raw[i].trim())
                notes.dropped(i + 1, 'Front-matter setting not carried: ' + raw[i].trim());
        }
        if (i >= raw.length) {
            notes.dropped(start + 1, 'Front matter is not closed with ---');
            i = start + 1;
        }
        else
            i++;
    }
    for (; i < raw.length; i++) {
        let textLine = raw[i];
        if (/^\s*%%\{.*\}%%\s*$/.test(textLine)) {
            notes.dropped(i + 1, 'Mermaid directive not carried (DDN uses its own defaults)');
            continue;
        }
        if (/^\s*%%/.test(textLine))
            continue;
        textLine = textLine.replace(/\s+%%(?!\{).*$/, '');
        if (textLine.trim())
            lines.push({ n: i + 1, text: textLine });
    }
    return { lines, ...(title ? { title } : {}) };
}
export const unquote = (value) => {
    const text = value.trim();
    return /^"[\s\S]*"$/.test(text) ? text.slice(1, -1) : /^'[\s\S]*'$/.test(text) ? text.slice(1, -1) : text;
};
/** Mermaid label text: strip quotes, markdown backticks, and turn <br> into a space. */
export const label = (value) => unquote(unquote(value).replace(/^`([\s\S]*)`$/, '$1')).replace(/<br\s*\/?>/gi, ' ').replace(/\s+/g, ' ').trim();
//# sourceMappingURL=common.js.map