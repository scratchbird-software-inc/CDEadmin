/**
 * stakeholder.map@1 (catalogue C122): the stakeholders, their places on the grid, the relationships and the checks of one stakeholder map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: stakeholders (objects with x_stakeholder role, concerns, x, y and note) and relationships (assoc connectors with x_stakeholder type, direction and note), and four view
 * options (x_axis, y_axis, scale_min, scale_max). The numbers x and y are the AUTHOR'S assessment on the two dimensions the view names; they are never measured, inferred or treated as facts. The only derived values are
 * the counts, the place of each stakeholder on the grid (a linear mapping of the written number) and the number of relationships each stakeholder is an end of. No attitude is inferred and no quadrant is judged.
 * The rules, the order of the lists and the bounds are in standard/codex/STAKEHOLDER-MAP-RULES.md.
 */
export const STAKEHOLDER_KIND = 'stakeholder', STAKEHOLDER_RELATION_KIND = 'relation';
/** The default dimensions and scale, used when an option is not written (or not read). */
export const STAKEHOLDER_DEFAULTS = { x_axis: 'interest', y_axis: 'influence', scale_min: 1, scale_max: 5 };
/** At most this many relationships between the same two stakeholders are drawn as lines; the others are in the table only. The scale has at most this many steps. */
export const STAKEHOLDER_MAX_LINES = 3, STAKEHOLDER_MAX_STEPS = 10;
const clean = (v) => typeof v === 'string' ? v.trim() : typeof v === 'number' && Number.isFinite(v) ? String(v) : '';
const same = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const written = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
/** A value as whole hundredths: a number or a text of an optional minus sign, at most 6 digits, and at most 2 digits after the point; undefined otherwise. */
export const stakeholderValue = (v) => {
    const text = typeof v === 'number' ? (Number.isFinite(v) ? String(v) : '') : typeof v === 'string' ? v.trim() : '';
    const m = /^(-?)(\d{1,6})(?:\.(\d{1,2}))?$/.exec(text);
    if (!m)
        return undefined;
    const h = Number(m[2]) * 100 + Number((m[3] ?? '').padEnd(2, '0'));
    return m[1] ? -h : h;
};
/** Hundredths as text, without trailing zeros: 250 is 2.5, 400 is 4, -50 is -0.5. */
export const stakeholderFormat = (h) => {
    const sign = h < 0 ? '-' : '', a = Math.abs(h), whole = Math.floor(a / 100), fraction = String(a % 100).padStart(2, '0').replace(/0+$/, '');
    return sign + whole + (fraction ? '.' + fraction : '');
};
/** A whole number of the scale: a number or a text of an optional minus sign and at most 4 digits; undefined otherwise. */
export const stakeholderWhole = (v) => {
    const text = typeof v === 'number' ? (Number.isFinite(v) ? String(v) : '') : typeof v === 'string' ? v.trim() : '';
    return /^-?\d{1,4}$/.test(text) ? Number(text) : undefined;
};
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 stakeholders, 6 relationships" ("1 stakeholder", "1 relationship"). */
export const stakeholderCaption = (stakeholders, relations) => `${plural(stakeholders, 'stakeholder', 'stakeholders')}, ${plural(relations, 'relationship', 'relationships')}`;
export function computeStakeholders(stakeholdersIn, relationsIn, options) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [];
    // The view options: the two dimensions and the scale.
    const xName = clean(options.x_axis) || STAKEHOLDER_DEFAULTS.x_axis, yName = clean(options.y_axis) || STAKEHOLDER_DEFAULTS.y_axis;
    if (same(xName) === same(yName))
        add('SBN-STAKEHOLDER-AXIS', `The two dimensions have the same name, ${xName}`);
    let min = STAKEHOLDER_DEFAULTS.scale_min, max = STAKEHOLDER_DEFAULTS.scale_max;
    const rawMin = written(options.scale_min), rawMax = written(options.scale_max);
    const gotMin = rawMin === '' ? min : stakeholderWhole(options.scale_min), gotMax = rawMax === '' ? max : stakeholderWhole(options.scale_max);
    if (gotMin === undefined)
        add('SBN-STAKEHOLDER-SCALE', `scale_min must be a whole number of at most 4 digits, not ${rawMin}: the scale ${min} to ${max} is used`, undefined, true);
    else if (gotMax === undefined)
        add('SBN-STAKEHOLDER-SCALE', `scale_max must be a whole number of at most 4 digits, not ${rawMax}: the scale ${min} to ${max} is used`, undefined, true);
    else if (gotMin >= gotMax)
        add('SBN-STAKEHOLDER-SCALE', `scale_min ${gotMin} must be less than scale_max ${gotMax}: the scale ${min} to ${max} is used`, undefined, true);
    else if (gotMax - gotMin > STAKEHOLDER_MAX_STEPS)
        add('SBN-STAKEHOLDER-SCALE', `The scale ${gotMin} to ${gotMax} has more than ${STAKEHOLDER_MAX_STEPS} steps: the scale ${min} to ${max} is used`, undefined, true);
    else {
        min = gotMin;
        max = gotMax;
    }
    // The stakeholders: the kind, the nesting, the title, the values.
    const keys = new Set(stakeholdersIn.map(s => s.key)), counted = [];
    for (const s of stakeholdersIn) {
        const kind = clean(s.kind);
        if (kind && kind !== STAKEHOLDER_KIND) {
            add('SBN-STAKEHOLDER-KIND', 'A stakeholder kind must be stakeholder', s.key, true);
            notDrawn.push(`${clean(s.title) || 'Untitled'}, kind ${kind}: not a stakeholder, not counted`);
        }
        else
            counted.push(s);
    }
    const flagged = new Set();
    for (const s of stakeholdersIn)
        for (const m of s.members ?? [])
            if (keys.has(m) && !flagged.has(m)) {
                flagged.add(m);
                add('SBN-STAKEHOLDER-OUTSIDE', 'No stakeholder inside a stakeholder', m, true);
            }
    const index = new Map(counted.map((s, i) => [s.key, i])), titles = new Set();
    const read = (s, name, v) => {
        if (written(v) === '') {
            add('SBN-STAKEHOLDER-VALUE', `This stakeholder has no value for ${name}`, s.key, false, true);
            return { h: undefined, text: 'not written' };
        }
        const h = stakeholderValue(v);
        if (h === undefined) {
            add('SBN-STAKEHOLDER-VALUE', `The value for ${name} must be a number with at most 2 decimals, not ${written(v)}`, s.key, true);
            return { h: undefined, text: `not read: ${written(v)}` };
        }
        if (h < min * 100 || h > max * 100) {
            add('SBN-STAKEHOLDER-VALUE', `The value ${stakeholderFormat(h)} for ${name} is outside the scale ${min} to ${max}`, s.key, true);
            return { h: undefined, text: `${stakeholderFormat(h)} (outside the scale)` };
        }
        return { h, text: stakeholderFormat(h) };
    };
    const base = counted.map((s, i) => {
        const raw = clean(s.title), title = raw || `Stakeholder ${i + 1}`;
        if (!raw)
            add('SBN-STAKEHOLDER-NAME', 'This stakeholder has no title', s.key, false, true);
        else if (titles.has(same(raw)))
            add('SBN-STAKEHOLDER-DUPLICATE', `Two stakeholders have the same title: ${raw}`, s.key);
        else
            titles.add(same(raw));
        const x = read(s, xName, s.x), y = read(s, yName, s.y);
        return { s, number: i + 1, title, role: clean(s.role), concerns: clean(s.concerns), note: clean(s.note), x: x.h !== undefined && y.h !== undefined ? x.h : undefined, y: x.h !== undefined && y.h !== undefined ? y.h : undefined, xText: x.text, yText: y.text };
    });
    // The relationships: the kind, the ends, the type, the direction, repeats and the limit of lines for one pair.
    const name = (i) => base[i].title;
    const valid = [];
    const seen = new Set();
    for (const r of relationsIn) {
        const kind = clean(r.kind), type = clean(r.type), note = clean(r.note);
        if (kind && kind !== STAKEHOLDER_RELATION_KIND) {
            add('SBN-STAKEHOLDER-KIND', 'A relationship kind must be relation', r.key, true);
            notDrawn.push(`Relationship of kind ${kind}${type ? ', type ' + type : ''}: not a relationship, not counted${note ? ': ' + note : ''}`);
            continue;
        }
        const a = index.get(r.from), b = index.get(r.to);
        if (a === undefined || b === undefined) {
            add('SBN-STAKEHOLDER-RELATION', 'Both ends of a relationship must be stakeholders: it is not drawn', r.key, true);
            notDrawn.push(`Relationship not drawn, an end is not a stakeholder${type ? ', type ' + type : ''}${note ? ': ' + note : ''}`);
            continue;
        }
        if (a === b) {
            add('SBN-STAKEHOLDER-RELATION', 'A relationship must join two different stakeholders: it is not drawn', r.key, true);
            notDrawn.push(`Relationship not drawn, both ends are ${name(a)}${type ? ', type ' + type : ''}${note ? ': ' + note : ''}`);
            continue;
        }
        const word = same(written(r.direction));
        let directed = false;
        if (word === 'directed')
            directed = true;
        else if (word !== '' && word !== 'undirected')
            add('SBN-STAKEHOLDER-DIRECTION', `The direction must be directed or undirected, not ${written(r.direction)}: it is drawn as undirected`, r.key, true);
        if (!type)
            add('SBN-STAKEHOLDER-TYPE', 'This relationship has no type', r.key, false, true);
        const id = (directed ? a + '>' + b : Math.min(a, b) + '-' + Math.max(a, b)) + '|' + (directed ? 'd' : 'u') + '|' + same(type);
        if (type && seen.has(id))
            add('SBN-STAKEHOLDER-DUPLICATE', `The same relationship is written twice: ${name(a)} and ${name(b)}, ${type}`, r.key);
        else
            seen.add(id);
        valid.push({ r, a, b, type, directed });
    }
    // The lines: the first three relationships of a pair are drawn, in the order written.
    const slots = [], pairSize = new Map();
    for (const v of valid) {
        const id = Math.min(v.a, v.b) + '-' + Math.max(v.a, v.b);
        pairSize.set(id, (pairSize.get(id) ?? 0) + 1);
    }
    const taken = new Map();
    for (const v of valid) {
        const id = Math.min(v.a, v.b) + '-' + Math.max(v.a, v.b), j = taken.get(id) ?? 0, total = Math.min(pairSize.get(id), STAKEHOLDER_MAX_LINES);
        taken.set(id, j + 1);
        if (j >= STAKEHOLDER_MAX_LINES) {
            add('SBN-STAKEHOLDER-LIMIT', `More than ${STAKEHOLDER_MAX_LINES} relationships join ${name(Math.min(v.a, v.b))} and ${name(Math.max(v.a, v.b))}: this one is in the table and is not drawn as a line`, v.r.key);
            slots.push([-1, -1]);
        }
        else
            slots.push([j, total]);
    }
    const degree = new Array(base.length).fill(0);
    for (const v of valid) {
        degree[v.a]++;
        degree[v.b]++;
    }
    // Places on the grid: stakeholders with the same two values share one place and stand side by side.
    const where = new Map();
    base.forEach((b, i) => { if (b.x !== undefined && b.y !== undefined) {
        const id = b.x + ',' + b.y;
        where.set(id, [...(where.get(id) ?? []), i]);
    } });
    const stakeholders = base.map((b, i) => {
        const group = b.x !== undefined && b.y !== undefined ? where.get(b.x + ',' + b.y) : [];
        return { key: b.s.key, number: b.number, title: b.title, role: b.role, concerns: b.concerns, note: b.note, x: b.x, y: b.y, xText: b.xText, yText: b.yText, links: degree[i], slot: Math.max(0, group.indexOf(i)), sharing: group.length };
    });
    const relations = valid.map((v, k) => ({ key: v.r.key, number: k + 1, from: v.a, to: v.b, type: v.type, directed: v.directed, note: clean(v.r.note), slot: slots[k][0], lines: slots[k][1] }));
    if (!stakeholdersIn.length)
        add('SBN-STAKEHOLDER-EMPTY', 'No stakeholder is written');
    const concerns = stakeholders.filter(s => s.concerns).map(s => `${s.number}. ${s.title}: ${s.concerns}`);
    const notes = [];
    for (const s of stakeholders)
        if (s.note)
            notes.push(`${s.number}. ${s.title}: ${s.note}`);
    for (const r of relations)
        if (r.note)
            notes.push(`R${r.number}: ${r.note}`);
    return { xName, yName, min, max, stakeholders, relations, concerns, notes, notDrawn, issues };
}
//# sourceMappingURL=stakeholder.js.map