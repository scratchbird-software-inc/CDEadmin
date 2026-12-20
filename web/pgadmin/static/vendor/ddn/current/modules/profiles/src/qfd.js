const clean = (v) => typeof v === 'string' ? v.trim() : '';
const NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/;
const r12 = (v) => Number(v.toPrecision(12));
/** A displayed number: at most 4 decimals, trailing zeros removed, never "-0". */
export const qfdNumber = (v) => String(Number(v.toFixed(4)) || 0);
export const qfdCaption = (n, c) => `${n} need${n === 1 ? '' : 's'}, ${c} characteristic${c === 1 ? '' : 's'}`;
/** The ring style of a strength: 1 an open circle, 3 a double ring, 9 a filled circle; any other number has none. */
export const qfdBand = (v) => v === 1 ? 1 : v === 3 ? 3 : v === 9 ? 9 : 0;
export function computeQfd(items, links, strengths) {
    const issues = [], add = (code, message, key, flag) => issues.push({ code, message, ...(key ? { key } : {}), ...(flag ? { [flag]: true } : {}) });
    const kinds = items.map(n => clean(n.kind)), titles = new Map(items.map(n => [n.key, clean(n.title)])), unplaced = [];
    items.forEach((n, i) => { if (kinds[i] !== 'need' && kinds[i] !== 'characteristic') {
        unplaced.push({ key: n.key, title: clean(n.title), kind: kinds[i] });
        if (kinds[i])
            add('DDN-QFD-KIND', `The kind "${kinds[i]}" is not need or characteristic: this object is not part of the house`, n.key, 'error');
        else
            add('DDN-QFD-KIND', 'This object has no kind: set x_qfd.kind to need or characteristic', n.key, 'incomplete');
    } });
    const seen = new Set(), dup = (n, what) => { const t = clean(n.title).toLowerCase(); if (t) {
        const id = what + '\0' + t;
        if (seen.has(id))
            add('DDN-QFD-DUPLICATE', `Two ${what}s have the title "${clean(n.title)}"`, n.key);
        else
            seen.add(id);
    } };
    const cols = items.filter((_, i) => kinds[i] === 'characteristic'), index = new Map();
    cols.forEach((n, c) => { dup(n, 'characteristic'); const t = clean(n.title).toLowerCase(); if (!index.has(t))
        index.set(t, c); });
    const needs = items.filter((_, i) => kinds[i] === 'need').map(n => {
        dup(n, 'need');
        const v = n.weight;
        let weight, written = '';
        if (v === undefined || v === null)
            add('DDN-QFD-WEIGHT', 'This need has no weight: set x_qfd.weight (it adds nothing to the importance)', n.key, 'incomplete');
        else if (typeof v === 'number' && Number.isFinite(v) && v >= 0)
            weight = v;
        else {
            written = typeof v === 'string' ? v : String(v);
            add('DDN-QFD-WEIGHT', `The weight must be a finite number that is not negative, and ${typeof v === 'number' ? String(v) : '"' + v + '"'} is not one (it adds nothing to the importance)`, n.key, 'error');
        }
        const cells = cols.map(() => undefined), notRead = [], offHouse = [], repeated = [], text = clean(n.links);
        if (text)
            for (const raw of text.split(',')) {
                const part = raw.trim(), colon = part.lastIndexOf(':'), title = part.slice(0, colon).trim(), num = part.slice(colon + 1).trim();
                if (!part)
                    continue;
                if (colon < 1 || !title || !NUMBER.test(num) || !(Number(num) >= 0) || !Number.isFinite(Number(num))) {
                    notRead.push(part);
                    continue;
                }
                const at = index.get(title.toLowerCase());
                if (at === undefined)
                    offHouse.push(part);
                else if (cells[at] !== undefined)
                    repeated.push(part);
                else
                    cells[at] = Number(num);
            }
        if (notRead.length)
            add('DDN-QFD-LINKS', `Links must read Title:number with a finite number that is not negative; not read: ${notRead.join('; ')}`, n.key, 'error');
        if (offHouse.length)
            add('DDN-QFD-LINKS', `These links name no characteristic of the house: ${offHouse.join('; ')}`, n.key, 'error');
        if (repeated.length)
            add('DDN-QFD-DUPLICATE', `A characteristic is named twice; the first number is used: ${repeated.join('; ')}`, n.key);
        return { key: n.key, title: clean(n.title), note: clean(n.note), weight, written, cells, notRead, offHouse, repeated };
    });
    const chars = cols.map((n, c) => {
        const d = clean(n.direction), ok = d === 'up' || d === 'down' || d === 'target' || d === '';
        if (!ok)
            add('DDN-QFD-DIRECTION', `The direction "${d}" is not up, down or target`, n.key, 'error');
        let sum = 0;
        for (const need of needs)
            if (need.weight !== undefined && need.cells[c] !== undefined)
                sum += need.weight * need.cells[c];
        return { key: n.key, title: clean(n.title), unit: clean(n.unit), note: clean(n.note), direction: ok ? d : '', badDirection: ok ? '' : d, importance: r12(sum) };
    });
    const roof = [], skipped = [], pairs = new Set(), at = new Map(cols.map((n, c) => [n.key, c]));
    for (const l of links) {
        const word = clean(l.correlation), a = at.get(l.from), b = at.get(l.to), skip = (why, flag) => { add('DDN-QFD-CORRELATION', why, l.key, flag); skipped.push({ key: l.key, a: titles.get(l.from) ?? '', b: titles.get(l.to) ?? '', word, why }); };
        if (l.from === l.to)
            skip('A characteristic cannot be correlated with itself', 'error');
        else if (a === undefined || b === undefined)
            skip('A correlation must join two characteristics', 'error');
        else if (!word)
            skip('This correlation has no word: set x_qfd.correlation to positive or negative (it is not drawn)', 'incomplete');
        else if (word !== 'positive' && word !== 'negative')
            skip(`The correlation "${word}" is not positive or negative`, 'error');
        else {
            const id = Math.min(a, b) + ':' + Math.max(a, b);
            if (pairs.has(id))
                add('DDN-QFD-DUPLICATE', 'The same two characteristics are correlated twice; the first is kept', l.key);
            else {
                pairs.add(id);
                roof.push({ key: l.key, i: Math.min(a, b), j: Math.max(a, b), sign: word === 'positive' ? '+' : '-' });
            }
        }
    }
    if (!needs.length)
        add('DDN-QFD-EMPTY', 'This house has no need: add an object with x_qfd.kind need');
    if (!cols.length)
        add('DDN-QFD-EMPTY', 'This house has no characteristic: add an object with x_qfd.kind characteristic');
    if (!clean(strengths))
        add('DDN-QFD-STRENGTHS', 'No qfd_strengths text: write the strength symbols and their numbers, for example "blank 0, weak 1, medium 3, strong 9"', undefined, 'incomplete');
    return { needs, chars, roof, skipped, unplaced, issues };
}
//# sourceMappingURL=qfd.js.map