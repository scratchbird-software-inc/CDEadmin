// Mermaid packet-beta / packet → DDN packet layout (packet.layout@1): one record whose data table lists the fields in bit order.
import { label, Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'packet.layout@1';
export function packet(lines, title, notes) {
    const fields = [];
    let heading = title, next = 0;
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title\s+(.+)$/i.exec(t))) {
            heading = label(m[1]);
            continue;
        }
        if (/^(accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/[\s:]/)[0]}" not carried`);
            continue;
        }
        if ((m = /^(\+(\d+)|(\d+)(?:\s*-\s*(\d+))?)\s*:\s*(.*)$/.exec(t))) {
            let start, end;
            if (m[2] !== undefined) {
                start = next;
                end = next + Number(m[2]) - 1;
                if (Number(m[2]) < 1) {
                    notes.unsupported(n, 'A field must be at least 1 bit wide: ' + t);
                    continue;
                }
            }
            else {
                start = Number(m[3]);
                end = m[4] !== undefined ? Number(m[4]) : start;
            }
            const name = label(m[5]);
            if (end < start) {
                notes.unsupported(n, `Field "${name}": the range ${start}-${end} ends before it starts`);
                continue;
            }
            if (!name) {
                notes.unsupported(n, `Bits ${start}-${end} have no field name`);
                continue;
            }
            fields.push({ start, bits: end - start + 1, name, line: n });
            next = end + 1;
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    const kept = [];
    for (const f of [...fields].sort((a, b) => a.start - b.start || a.line - b.line)) {
        const last = kept[kept.length - 1];
        if (last && f.start < last.start + last.bits) {
            notes.unsupported(f.line, `Field "${f.name}" overlaps "${last.name}"; DDN does not allow overlapping fields`);
            continue;
        }
        kept.push(f);
    }
    if (!kept.length)
        return { ddn: '', diagram: 'packet-beta', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The packet diagram has no fields to convert' }] };
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(heading ?? 'Packet');
    const recordName = names.fresh(heading ? heading + ' fields' : 'Packet fields');
    // A start column is written only when the fields leave a gap (including a first field that does not begin at bit 0).
    let at = 0, gaps = false;
    for (const f of kept) {
        if (f.start !== at)
            gaps = true;
        at = f.start + f.bits;
    }
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    out.line(1, `element ${q(recordName)} as record`);
    out.line(2, 'with').block(3, { content: { shape: 'record' } });
    out.line(2, 'data').line(3, gaps ? 'field.bits:integer.start:integer' : 'field.bits:integer');
    const used = new Set();
    for (const f of kept) {
        let name = f.name, i = 2;
        while (used.has(name))
            name = `${f.name} ${i++}`;
        used.add(name);
        out.line(3, `${q(name)}.${f.bits}` + (gaps ? `.${f.start}` : ''));
    }
    return { ddn: out.toString(), diagram: 'packet-beta', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=packet.js.map