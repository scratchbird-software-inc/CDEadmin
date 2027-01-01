/**
 * circular.returns@1 (catalogue C154): the tables, the lists and the checks of one returns record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: reasons (containers with x_returns note) and the products returned for each reason (objects written inside a reason with x_returns quantity, unit, assessment,
 * disposition, recovered, recovered_unit, evidence and note). A record states what was written: the only derived values are the counts per reason and per disposition, the quantity per reason and per disposition
 * in each unit, and the share of each of those quantities in the total of the same unit (a whole percent, a half rounded up, by whole-number arithmetic on thousandths). Units are never converted or added together,
 * the recovery evidence is drawn as written and nothing is derived from it. Nothing decides a credit or a refund, certifies a material, assesses a life cycle or scores circularity. The rules are in standard/codex/CIRCULAR-RETURNS-RULES.md.
 */
export const RETURNS_REASON_KIND = 'reason', RETURNS_PRODUCT_KIND = 'product';
/** The six fixed disposition words, in the order the disposition table draws them. */
export const RETURNS_DISPOSITIONS = ['resell', 'repair', 'refurbish', 'remanufacture', 'recycle', 'dispose'];
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
const written = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const missing = (v) => written(v) === '';
/** A quantity as whole thousandths: a number or a text of at most 9 digits, a point and at most 3 digits, never negative; undefined otherwise. */
export const returnsQuantity = (v) => {
    const text = typeof v === 'number' ? (Number.isFinite(v) ? String(v) : '') : typeof v === 'string' ? v.trim() : '';
    const m = /^(\d{1,9})(?:\.(\d{1,3}))?$/.exec(text);
    return m ? BigInt(m[1]) * 1000n + BigInt((m[2] ?? '').padEnd(3, '0')) : undefined;
};
/** Thousandths as text, without trailing zeros: 8500n is 8.5, 30000n is 30. */
export const returnsFormat = (thousandths) => {
    const whole = thousandths / 1000n, fraction = (thousandths % 1000n).toString().padStart(3, '0').replace(/0+$/, '');
    return whole.toString() + (fraction ? '.' + fraction : '');
};
/** part / total as a whole percent, rounded to the nearest, a half up, by whole numbers; undefined when the total is 0. */
export const returnsPercent = (part, total) => total > 0n ? Number((200n * part + total) / (2n * total)) : undefined;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 products, 3 reasons, 3 dispositions" ("1 product", "1 reason", "1 disposition"). */
export const returnsCaption = (products, reasons, dispositions) => `${plural(products, 'product', 'products')}, ${plural(reasons, 'reason', 'reasons')}, ${plural(dispositions, 'disposition', 'dispositions')}`;
export function computeReturns(reasonsIn, productsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const reasonKeys = new Set(reasonsIn.map(c => c.key)), productKeys = new Set(productsIn.map(o => o.key));
    const notDrawn = [], notProduct = new Set();
    for (const c of reasonsIn) {
        const kind = clean(c.kind);
        if (kind && kind !== RETURNS_REASON_KIND)
            add('SBN-RETURNS-KIND', 'A reason kind must be reason', c.key, true);
    }
    for (const o of productsIn) {
        const kind = clean(o.kind);
        if (kind && kind !== RETURNS_PRODUCT_KIND) {
            add('SBN-RETURNS-KIND', 'A product kind must be product', o.key, true);
            notProduct.add(o.key);
            notDrawn.push(`${clean(o.title) || 'Untitled'}, kind ${kind}: not a product, not counted`);
        }
    }
    // The nesting: a reason inside a reason, an object inside an object (errors, flagged once). The first reason that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-RETURNS-OUTSIDE', message, k, true);
    } };
    for (const c of reasonsIn)
        for (const m of c.members)
            if (reasonKeys.has(m))
                flag(m, 'No reason inside a reason');
    for (const o of productsIn)
        for (const m of o.members ?? [])
            if (reasonKeys.has(m) || productKeys.has(m))
                flag(m, 'No object inside a product');
    const holder = new Map();
    for (const c of reasonsIn)
        for (const m of c.members)
            if (productKeys.has(m) && !holder.has(m))
                holder.set(m, c.key);
    const detail = (o) => [clean(o.title) || 'Untitled', ...[['quantity', o.quantity], ['unit', o.unit], ['disposition', o.disposition], ['assessment', o.assessment], ['recovered', o.recovered], ['recovered unit', o.recovered_unit], ['evidence', o.evidence], ['note', o.note]].filter(([, v]) => !missing(v)).map(([k, v]) => `${k} ${written(v)}`)].join(', ');
    const byKey = new Map(productsIn.map(o => [o.key, o]));
    const counted = [], reasonTitles = [], held = new Map();
    const titles = new Set();
    let reasonNumber = 0, productNumber = 0;
    for (const c of reasonsIn) {
        reasonNumber++;
        const raw = clean(c.title), id = same(raw), title = raw || `Reason ${reasonNumber}`;
        if (!raw)
            add('SBN-RETURNS-REASON', 'This reason has no title', c.key, false, true);
        else if (titles.has(id))
            add('SBN-RETURNS-DUPLICATE', `Two reasons have the same title: ${raw}`, c.key);
        else
            titles.add(id);
        reasonTitles.push(title);
        const mine = [], seen = new Set();
        for (const m of c.members) {
            const o = byKey.get(m);
            if (!o || notProduct.has(m) || holder.get(m) !== c.key)
                continue;
            productNumber++;
            const rawProduct = clean(o.title), ptitle = rawProduct || `Product ${productNumber}`;
            if (!rawProduct)
                add('SBN-RETURNS-PRODUCT', 'This product has no title', o.key, false, true);
            else if (seen.has(same(rawProduct)))
                add('SBN-RETURNS-DUPLICATE', `The product ${rawProduct} is written twice in this reason`, o.key);
            else
                seen.add(same(rawProduct));
            // The quantity and its unit.
            let qty, unit = clean(o.unit);
            if (missing(o.quantity))
                add('SBN-RETURNS-QUANTITY', 'This product has no quantity', o.key, false, true);
            else {
                qty = returnsQuantity(o.quantity);
                if (qty === undefined)
                    add('SBN-RETURNS-QUANTITY', `The quantity must be a number, not negative, with at most 9 digits before and 3 after the point, not ${written(o.quantity)}`, o.key, true);
                else if (qty === 0n)
                    add('SBN-RETURNS-QUANTITY', 'The quantity is 0', o.key);
                if (qty !== undefined && !unit) {
                    add('SBN-RETURNS-QUANTITY', 'This product has a quantity but no unit', o.key, false, true);
                }
            }
            // The disposition.
            let disposition = '';
            if (missing(o.disposition))
                add('SBN-RETURNS-DISPOSITION', 'This product has no disposition', o.key, false, true);
            else {
                const word = same(written(o.disposition));
                if (RETURNS_DISPOSITIONS.includes(word))
                    disposition = word;
                else
                    add('SBN-RETURNS-DISPOSITION', `The disposition must be one of ${RETURNS_DISPOSITIONS.join(', ')}, not ${written(o.disposition)}`, o.key, true);
            }
            // The recovery evidence: a quantity, its unit and the text.
            const hasRecovered = !missing(o.recovered), hasUnit = !missing(o.recovered_unit), hasEvidence = !missing(o.evidence);
            if (hasRecovered && returnsQuantity(o.recovered) === undefined)
                add('SBN-RETURNS-RECOVERY', `The recovered quantity must be a number, not negative, with at most 9 digits before and 3 after the point, not ${written(o.recovered)}`, o.key, true);
            else if (hasRecovered) {
                if (!hasUnit)
                    add('SBN-RETURNS-RECOVERY', 'This recovered quantity has no unit', o.key, false, true);
                if (!hasEvidence)
                    add('SBN-RETURNS-RECOVERY', 'This recovered quantity has no evidence text', o.key, false, true);
            }
            else if (hasUnit)
                add('SBN-RETURNS-RECOVERY', 'A recovered unit is written without a recovered quantity', o.key, false, true);
            const item = { o, title: ptitle, reason: title, qty: qty !== undefined && unit ? qty : undefined, unit, unitKey: same(unit), disposition };
            mine.push(item);
            counted.push(item);
            // Whatever is not read of this product is drawn in the lists: nothing authored is dropped.
        }
        held.set(c.key, mine);
        if (!mine.length)
            add('SBN-RETURNS-EMPTY', 'No product in this reason', c.key);
    }
    for (const o of productsIn)
        if (!holder.has(o.key) && !notProduct.has(o.key)) {
            flag(o.key, 'A product must be inside a reason');
            notDrawn.push(`${detail(o)}: not inside a reason, not counted`);
        }
    if (!reasonsIn.length)
        add('SBN-RETURNS-EMPTY', 'No reason is written');
    // The units, in the order first written (by what is counted), compared ignoring capital letters and extra spaces.
    const units = [];
    for (const p of counted)
        if (p.qty !== undefined && !units.some(u => u.key === p.unitKey))
            units.push({ key: p.unitKey, text: p.unit });
    const group = (title, members, totals) => ({
        title, count: members.length,
        lines: units.filter(u => members.some(p => p.qty !== undefined && p.unitKey === u.key)).map(u => {
            const part = members.reduce((n, p) => p.qty !== undefined && p.unitKey === u.key ? n + p.qty : n, 0n), total = totals.get(u.key) ?? 0n, percent = returnsPercent(part, total);
            return { unit: u.text, quantity: returnsFormat(part), share: percent === undefined ? 'n/a' : `${percent}% of ${returnsFormat(total)} ${u.text}` };
        }),
    });
    const totalsOf = (members) => { const t = new Map(); for (const p of members)
        if (p.qty !== undefined)
            t.set(p.unitKey, (t.get(p.unitKey) ?? 0n) + p.qty); return t; };
    const byReason = reasonsIn.map((c, i) => group(reasonTitles[i], held.get(c.key) ?? [], totalsOf(counted)));
    const withDisposition = counted.filter(p => p.disposition), usedWords = RETURNS_DISPOSITIONS.filter(w => withDisposition.some(p => p.disposition === w));
    const dispositionTotals = totalsOf(withDisposition);
    const byDisposition = usedWords.map(w => group(w, withDisposition.filter(p => p.disposition === w), dispositionTotals));
    // The rows of the table of products, and the lists.
    const quantityText = (p) => { const v = p.o.quantity; if (missing(v))
        return 'not written'; const q = returnsQuantity(v); return q === undefined ? `not read: ${written(v)}` : returnsFormat(q) + (p.unit ? ' ' + p.unit : ', no unit'); };
    const products = counted.map(p => ({ title: p.title, reason: p.reason, quantity: quantityText(p), disposition: p.disposition || (missing(p.o.disposition) ? 'not written' : `not read: ${written(p.o.disposition)}`) }));
    const assessments = [], recoveries = [], notes = [];
    for (const [i, c] of reasonsIn.entries()) {
        const note = clean(c.note);
        if (note)
            notes.push(`${reasonTitles[i]}: ${note}`);
        for (const p of held.get(c.key) ?? []) {
            const a = clean(p.o.assessment);
            if (a)
                assessments.push(`${p.title}: ${a}`);
            const parts = [], rq = returnsQuantity(p.o.recovered), unit = clean(p.o.recovered_unit);
            if (!missing(p.o.recovered))
                parts.push(rq === undefined ? `recovered not read: ${written(p.o.recovered)}${unit ? ' ' + unit : ''}` : `${returnsFormat(rq)}${unit ? ' ' + unit : ''} recovered`);
            else if (unit)
                parts.push(`recovered unit ${unit}, no quantity`);
            const e = clean(p.o.evidence);
            if (e)
                parts.push(`Evidence: ${e}`);
            if (parts.length)
                recoveries.push(`${p.title}: ${parts.join('. ')}`);
            const n = clean(p.o.note);
            if (n)
                notes.push(`${p.title}: ${n}`);
        }
    }
    const withEvidence = counted.filter(p => clean(p.o.evidence)).length, assessed = counted.filter(p => clean(p.o.assessment)).length;
    return { products, byReason, byDisposition, reasons: reasonsIn.length, productCount: counted.length, dispositions: usedWords.length, assessed, withEvidence, assessments, recoveries, notes, notDrawn, issues };
}
//# sourceMappingURL=circular-returns.js.map