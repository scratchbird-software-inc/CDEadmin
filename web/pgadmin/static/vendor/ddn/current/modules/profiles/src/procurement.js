/**
 * procurement.flow@1 (catalogue C152): the lists, the evaluation matrix, the weighted scores and the checks of one procurement flow, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: needs, sourcing plans, alternatives and criteria (objects with x_procurement kind need, plan, alternative or criterion), supplier handoffs (containers) and the orders
 * written inside a handoff (objects with kind order, a status word and an as-of date). The record states what was written. The only derived values are the weighted score of each alternative
 * (the sum of weight x score divided by the sum of the weights, rounded to two decimals, a half rounded up, by whole-number arithmetic), the total of the weights and the caption "n needs, a alternatives, c criteria, o orders".
 * It never names a winner, never ranks, never places an order and never compares a date with today. The rules are in standard/codex/PROCUREMENT-FLOW-RULES.md.
 */
export const PROC_HANDOFF_KIND = 'handoff', PROC_OBJECT_KINDS = ['need', 'plan', 'alternative', 'criterion', 'order'];
export const PROC_STATUSES = ['planned', 'requested', 'ordered', 'shipped', 'received', 'closed', 'cancelled'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
const written = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v : String(v);
const missing = (v) => v === undefined || v === null || (typeof v === 'string' && v.trim() === '');
/** A number written with at most four digits before the point and two after, 0 to 1000, as whole hundredths; undefined when it does not read. */
export const procHundredths = (v) => {
    const s = typeof v === 'number' ? String(v) : typeof v === 'string' ? v.trim() : '';
    const m = /^(\d{1,4})(?:\.(\d{1,2}))?$/.exec(s);
    if (!m)
        return undefined;
    const h = Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0'));
    return h <= 100000 ? h : undefined;
};
/** Hundredths as text with the trailing zeros left off (350 is 3.5, 300 is 3, 25 is 0.25). */
export const procNumber = (h) => { const whole = Math.floor(h / 100), frac = h % 100; return frac === 0 ? String(whole) : `${whole}.${String(frac).padStart(2, '0').replace(/0$/, '')}`; };
/** The weighted score in hundredths: floor((2 N + D) / (2 D)) with N the sum of weight x score (in ten-thousandths) and D the sum of the weights (in hundredths); undefined when D is 0. */
export const procWeighted = (weights, scores) => {
    const d = weights.reduce((a, b) => a + b, 0), n = weights.reduce((a, w, i) => a + w * scores[i], 0);
    return d > 0 ? Math.floor((2 * n + d) / (2 * d)) : undefined;
};
export const procFixed = (h) => `${Math.floor(h / 100)}.${String(h % 100).padStart(2, '0')}`;
/** A calendar date written YYYY-MM-DD that exists (leap years included). */
export const procDate = (v) => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(typeof v === 'string' ? v.trim() : '');
    if (!m)
        return false;
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]), leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
    return mo >= 1 && mo <= 12 && d >= 1 && d <= [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo - 1];
};
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "2 needs, 3 alternatives, 4 criteria, 3 orders" ("1 need", "1 alternative", "1 criterion", "1 order"). */
export const procCaption = (needs, alternatives, criteria, orders) => `${plural(needs, 'need', 'needs')}, ${plural(alternatives, 'alternative', 'alternatives')}, ${plural(criteria, 'criterion', 'criteria')}, ${plural(orders, 'order', 'orders')}`;
export function computeProcurement(handoffsIn, objectsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], notes = [];
    const handoffKeys = new Set(handoffsIn.map(h => h.key)), objectKeys = new Set(objectsIn.map(o => o.key)), byKey = new Map(objectsIn.map(o => [o.key, o]));
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-PROCUREMENT-OUTSIDE', message, k, true);
    } };
    for (const h of handoffsIn) {
        const kind = clean(h.kind);
        if (kind && kind !== PROC_HANDOFF_KIND) {
            add('SBN-PROCUREMENT-KIND', 'A handoff kind must be handoff', h.key, true);
            notDrawn.push(`${clean(h.title) || '(no title)'}: kind ${kind} is not read`);
        }
    }
    // The nesting: a handoff inside a handoff, an object inside an object (errors, flagged once). The first handoff that lists an object holds it.
    for (const h of handoffsIn)
        for (const m of h.members)
            if (handoffKeys.has(m))
                flag(m, 'No handoff inside a handoff');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (handoffKeys.has(m) || objectKeys.has(m))
                flag(m, 'No object inside an object');
    const holder = new Map();
    for (const h of handoffsIn)
        for (const m of h.members)
            if (objectKeys.has(m) && !holder.has(m))
                holder.set(m, h.key);
    const kindOf = new Map(), label = (o) => clean(o.title) || '(no title)';
    for (const o of objectsIn) {
        const kind = clean(o.kind);
        if (!kind) {
            add('SBN-PROCUREMENT-KIND', 'An element needs a kind: need, plan, alternative, criterion or order', o.key, false, true);
            notDrawn.push(`${label(o)}: no kind written, so it is not read`);
        }
        else if (!PROC_OBJECT_KINDS.includes(kind)) {
            add('SBN-PROCUREMENT-KIND', `The kind ${kind} is not one of need, plan, alternative, criterion, order`, o.key, true);
            notDrawn.push(`${label(o)}: kind ${kind} is not read`);
        }
        else
            kindOf.set(o.key, kind);
    }
    // Where an element stands: an order belongs inside a handoff, the others outside every handoff.
    const drawn = new Set();
    for (const o of objectsIn) {
        const kind = kindOf.get(o.key);
        if (!kind)
            continue;
        const inside = holder.has(o.key);
        if (flagged.has(o.key)) {
            notDrawn.push(`${label(o)}: inside an object, so it is not read`);
            continue;
        }
        if (kind === 'order' && !inside) {
            flag(o.key, 'An order must be inside a handoff');
            notDrawn.push(`${label(o)}: an order outside every handoff is not read`);
            continue;
        }
        if (kind !== 'order' && inside) {
            flag(o.key, `A ${kind} must be outside every handoff`);
            notDrawn.push(`${label(o)}: a ${kind} inside a handoff is not read`);
            continue;
        }
        drawn.add(o.key);
    }
    const ofKind = (kind) => objectsIn.filter(o => drawn.has(o.key) && kindOf.get(o.key) === kind);
    const titles = (kind, list) => {
        const seen = new Set();
        for (const x of list) {
            const t = clean(x.title);
            if (!t) {
                add('SBN-PROCUREMENT-TITLE', `A ${kind} needs a title`, x.key, false, true);
                continue;
            }
            if (seen.has(same(t)))
                add('SBN-PROCUREMENT-DUPLICATE', `Two ${kind === 'criterion' ? 'criteria' : kind + 's'} have the same title: ${t}`, x.key);
            else
                seen.add(same(t));
        }
    };
    const needsIn = ofKind('need'), plansIn = ofKind('plan'), altsIn = ofKind('alternative'), critIn = ofKind('criterion'), ordersIn = ofKind('order');
    titles('need', needsIn);
    titles('plan', plansIn);
    titles('alternative', altsIn);
    titles('criterion', critIn);
    titles('order', ordersIn);
    titles('handoff', handoffsIn);
    const item = (o) => ({ key: o.key, title: clean(o.title), note: clean(o.note) });
    const needs = needsIn.map(item), alternatives = altsIn.map(item);
    const needIds = new Set(needs.map(n => same(n.title)).filter(Boolean)), altIndex = new Map();
    alternatives.forEach((a, i) => { const id = same(a.title); if (id && !altIndex.has(id))
        altIndex.set(id, i); });
    for (const a of alternatives)
        if (/[,=]/.test(a.title))
            add('SBN-PROCUREMENT-SCORE', `The title ${a.title} has a comma or an equals sign, so no score can name it`, a.key, true);
    const plans = plansIn.map(p => {
        const need = clean(p.need);
        if (missing(p.need))
            add('SBN-PROCUREMENT-LINK', 'A sourcing plan needs the need it is for', p.key, false, true);
        else if (!needIds.has(same(need)))
            add('SBN-PROCUREMENT-LINK', `The need ${need} is not written`, p.key, true);
        return { ...item(p), need };
    });
    // The criteria and the scores.
    const criteria = critIn.map(c => {
        const base = item(c);
        let weight, weightText = '';
        if (missing(c.weight))
            add('SBN-PROCUREMENT-WEIGHT', 'A criterion needs a weight', c.key, false, true);
        else {
            weight = procHundredths(c.weight);
            if (weight === undefined) {
                add('SBN-PROCUREMENT-WEIGHT', `The weight must be a number from 0 to 1000 with at most two decimals, not ${written(c.weight)}`, c.key, true);
                weightText = 'not read';
                notDrawn.push(`${base.title || '(no title)'}: weight ${written(c.weight)} is not read`);
            }
            else
                weightText = procNumber(weight);
        }
        const scores = alternatives.map(() => ({ value: undefined, text: '' }));
        const given = new Set();
        if (!missing(c.scores))
            for (const part of written(c.scores).split(',')) {
                const cut = part.indexOf('=');
                if (cut < 0) {
                    add('SBN-PROCUREMENT-SCORE', `The score part ${part.trim()} has no equals sign`, c.key, true);
                    notDrawn.push(`${base.title || '(no title)'}: score part ${part.trim()} is not read`);
                    continue;
                }
                const name = part.slice(0, cut).trim(), raw = part.slice(cut + 1).trim(), i = altIndex.get(same(name));
                if (i === undefined) {
                    add('SBN-PROCUREMENT-SCORE', `No alternative is written with the title ${name}`, c.key, true);
                    notDrawn.push(`${base.title || '(no title)'}: score ${part.trim()}, which is not for an alternative, is not read`);
                    continue;
                }
                if (given.has(i)) {
                    add('SBN-PROCUREMENT-SCORE', `The alternative ${name} is scored twice`, c.key, true);
                    notDrawn.push(`${base.title || '(no title)'}: the second score ${part.trim()} is not read (written twice)`);
                    continue;
                }
                given.add(i);
                const value = procHundredths(raw);
                if (value === undefined) {
                    add('SBN-PROCUREMENT-SCORE', `The score for ${name} must be a number from 0 to 1000 with at most two decimals, not ${raw}`, c.key, true);
                    scores[i] = { value: undefined, text: 'not read' };
                    notDrawn.push(`${base.title || '(no title)'}: score ${raw} for ${name} is not read`);
                }
                else
                    scores[i] = { value, text: procNumber(value) };
            }
        const absent = alternatives.filter((_, i) => !given.has(i));
        if (absent.length && alternatives.length)
            add('SBN-PROCUREMENT-SCORE', `This criterion has no score for ${absent.map(a => a.title || '(no title)').join(', ')}`, c.key, false, true);
        return { ...base, weight, weightText, scores };
    });
    // The weighted score of an alternative needs every criterion to have a weight and a score that read, and a total weight above 0.
    const allWeights = criteria.length > 0 && criteria.every(c => c.weight !== undefined);
    const total = allWeights ? criteria.reduce((a, c) => a + c.weight, 0) : undefined;
    if (total === 0)
        add('SBN-PROCUREMENT-WEIGHT', 'Every weight is 0, so no weighted score can be worked out');
    const weighted = alternatives.map((_, i) => {
        if (!allWeights || !total || criteria.some(c => c.scores[i].value === undefined))
            return 'n/a';
        return procFixed(procWeighted(criteria.map(c => c.weight), criteria.map(c => c.scores[i].value)));
    });
    // The handoffs and their orders.
    const handoffs = handoffsIn.map(h => {
        const alt = clean(h.alternative);
        if (missing(h.alternative))
            add('SBN-PROCUREMENT-LINK', 'A handoff needs the alternative it follows', h.key, false, true);
        else if (!altIndex.has(same(alt)))
            add('SBN-PROCUREMENT-LINK', `The alternative ${alt} is not written`, h.key, true);
        const orders = [];
        for (const m of h.members) {
            const o = byKey.get(m);
            if (!o || holder.get(m) !== h.key || !drawn.has(m))
                continue;
            let status, statusText;
            const st = clean(o.status);
            if (missing(o.status)) {
                add('SBN-PROCUREMENT-STATUS', 'An order needs a status', o.key, false, true);
                statusText = 'status not written';
            }
            else if (PROC_STATUSES.includes(st)) {
                status = st;
                statusText = st;
            }
            else {
                add('SBN-PROCUREMENT-STATUS', `The status ${st} is not one of ${PROC_STATUSES.join(', ')}`, o.key, true);
                statusText = `status not read: ${st}`;
            }
            const date = clean(o.as_of);
            let asOfText;
            if (missing(o.as_of)) {
                add('SBN-PROCUREMENT-ASOF', 'An order needs the date its status is as of', o.key, false, true);
                asOfText = 'date not written';
            }
            else if (procDate(date))
                asOfText = `as of ${date}`;
            else {
                add('SBN-PROCUREMENT-ASOF', `The as-of date must be a real date written YYYY-MM-DD, not ${date}`, o.key, true);
                asOfText = `date not read: ${date}`;
            }
            orders.push({ ...item(o), status, statusText, asOf: procDate(date) ? date : '', asOfText });
        }
        if (!orders.length)
            add('SBN-PROCUREMENT-EMPTY', 'No order in this handoff', h.key);
        return { ...item(h), alternative: alt, orders };
    });
    if (!handoffsIn.length && !objectsIn.length)
        add('SBN-PROCUREMENT-EMPTY', 'Nothing is written');
    else if (criteria.length && !alternatives.length)
        add('SBN-PROCUREMENT-EMPTY', 'Criteria are written but no alternative to score');
    else if (alternatives.length && !criteria.length)
        add('SBN-PROCUREMENT-EMPTY', 'Alternatives are written but no criterion to score them by');
    const noteOf = (kind, o) => { if (o.note)
        notes.push(`${kind} ${o.title || '(no title)'}: ${o.note}`); };
    needs.forEach(o => noteOf('Need', o));
    plans.forEach(o => noteOf('Plan', o));
    alternatives.forEach(o => noteOf('Alternative', o));
    criteria.forEach(o => noteOf('Criterion', o));
    handoffs.forEach(h => { noteOf('Handoff', h); h.orders.forEach(o => noteOf('Order', o)); });
    const orderCount = handoffs.reduce((a, h) => a + h.orders.length, 0);
    return { needs, plans, alternatives, criteria, handoffs, totalWeight: total === undefined ? '' : procNumber(total), weighted, notDrawn, notes, orderCount, issues };
}
//# sourceMappingURL=procurement.js.map