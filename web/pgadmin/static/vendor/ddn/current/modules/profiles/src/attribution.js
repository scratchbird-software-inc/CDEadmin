/**
 * attribution.record@1 (catalogue C160): the shares, the credit table and the checks of one multi-touch attribution record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: journeys (containers with x_attribution value and note), touchpoints (objects written inside a journey with channel, day and note) and the view options
 * attribution_models, position_first, position_last, decay_half_life and value_unit. A record states what was written and does only the allocation arithmetic: per journey and listed model the share of each touch
 * (first, last, linear, position, decay), the credit of a touch (its share times the value of the journey), the credit of each channel (the sum over all journeys) with its percent of the column total and the caption
 * "j journeys, t touches, m models". Nothing says which model is right, claims that a channel caused a conversion or defines a tracking method. The rules are in standard/codex/ATTRIBUTION-RULES.md.
 */
export const ATTRIBUTION_MODELS = ['first', 'last', 'linear', 'position', 'decay'];
export const ATTRIBUTION_JOURNEY_KIND = 'journey', ATTRIBUTION_TOUCH_KIND = 'touch';
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const same = (t) => t.toLowerCase().replace(/\s+/g, ' ');
/** A number that is not negative from a number or a text of digits with an optional decimal part; undefined otherwise. */
const num = (v) => typeof v === 'number' ? (Number.isFinite(v) && v >= 0 ? v : undefined) : typeof v === 'string' && /^\d+(\.\d+)?$/.test(v.trim()) ? Number(v.trim()) : undefined;
/** A number rounded to two decimals, a half rounded up, written without trailing zeros. */
export const attributionNumber = (n) => String(Math.floor(n * 100 + .5 + 1e-9) / 100);
/** The percent of a column total rounded to the nearest whole percent, a half rounded up; undefined when the total is 0. */
export const attributionPercent = (credit, total) => total > 0 ? Math.floor(100 * credit / total + .5 + 1e-9) : undefined;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 journeys, 12 touches, 3 models" ("1 journey", "1 touch", "1 model"). */
export const attributionCaption = (j, t, m) => `${plural(j, 'journey', 'journeys')}, ${plural(t, 'touch', 'touches')}, ${plural(m, 'model', 'models')}`;
/** The shares of the touches of one journey under one model (they add up to 1); undefined when a decay weight cannot be worked out. */
export function attributionShares(model, touches, first = 0, last = 0, halfLife = 1) {
    const n = touches.length, at = (f) => touches.map((_, i) => f(i));
    if (model === 'first')
        return at(i => i === 0 ? 1 : 0);
    if (model === 'last')
        return at(i => i === n - 1 ? 1 : 0);
    if (model === 'linear')
        return at(() => 1 / n);
    if (model === 'position')
        return n === 1 ? [1] : n === 2 ? (first + last > 0 ? [first / (first + last), last / (first + last)] : [.5, .5]) : at(i => (i === 0 ? first : i === n - 1 ? last : (100 - first - last) / (n - 2)) / 100);
    if (touches.some(t => t.day === undefined))
        return undefined;
    const w = touches.map(t => Math.pow(2, -t.day / halfLife)), sum = w.reduce((a, b) => a + b, 0);
    return w.map(v => v / sum);
}
export function computeAttribution(journeysIn, touchesIn, options = {}) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], missing = (v) => text(v) === '';
    const journeyKeys = new Set(journeysIn.map(j => j.key)), touchKeys = new Set(touchesIn.map(o => o.key)), byKey = new Map(touchesIn.map(o => [o.key, o]));
    for (const j of journeysIn) {
        const kind = text(j.kind);
        if (kind && kind !== ATTRIBUTION_JOURNEY_KIND)
            add('SBN-ATTRIBUTION-KIND', 'A journey kind must be journey', j.key, true);
    }
    const notTouch = new Set();
    for (const o of touchesIn) {
        const kind = text(o.kind);
        if (kind && kind !== ATTRIBUTION_TOUCH_KIND) {
            add('SBN-ATTRIBUTION-KIND', 'A touch kind must be touch', o.key, true);
            notTouch.add(o.key);
            notDrawn.push(`${text(o.title) || 'Untitled'} (kind written: ${kind})`);
        }
    }
    // The nesting: a journey inside a journey, an object inside an object (errors, flagged once). The first journey that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-ATTRIBUTION-OUTSIDE', message, k, true);
    } };
    for (const j of journeysIn)
        for (const m of j.members)
            if (journeyKeys.has(m))
                flag(m, 'No journey inside a journey');
    for (const o of touchesIn)
        for (const m of o.members ?? [])
            if (journeyKeys.has(m) || touchKeys.has(m))
                flag(m, 'No object inside a touch');
    const holder = new Map();
    for (const j of journeysIn)
        for (const m of j.members)
            if (touchKeys.has(m) && !holder.has(m))
                holder.set(m, j.key);
    // The options.
    const words = text(options.models).split(',').map(w => w.trim()).filter(Boolean), models = [];
    if (!words.length)
        add('SBN-ATTRIBUTION-MODELS', 'No attribution model is written', undefined, false, true);
    for (const w of words) {
        if (!ATTRIBUTION_MODELS.includes(w)) {
            add('SBN-ATTRIBUTION-MODELS', `Unknown model word: ${w}`, undefined, true);
            notDrawn.push(`Model not read: ${w}`);
        }
        else if (models.includes(w)) {
            add('SBN-ATTRIBUTION-MODELS', `The model ${w} is listed twice`, undefined, true);
            notDrawn.push(`Model listed twice: ${w}`);
        }
        else
            models.push(w);
    }
    // A written value that is not read is an error; a missing one is only incomplete when the model needs it.
    const read = (v, ok, code, message) => { if (missing(v))
        return undefined; const n = num(v); if (n === undefined || !ok(n)) {
        add(code, message + `, not ${text(v)}`, undefined, true);
        return undefined;
    } return n; };
    const f = read(options.first, n => n <= 100, 'SBN-ATTRIBUTION-WEIGHTS', 'position_first must be a number from 0 to 100'), l = read(options.last, n => n <= 100, 'SBN-ATTRIBUTION-WEIGHTS', 'position_last must be a number from 0 to 100');
    const weights = f !== undefined && l !== undefined && f + l <= 100;
    if (f !== undefined && l !== undefined && f + l > 100)
        add('SBN-ATTRIBUTION-WEIGHTS', 'position_first and position_last together must be at most 100', undefined, true);
    if (models.includes('position') && (missing(options.first) || missing(options.last)))
        add('SBN-ATTRIBUTION-WEIGHTS', 'position needs position_first and position_last', undefined, false, true);
    const h = read(options.halfLife, n => n > 0, 'SBN-ATTRIBUTION-HALFLIFE', 'decay_half_life must be a number above 0');
    if (models.includes('decay') && missing(options.halfLife))
        add('SBN-ATTRIBUTION-HALFLIFE', 'decay needs decay_half_life', undefined, false, true);
    // The journeys and their touches in the order written.
    const titles = new Set(), channels = [], firstTouch = new Map();
    const journeys = journeysIn.map(j => {
        const title = text(j.title), id = same(title);
        if (id) {
            if (titles.has(id))
                add('SBN-ATTRIBUTION-DUPLICATE', `Two journeys have the same title: ${title}`, j.key);
            else
                titles.add(id);
        }
        const value = missing(j.value) ? 1 : num(j.value);
        if (value === undefined)
            add('SBN-ATTRIBUTION-VALUE', `The value must be a number that is not negative, not ${text(j.value)}`, j.key, true);
        const touches = [];
        for (const m of j.members) {
            const o = byKey.get(m);
            if (!o || notTouch.has(m) || holder.get(m) !== j.key)
                continue;
            const channel = text(o.channel), day = missing(o.day) ? undefined : num(o.day);
            if (!channel)
                add('SBN-ATTRIBUTION-CHANNEL', 'This touch has no channel', o.key, false, true);
            if (!missing(o.day) && day === undefined)
                add('SBN-ATTRIBUTION-DAY', `The day must be a number that is not negative, not ${text(o.day)}`, o.key, true);
            else if (missing(o.day) && models.includes('decay'))
                add('SBN-ATTRIBUTION-DAY', 'decay needs a day on every touch', o.key, false, true);
            if (!channels.includes(channel)) {
                channels.push(channel);
                firstTouch.set(channel, o.key);
            }
            touches.push({ key: o.key, channel, day, dayWritten: missing(o.day) ? '' : text(o.day), note: text(o.note) });
        }
        if (!touches.length)
            add('SBN-ATTRIBUTION-EMPTY', 'No touch in this journey', j.key);
        return { key: j.key, title, note: text(j.note), badKind: text(j.kind) !== '' && text(j.kind) !== ATTRIBUTION_JOURNEY_KIND ? text(j.kind) : '', value, isDefault: missing(j.value), valueWritten: value === undefined ? text(j.value) : '', touches };
    });
    for (const o of touchesIn)
        if (!holder.has(o.key) && !notTouch.has(o.key)) {
            flag(o.key, 'A touch must be inside a journey');
            notDrawn.push(`Outside every journey: ${[text(o.title), 'channel ' + text(o.channel)].filter(Boolean).join(', ')}`);
        }
    if (!journeysIn.length)
        add('SBN-ATTRIBUTION-EMPTY', 'No journey is written');
    // Channels that differ only by capital letters.
    const folded = new Map();
    for (const c of channels)
        if (c)
            folded.set(c.toLowerCase(), [...(folded.get(c.toLowerCase()) ?? []), c]);
    for (const list of folded.values())
        if (list.length > 1)
            add('SBN-ATTRIBUTION-CHANNEL', `Channel names differ only by capital letters: ${list.join(', ')}`, firstTouch.get(list[1]));
    if (!models.length)
        notDrawn.push('No attribution model is written: no credit is drawn');
    // The columns, one for each listed model that can be worked out; a journey that cannot be worked out is left out of that column and written under the table.
    const columns = [], rules = { first: 'first: all credit to the first touch', last: 'last: all credit to the last touch', linear: 'linear: equal shares', position: `position: first ${f}%, last ${l}%, the rest shared equally`, decay: `decay: credit halves for every ${h} days before the conversion` };
    for (const model of models) {
        if (model === 'position' && !weights) {
            notDrawn.push('Model left out: position (its weights are missing or not read)');
            continue;
        }
        if (model === 'decay' && h === undefined) {
            notDrawn.push('Model left out: decay (its half-life is missing or not read)');
            continue;
        }
        const credit = channels.map(() => 0);
        let total = 0, counted = 0;
        for (const j of journeys) {
            if (j.value === undefined || !j.touches.length)
                continue;
            const s = attributionShares(model, j.touches, f, l, h);
            if (!s) {
                notDrawn.push(`Left out of ${model}: ${j.title || 'Untitled'} (a day is missing or not read)`);
                continue;
            }
            s.forEach((v, i) => { credit[channels.indexOf(j.touches[i].channel)] += v * j.value; });
            total += j.value;
            counted++;
        }
        columns.push({ model, rule: rules[model], credit, total, counted });
    }
    return { journeys, touches: journeys.reduce((a, j) => a + j.touches.length, 0), models, channels, columns, notDrawn, issues };
}
//# sourceMappingURL=attribution.js.map