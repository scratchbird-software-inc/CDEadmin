export function columnPercentages(columns) {
    if (!columns.length)
        return [];
    const values = columns.map(c => c.percentage === undefined ? null : c.percentage);
    if (values.some(v => v !== null && (!Number.isFinite(v) || v < 0)))
        throw new Error('Invalid column percentage');
    const widths = values.map(v => v ?? 0);
    let sum = widths.reduce((a, b) => a + b, 0);
    if (sum > 100) {
        let excess = sum - 100;
        while (excess > 1e-9) {
            const greatest = Math.max(...widths);
            const top = widths.map((n, i) => n === greatest ? i : -1).filter(i => i >= 0);
            const next = Math.max(0, ...widths.filter(n => n < greatest));
            const reduction = Math.min(excess / top.length, greatest - next);
            if (reduction <= 0)
                break;
            for (const index of top)
                widths[index] = (widths[index] ?? 0) - reduction;
            excess -= reduction * top.length;
        }
        sum = 100;
    }
    const auto = values.map((n, i) => n === null ? i : -1).filter(i => i >= 0);
    if (auto.length)
        for (const i of auto)
            widths[i] = (100 - sum) / auto.length;
    else if (sum < 100)
        widths[widths.length - 1] = (widths[widths.length - 1] ?? 0) + 100 - sum;
    return widths;
}
export function wrapCell(value, width, measure, maxLines = 6, options = {}) {
    const text = value === null || value === undefined ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value);
    // U+2028 (an SBNN line break) starts a new line; other newlines are shown as spaces.
    if (text.includes('\u2028')) {
        const lines = text.split('\u2028').flatMap(part => wrapCell(part, width, measure, Infinity).lines), cap = Math.max(1, Math.floor(maxLines));
        if (lines.length <= cap)
            return { value: text, lines, truncated: false };
        const kept = lines.slice(0, cap);
        let last = kept[cap - 1] ?? '';
        while (last && measure(last + '…') > width)
            last = last.slice(0, -1);
        kept[cap - 1] = last + '…';
        return { value: text, lines: kept, truncated: true };
    }
    const normalized = text.replace(/\r\n?|\n/g, ' ');
    const output = [];
    let line = '', overflow = false;
    // A word is never split: a line breaks only between words (or after a slash, as in ORGANIZATION/PARTY). A word wider than the width stands alone on its line, and either overflows it
    // or, when `clipWords` is set (a box of a fixed size), is cut with a closing ellipsis.
    for (const word of normalized.match(/[^\s/]*\/\s*|[^\s/]+\s*|\s+/g) ?? ['']) {
        if (line && measure((line + word).trimEnd()) > width) {
            output.push(line.trimEnd());
            line = '';
        }
        // A space that does not fit ends the line; it never starts the next one as an empty line.
        if (!line && !word.trim())
            continue;
        line += word;
        const bare = line.trimEnd();
        if (measure(bare) > width && !/\s/.test(bare)) {
            overflow = true;
            if (options.clipWords) {
                let cut = bare;
                while (cut.length > 1 && measure(cut + '…') > width)
                    cut = cut.slice(0, -1);
                line = cut + '…';
            }
        }
    }
    if (line || !output.length)
        output.push(line.trimEnd());
    const cap = Math.max(1, Math.floor(maxLines));
    const truncated = output.length > cap;
    const lines = output.slice(0, cap);
    if (truncated) {
        let last = lines[cap - 1] ?? '';
        while (last && measure(last + '…') > width)
            last = last.slice(0, -1);
        lines[cap - 1] = last + '…';
    }
    return { value: text, lines, truncated, ...(overflow ? { overflow: true } : {}) };
}
/** The width of the widest word in a text (words are separated by white space; a line break counts as a space). */
export function longestWord(value, measure) {
    const text = value === null || value === undefined ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value);
    return Math.max(0, ...(text.match(/[^\s/]*\/|[^\s/]+/g) ?? []).map(word => measure(word)));
}
export function layoutTable(columns, rows, width, measure, options = {}) {
    const percentages = columnPercentages(columns);
    const widths = percentages.map(p => width * p / 100);
    const pad = 8;
    // A word is never split, so a column is at least as wide as its longest word when the table can spare it: the surplus of the other columns pays for it.
    if (options.clipWords !== true && columns.length > 1) {
        const all = options.header === false ? rows : [columns.map(c => c.label ?? c.id), ...rows];
        const need = columns.map((_, i) => Math.max(0, ...all.map(row => longestWord(row[i], measure))) + pad * 2);
        for (let guard = 0; guard < columns.length; guard++) {
            const short = widths.map((w, i) => Math.max(0, need[i] - w)), lack = short.reduce((a, b) => a + b, 0);
            if (lack <= 0.01)
                break;
            const spare = widths.map((w, i) => Math.max(0, w - need[i])), room = spare.reduce((a, b) => a + b, 0);
            if (room <= 0.01)
                break;
            const take = Math.min(1, lack / room);
            for (let i = 0; i < widths.length; i++)
                widths[i] = widths[i] + short[i] * Math.min(1, room / lack) - spare[i] * take;
        }
    }
    const lineHeight = options.lineHeight ?? 20;
    // Character units are the default font's zero advance, not a wide glyph.
    const characterWidth = measure('0');
    const fits = columns.length > 0 && columns.every((c, i) => (widths[i] ?? 0) >= characterWidth * Math.max(1, c.min_chars ?? options.minChars ?? 1) + pad * 2);
    if (!fits)
        return { fits: false, widths, percentages, rows: [], height: 32 };
    const source = options.header === false ? rows : [columns.map(c => c.label ?? c.id), ...rows];
    const laid = source.map(row => { const cells = columns.map((c, i) => wrapCell(row[i], Math.min((widths[i] ?? 0) - pad * 2, c.max_chars === undefined ? Infinity : characterWidth * c.max_chars), measure, c.max_lines ?? options.maxLines ?? 6, { clipWords: options.clipWords === true || c.max_chars !== undefined })); return { cells, height: Math.max(...cells.map(c => c.lines.length), 1) * lineHeight + pad }; });
    return { fits, widths, percentages, rows: laid, height: laid.reduce((sum, row) => sum + row.height, 0) };
}
//# sourceMappingURL=table.js.map