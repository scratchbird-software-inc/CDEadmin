export const WARDLEY_MAX_NEEDS = 12, WARDLEY_MAX_COMPONENTS = 60;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** A number from 0 to 1 with at most three decimals, as whole thousandths; undefined when it does not read (a number or a text, no sign, no exponent). */
export function wardleyThousandths(v) {
    const s = typeof v === 'number' ? String(v) : typeof v === 'string' ? v.trim() : '';
    const m = /^([01])(?:\.(\d{1,3}))?$/.exec(s);
    if (!m)
        return undefined;
    const t = Number(m[1]) * 1000 + Number((m[2] ?? '').padEnd(3, '0'));
    return t <= 1000 ? t : undefined;
}
/** Thousandths as drawn, with the trailing zeros left off: 1000 is 1, 500 is 0.5, 250 is 0.25, 0 is 0. */
export const wardleyNumber = (t) => t >= 1000 ? '1' : t <= 0 ? '0' : '0.' + String(t).padStart(3, '0').replace(/0+$/, '');
/** The height of the component at level k of L levels (1 is the level under the needs): 1 - k / (L + 1) in thousandths, a half rounded up, by whole-number arithmetic. */
export const wardleyDepthHeight = (k, levels) => Math.floor((2000 * (levels + 1 - k) + (levels + 1)) / (2 * (levels + 1)));
export const wardleyCaption = (needs, components, dependencies, movements) => `${plural(needs, 'need', 'needs')}, ${plural(components, 'component', 'components')}, ${plural(dependencies, 'dependency', 'dependencies')}, ${plural(movements, 'movement', 'movements')}`;
export function computeWardley(objectsIn, linksIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], keys = new Set(objectsIn.map(o => o.key));
    const name = (t) => t || '(no title)';
    const drafts = [], dropped = new Set(), flagged = new Set(), titleOf = new Map();
    let nNeeds = 0, nComps = 0, limitSaid = { need: false, component: false };
    for (const o of objectsIn) {
        const kind = text(o.kind);
        titleOf.set(o.key, name(o.title));
        for (const m of o.members ?? [])
            if (keys.has(m) && !flagged.has(m)) {
                flagged.add(m);
                add('SBN-WARDLEY-OUTSIDE', 'No object inside an object', m, true);
            }
        if (!kind) {
            add('SBN-WARDLEY-KIND', 'An object needs a kind, need or component: it is not read', o.key, false, true);
            notDrawn.push(`${name(o.title)}: no kind written, so it is not read`);
            continue;
        }
        if (kind !== 'need' && kind !== 'component') {
            add('SBN-WARDLEY-KIND', `The kind ${kind} is not need or component: the object is not read`, o.key, true);
            notDrawn.push(`${name(o.title)}: kind ${kind} is not read`);
            continue;
        }
        if (kind === 'need' ? nNeeds >= WARDLEY_MAX_NEEDS : nComps >= WARDLEY_MAX_COMPONENTS) {
            dropped.add(o.key);
            if (!limitSaid[kind]) {
                limitSaid = { ...limitSaid, [kind]: true };
                add('SBN-WARDLEY-LIMIT', kind === 'need' ? `More than ${WARDLEY_MAX_NEEDS} needs: the others are not drawn` : `More than ${WARDLEY_MAX_COMPONENTS} components: the others are not drawn`, o.key);
            }
            notDrawn.push(`${name(o.title)}: over the limit of ${kind === 'need' ? WARDLEY_MAX_NEEDS + ' needs' : WARDLEY_MAX_COMPONENTS + ' components'}, so it is not read`);
            continue;
        }
        if (kind === 'need')
            nNeeds++;
        else
            nComps++;
        if (!o.title)
            add('SBN-WARDLEY-TITLE', 'A need or component has no title', o.key, false, true);
        const raw = text(o.evolution);
        let evolution, evolutionText = 'not written';
        if (raw) {
            evolution = wardleyThousandths(o.evolution);
            if (evolution === undefined) {
                evolutionText = `not read: ${raw}`;
                add('SBN-WARDLEY-VALUE', `The evolution ${raw} is not a number from 0 to 1 with at most three decimals: it has no place on the map`, o.key, true);
                notDrawn.push(`${name(o.title)}: evolution ${raw} is not read, so it has no place on the map`);
            }
            else
                evolutionText = wardleyNumber(evolution);
        }
        else {
            add('SBN-WARDLEY-VALUE', 'No evolution is written: it has no place on the map', o.key, false, true);
            notDrawn.push(`${name(o.title)}: no evolution written, so it has no place on the map`);
        }
        const vraw = text(o.visibility);
        let written;
        if (vraw) {
            if (kind === 'need')
                add('SBN-WARDLEY-VALUE', 'A need stands at the top: its visibility is not used', o.key);
            else {
                written = wardleyThousandths(o.visibility);
                if (written === undefined) {
                    add('SBN-WARDLEY-VALUE', `The visibility ${vraw} is not a number from 0 to 1 with at most three decimals: the height is worked out from the dependencies`, o.key, true);
                    notDrawn.push(`${name(o.title)}: visibility ${vraw} is not read, so its height comes from the dependencies`);
                }
            }
        }
        drafts.push({ key: o.key, kind, title: o.title, note: text(o.note), evolution, evolutionText, written });
    }
    const seenTitle = new Map();
    drafts.forEach(d => { const f = fold(d.title); if (!f)
        return; if (seenTitle.has(f))
        add('SBN-WARDLEY-TITLE', `Two elements are called ${d.title}: a line of the lists cannot tell them apart`, d.key);
    else
        seenTitle.set(f, 1); });
    const needsD = drafts.filter(d => d.kind === 'need'), compsD = drafts.filter(d => d.kind === 'component'), order = [...needsD, ...compsD], index = new Map(order.map((d, i) => [d.key, i]));
    const deps = [], moves = [], used = new Map(), seenDep = new Set(), movedOnce = new Set();
    const reaches = (a, b) => { const seen = new Set([a]), stack = [a]; while (stack.length) {
        const u = stack.pop();
        if (u === b)
            return true;
        for (const w of used.get(u) ?? [])
            if (!seen.has(w)) {
                seen.add(w);
                stack.push(w);
            }
    } return false; };
    const touched = new Set(), notes = [];
    const nm = (k) => titleOf.get(k) ?? '(not read)';
    for (const l of linksIn) {
        const kind = text(l.kind), a = index.get(l.from), b = index.get(l.to), label = `${nm(l.from)} to ${nm(l.to)}`;
        if (!kind) {
            add('SBN-WARDLEY-KIND', 'A link needs a kind, dependency or movement: it is not read', l.key, false, true);
            notDrawn.push(`Link ${label}: no kind written, so it is not read`);
            continue;
        }
        if (kind !== 'dependency' && kind !== 'movement') {
            add('SBN-WARDLEY-KIND', `The kind ${kind} is not dependency or movement: the link is not read`, l.key, true);
            notDrawn.push(`Link ${label}: kind ${kind} is not read`);
            continue;
        }
        if (dropped.has(l.from) || dropped.has(l.to)) {
            notDrawn.push(`${kind === 'dependency' ? 'Dependency' : 'Movement'} ${label}: an end is over the limit, so it is not read`);
            continue;
        }
        if (kind === 'dependency') {
            if (text(l.target))
                add('SBN-WARDLEY-VALUE', 'A dependency has no target: it is not used', l.key);
            if (a === undefined || b === undefined) {
                add('SBN-WARDLEY-LINK', 'Both ends of a dependency must be a need or a component, and the second end a component: the dependency is not drawn', l.key, true);
                notDrawn.push(`Dependency ${label}: an end is not a need or a component, so it is not drawn`);
                continue;
            }
            if (order[b].kind === 'need') {
                add('SBN-WARDLEY-LINK', 'A dependency cannot end at a need: it is not drawn', l.key, true);
                notDrawn.push(`Dependency ${label}: it ends at a need, so it is not drawn`);
                continue;
            }
            if (a === b) {
                add('SBN-WARDLEY-LINK', 'A component cannot depend on itself: the dependency is not drawn', l.key, true);
                notDrawn.push(`Dependency ${label}: a component cannot depend on itself, so it is not drawn`);
                continue;
            }
            const id = a + '/' + b;
            if (seenDep.has(id)) {
                add('SBN-WARDLEY-LINK', 'The same dependency is written twice; the first one written is drawn and used', l.key);
                notDrawn.push(`Dependency ${label}: written twice, the first is drawn`);
                continue;
            }
            seenDep.add(id);
            touched.add(a);
            touched.add(b);
            const cycle = reaches(b, a);
            if (cycle)
                add('SBN-WARDLEY-CYCLE', 'This dependency closes a loop with the dependencies written before it: it is drawn and not used for the heights', l.key, true);
            else
                used.set(a, [...(used.get(a) ?? []), b]);
            deps.push({ key: l.key, from: a, to: b, cycle, note: text(l.note) });
            if (text(l.note))
                notes.push({ label: `Dependency ${label}`, note: text(l.note) });
        }
        else {
            if (a === undefined || b === undefined || a !== b || order[a].kind !== 'component') {
                add('SBN-WARDLEY-LINK', 'A movement is written from a component to the same component: it is not drawn', l.key, true);
                notDrawn.push(`Movement ${label}: it is not from a component to itself, so it is not drawn`);
                continue;
            }
            const raw = text(l.target);
            if (!raw) {
                add('SBN-WARDLEY-VALUE', 'A movement needs a target evolution: it is not drawn', l.key, false, true);
                notDrawn.push(`Movement of ${label.split(' to ')[0]}: no target written, so it is not drawn`);
                continue;
            }
            const t = wardleyThousandths(l.target);
            if (t === undefined) {
                add('SBN-WARDLEY-VALUE', `The target ${raw} is not a number from 0 to 1 with at most three decimals: the movement is not drawn`, l.key, true);
                notDrawn.push(`Movement of ${nm(l.from)}: target ${raw} is not read, so it is not drawn`);
                continue;
            }
            if (movedOnce.has(a)) {
                add('SBN-WARDLEY-MOVEMENT', 'A component has one movement: the second one written is not drawn', l.key);
                notDrawn.push(`Movement of ${nm(l.from)} to ${wardleyNumber(t)}: written twice, the first is drawn`);
                continue;
            }
            movedOnce.add(a);
            if (order[a].evolution === t)
                add('SBN-WARDLEY-MOVEMENT', 'The target is the evolution the component already has: no arrow is drawn', l.key);
            moves.push({ key: l.key, item: a, target: t, note: text(l.note) });
            if (text(l.note))
                notes.push({ label: `Movement of ${nm(l.from)}`, note: text(l.note) });
        }
    }
    // The levels: a need is level 0; a component is one level under the deepest thing that needs it (level 1 when nothing needs it).
    const into = new Map();
    for (const [s, list] of used)
        for (const t of list)
            into.set(t, [...(into.get(t) ?? []), s]);
    const levelMemo = new Map();
    const levelOf = (i) => { const known = levelMemo.get(i); if (known !== undefined)
        return known; const v = order[i].kind === 'need' ? 0 : Math.max(1, ...(into.get(i) ?? []).map(s => levelOf(s) + 1)); levelMemo.set(i, v); return v; };
    const levels = Math.max(0, ...compsD.map(d => levelOf(index.get(d.key))));
    const items = order.map((d, i) => {
        const level = levelOf(i);
        if (d.kind === 'need')
            return { index: i, key: d.key, kind: d.kind, title: name(d.title), note: d.note, evolution: d.evolution, evolutionText: d.evolutionText, height: 1000, heightText: 'top', heightFrom: 'top', level };
        const height = d.written ?? wardleyDepthHeight(level, levels);
        return { index: i, key: d.key, kind: d.kind, title: name(d.title), note: d.note, evolution: d.evolution, evolutionText: d.evolutionText, height, heightText: wardleyNumber(height), heightFrom: d.written === undefined ? 'depth' : 'written', level };
    });
    // Checks over the drawn items.
    for (const it of items)
        if (!touched.has(it.index))
            add('SBN-WARDLEY-ALONE', 'No dependency joins this element', it.key);
    const place = new Map();
    for (const it of items) {
        if (it.evolution === undefined)
            continue;
        const id = it.kind === 'need' ? `n${it.evolution}` : `c${it.evolution}/${it.height}`;
        if (place.has(id))
            add('SBN-WARDLEY-SAME-PLACE', `This element stands at the same place as ${items[place.get(id)].title}: the two are drawn on top of each other`, it.key);
        else
            place.set(id, it.index);
    }
    if (!items.length)
        add('SBN-WARDLEY-EMPTY', 'A Wardley map needs at least one need or component');
    const noteLines = [...items.filter(i => i.kind === 'need' && i.note).map(i => `Need ${i.title}: ${i.note}`), ...items.filter(i => i.kind === 'component' && i.note).map(i => `Component ${i.title}: ${i.note}`), ...notes.map(n => `${n.label}: ${n.note}`)];
    const dependencies = deps.map(d => ({ key: d.key, from: d.from, to: d.to, cycle: d.cycle, note: d.note })), movements = moves.map(m => ({ key: m.key, item: m.item, target: m.target, targetText: wardleyNumber(m.target), note: m.note }));
    return { needs: items.filter(i => i.kind === 'need'), components: items.filter(i => i.kind === 'component'), items, dependencies, movements, levels, notes: noteLines, notDrawn, issues };
}
//# sourceMappingURL=wardley.js.map