// Mermaid sankey-beta → DDN chart.sankey@1. Each CSV line "source,target,value" becomes one flow record.
import { Names, Notes, Writer } from '../common.js';
import { toNumber, writeChart } from './pie.js';
/** Split one CSV line; a field may be double-quoted, with "" for a quote. Returns undefined for a malformed line. */
function csv(text) {
    const fields = [];
    let i = 0;
    for (;;) {
        while (text[i] === ' ' || text[i] === '\t')
            i++;
        let field = '';
        if (text[i] === '"') {
            i++;
            for (;;) {
                if (i >= text.length)
                    return undefined;
                if (text[i] === '"') {
                    if (text[i + 1] === '"') {
                        field += '"';
                        i += 2;
                        continue;
                    }
                    i++;
                    break;
                }
                field += text[i++];
            }
            while (text[i] === ' ' || text[i] === '\t')
                i++;
            if (i < text.length && text[i] !== ',')
                return undefined;
        }
        else {
            const end = text.indexOf(',', i), stop = end < 0 ? text.length : end;
            field = text.slice(i, stop).trim();
            i = stop;
        }
        fields.push(field);
        if (i >= text.length)
            return fields;
        i++; // the comma
    }
}
export function sankey(lines, title, notes) {
    const first = lines[0]?.n ?? 0;
    const flows = [];
    const reaches = (from, to) => {
        const seen = new Set(), stack = [from];
        while (stack.length) {
            const node = stack.pop();
            if (node === to)
                return true;
            if (seen.has(node))
                continue;
            seen.add(node);
            for (const f of flows)
                if (f.source === node)
                    stack.push(f.target);
        }
        return false;
    };
    for (const { n, text } of lines.slice(1)) {
        const fields = csv(text.trim());
        if (!fields) {
            notes.unsupported(n, 'Line is not valid CSV: ' + text.trim());
            continue;
        }
        if (fields.length === 1 && fields[0] === '')
            continue;
        if (fields.length !== 3) {
            notes.unsupported(n, `A flow needs "source,target,value" but this line has ${fields.length} field(s)`);
            continue;
        }
        const [source, target, raw] = fields, value = toNumber(raw);
        if (!source || !target) {
            notes.unsupported(n, 'A flow needs both a source and a target name');
            continue;
        }
        if (value === undefined) {
            notes.unsupported(n, `Flow value is not a number: ${raw}`);
            continue;
        }
        if (value <= 0) {
            notes.unsupported(n, `Flow ${source} to ${target} has value ${value}; DDN flows must be positive`);
            continue;
        }
        if (source === target || reaches(target, source)) {
            notes.unsupported(n, `Flow ${source} to ${target} would form a loop; DDN sankey flows must not loop`);
            continue;
        }
        flows.push({ source, target, value, line: n });
    }
    if (!flows.length) {
        notes.unsupported(first, 'The sankey has no flows to draw');
        return { ddn: '', diagram: 'sankey-beta', report: notes.list };
    }
    const names = new Names(), out = new Writer();
    out.line(0, 'version ddn-next-1').blank();
    const rows = flows.map(f => ({ title: `${f.source} to ${f.target}`, fields: { source: f.source, target: f.target, value: f.value } }));
    writeChart(out, names, {
        profile: 'chart.sankey@1', viewName: names.fresh(title ?? 'Sankey'), ...(title ? { title } : {}), rows,
        options: { mark: 'sankey', x: 'metadata.x_record.source', target: 'metadata.x_record.target', y: 'metadata.x_record.value' },
    });
    return { ddn: out.toString(), diagram: 'sankey-beta', profile: 'chart.sankey@1', report: notes.list };
}
//# sourceMappingURL=sankey.js.map