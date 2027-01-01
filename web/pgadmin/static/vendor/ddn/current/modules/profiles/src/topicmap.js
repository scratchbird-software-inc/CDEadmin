/**
 * doc.topicmap@1 (catalogue C128): the topics, the maps, the composed outline of one root map, the reuse counts, the cycles and the checks of one topic map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: maps (containers with x_topicmap id and note), topics (objects with x_topicmap id, body and note), inclusions (assoc connectors with x_topicmap kind include and an integer order)
 * and cross-references (assoc connectors with x_topicmap kind xref and a link text), and one view option (root). The outline is the order the author gave; the only derived values are counts, the numbers of the outline and
 * the cycles found by following the includes. Nothing is published, converted or run: a topic map is a document structure, and the picture does not say DITA. The rules are in standard/codex/TOPICMAP-RULES.md.
 */
export const TOPICMAP_MAP_KIND = 'map', TOPICMAP_TOPIC_KIND = 'topic', TOPICMAP_INCLUDE_KIND = 'include', TOPICMAP_XREF_KIND = 'xref';
/** At most this many topics and maps are read (the others are listed, not read); the outline numbers have at most this many parts (a map at that depth is not expanded). */
export const TOPICMAP_MAX_TOPICS = 120, TOPICMAP_MAX_MAPS = 30, TOPICMAP_MAX_DEPTH = 6;
const clean = (v) => typeof v === 'string' ? v.trim() : typeof v === 'number' && Number.isFinite(v) ? String(v) : '';
const same = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const written = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const missing = (v) => written(v) === '';
/** An id word: a letter or a digit, then letters, digits, points, hyphens or underscores, at most 40 characters. */
export const topicmapIdWord = (v) => /^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/.test(written(v));
/** An order: a whole number from 1 to 9999, written as a number or as a text of at most 4 digits; undefined otherwise. */
export const topicmapOrder = (v) => {
    const text = typeof v === 'number' ? (Number.isInteger(v) ? String(v) : '') : typeof v === 'string' ? v.trim() : '';
    if (!/^\d{1,4}$/.test(text))
        return undefined;
    const n = Number(text);
    return n >= 1 ? n : undefined;
};
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 topics, 3 maps, 7 includes, 2 cross-references" ("1 topic", "1 map", "1 include", "1 cross-reference"). */
export const topicmapCaption = (topics, maps, includes, xrefs) => `${plural(topics, 'topic', 'topics')}, ${plural(maps, 'map', 'maps')}, ${plural(includes, 'include', 'includes')}, ${plural(xrefs, 'cross-reference', 'cross-references')}`;
/** The sentence under the heading of the outline. */
export const TOPICMAP_HOW = 'How this was computed: the outline follows the includes of the root map in the order of their order numbers, equal numbers in the order written. A topic is shown in full where it is first reached and later as a reuse line. "Also in n maps" counts the other maps that include it. Every number is a count.';
export function computeTopicmap(mapsIn, topicsIn, linksIn, options) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], allKeys = new Set([...mapsIn.map(m => m.key), ...topicsIn.map(t => t.key)]);
    const detail = (title, parts) => [title || 'Untitled', ...parts.filter(([, v]) => !missing(v)).map(([k, v]) => `${k} ${written(v)}`)].join(', ');
    // The kinds. A map with another kind is an error and is still counted; a topic with another kind is an error and is not counted.
    const kindOk = [];
    for (const m of mapsIn) {
        const kind = clean(m.kind);
        if (kind && kind !== TOPICMAP_MAP_KIND)
            add('SBN-TOPICMAP-KIND', 'A map kind must be map', m.key, true);
    }
    for (const t of topicsIn) {
        const kind = clean(t.kind);
        if (kind && kind !== TOPICMAP_TOPIC_KIND) {
            add('SBN-TOPICMAP-KIND', 'A topic kind must be topic', t.key, true);
            notDrawn.push(`${detail(clean(t.title), [['id', t.id], ['body', t.body], ['note', t.note]])}, kind ${kind}: not a topic, not counted`);
        }
        else
            kindOk.push(t);
    }
    // The limits: the first maps and topics are read, the others are listed.
    const maps = mapsIn.slice(0, TOPICMAP_MAX_MAPS), topics = kindOk.slice(0, TOPICMAP_MAX_TOPICS), unread = new Set();
    if (mapsIn.length > maps.length) {
        add('SBN-TOPICMAP-LIMIT', `More than ${TOPICMAP_MAX_MAPS} maps are written: only the first ${TOPICMAP_MAX_MAPS} are read`);
        for (const m of mapsIn.slice(maps.length)) {
            unread.add(m.key);
            notDrawn.push(`${detail(clean(m.title), [['id', m.id], ['note', m.note]])}: beyond the limit of ${TOPICMAP_MAX_MAPS} maps, not read`);
        }
    }
    if (kindOk.length > topics.length) {
        add('SBN-TOPICMAP-LIMIT', `More than ${TOPICMAP_MAX_TOPICS} topics are written: only the first ${TOPICMAP_MAX_TOPICS} are read`);
        for (const t of kindOk.slice(topics.length)) {
            unread.add(t.key);
            notDrawn.push(`${detail(clean(t.title), [['id', t.id], ['body', t.body], ['note', t.note]])}: beyond the limit of ${TOPICMAP_MAX_TOPICS} topics, not read`);
        }
    }
    const mapKeys = new Set(maps.map(m => m.key)), topicKeys = new Set(topics.map(t => t.key));
    // The nesting: an element written inside a map or a topic is an error (flagged once); the inclusion is written with a connector.
    const flagged = new Set();
    for (const e of [...mapsIn, ...topicsIn])
        for (const m of e.members ?? [])
            if (allKeys.has(m) && !flagged.has(m)) {
                flagged.add(m);
                add('SBN-TOPICMAP-OUTSIDE', 'No element inside a map or a topic: write an inclusion with an include connector', m, true);
            }
    // The titles, ids and bodies.
    const titleOf = new Map(), idOf = new Map(), ids = new Map();
    const mapTitles = new Set(), topicTitles = new Set();
    let mapNumber = 0, topicNumber = 0;
    const idCheck = (e) => {
        if (missing(e.id)) {
            add('SBN-TOPICMAP-ID', 'This element has no id word', e.key, false, true);
            return;
        }
        if (!topicmapIdWord(e.id)) {
            add('SBN-TOPICMAP-ID', `The id must be one word of letters, digits, points, hyphens and underscores, at most 40 characters, not ${written(e.id)}`, e.key, true);
            return;
        }
        const w = written(e.id), k = w.toLowerCase();
        if (ids.has(k))
            add('SBN-TOPICMAP-ID', `Two elements have the same id word: ${w}`, e.key, true);
        else
            ids.set(k, e.key);
        idOf.set(e.key, w);
    };
    for (const m of maps) {
        mapNumber++;
        const raw = clean(m.title), title = raw || `Map ${mapNumber}`;
        if (!raw)
            add('SBN-TOPICMAP-TITLE', 'This map has no title', m.key, false, true);
        else if (mapTitles.has(same(raw)))
            add('SBN-TOPICMAP-DUPLICATE', `Two maps have the same title: ${raw}`, m.key);
        else
            mapTitles.add(same(raw));
        titleOf.set(m.key, title);
        idCheck(m);
    }
    for (const t of topics) {
        topicNumber++;
        const raw = clean(t.title), title = raw || `Topic ${topicNumber}`;
        if (!raw)
            add('SBN-TOPICMAP-TITLE', 'This topic has no title', t.key, false, true);
        else if (topicTitles.has(same(raw)))
            add('SBN-TOPICMAP-DUPLICATE', `Two topics have the same title: ${raw}`, t.key);
        else
            topicTitles.add(same(raw));
        titleOf.set(t.key, title);
        idCheck(t);
        if (missing(t.body))
            add('SBN-TOPICMAP-BODY', 'This topic has no body text', t.key, false, true);
    }
    const includes = [], xrefs = [], seenInclude = new Set(), seenXref = new Set();
    const nameOf = (k) => titleOf.get(k) ?? 'an element that is not a map or a topic';
    const endText = (l) => `${nameOf(l.from)} to ${nameOf(l.to)}`;
    linksIn.forEach((l, position) => {
        const kind = clean(l.kind);
        const whole = detail(`Connector from ${nameOf(l.from)} to ${nameOf(l.to)}`, [['kind', l.kind], ['order', l.order], ['link text', l.link], ['note', l.note]]);
        if (unread.has(l.from) || unread.has(l.to)) {
            notDrawn.push(`${whole}: an end is beyond the limit, not read`);
            return;
        }
        if (!kind) {
            add('SBN-TOPICMAP-KIND', 'This connector has no kind: it must be include or xref', l.key, false, true);
            notDrawn.push(`${whole}: no kind, not counted`);
            return;
        }
        if (kind !== TOPICMAP_INCLUDE_KIND && kind !== TOPICMAP_XREF_KIND) {
            add('SBN-TOPICMAP-KIND', `A connector kind must be include or xref, not ${kind}`, l.key, true);
            notDrawn.push(`${whole}: not an include or a cross-reference, not counted`);
            return;
        }
        if (kind === TOPICMAP_INCLUDE_KIND) {
            if (!mapKeys.has(l.from) || (!mapKeys.has(l.to) && !topicKeys.has(l.to))) {
                add('SBN-TOPICMAP-INCLUDE', 'An include must run from a map to a topic or a map', l.key, true);
                notDrawn.push(`${whole}: not from a map to a topic or a map, not counted`);
                return;
            }
            const pair = l.from + '\0' + l.to;
            if (seenInclude.has(pair)) {
                add('SBN-TOPICMAP-DUPLICATE', `${titleOf.get(l.to)} is included twice in ${titleOf.get(l.from)}: the first include is used`, l.key);
                notDrawn.push(`${whole}: written twice, the first is used`);
                return;
            }
            seenInclude.add(pair);
            if (missing(l.order))
                add('SBN-TOPICMAP-ORDER', 'This include has no order', l.key, false, true);
            else if (topicmapOrder(l.order) === undefined)
                add('SBN-TOPICMAP-ORDER', `The order must be a whole number from 1 to 9999, not ${written(l.order)}`, l.key, true);
            if (!missing(l.link)) {
                add('SBN-TOPICMAP-INCLUDE', 'A link text is read only on a cross-reference', l.key);
                notDrawn.push(`Include of ${nameOf(l.to)} in ${nameOf(l.from)}: link text ${written(l.link)}, read only on a cross-reference`);
            }
            includes.push({ link: l, from: l.from, to: l.to, order: topicmapOrder(l.order), position });
        }
        else {
            if (!topicKeys.has(l.from) || !topicKeys.has(l.to)) {
                add('SBN-TOPICMAP-XREF', 'A cross-reference must run from a topic to a topic', l.key, true);
                notDrawn.push(`${whole}: not from a topic to a topic, not counted`);
                return;
            }
            if (l.from === l.to) {
                add('SBN-TOPICMAP-XREF', 'A cross-reference must not run from a topic to itself', l.key, true);
                notDrawn.push(`${whole}: from a topic to itself, not counted`);
                return;
            }
            const text = clean(l.link);
            if (!text)
                add('SBN-TOPICMAP-XREF', 'This cross-reference has no link text', l.key, false, true);
            const pair = l.from + '\0' + l.to + '\0' + same(text);
            if (seenXref.has(pair))
                add('SBN-TOPICMAP-DUPLICATE', `The cross-reference ${text} from ${endText(l)} is written twice`, l.key);
            else
                seenXref.add(pair);
            if (!missing(l.order)) {
                add('SBN-TOPICMAP-XREF', 'An order is read only on an include', l.key);
                notDrawn.push(`Cross-reference from ${endText(l)}: order ${written(l.order)}, read only on an include`);
            }
            xrefs.push({ link: l, from: l.from, to: l.to, text });
        }
    });
    // The order of the includes of each map: by order number, those without a readable order last, equal numbers in the order written.
    const childrenOf = new Map();
    for (const m of maps) {
        const mine = includes.filter(i => i.from === m.key).sort((a, b) => (a.order ?? 1e9) - (b.order ?? 1e9) || a.position - b.position);
        childrenOf.set(m.key, mine);
        const seen = new Set();
        for (const i of mine)
            if (i.order !== undefined) {
                if (seen.has(i.order))
                    add('SBN-TOPICMAP-ORDER', `Two includes of ${titleOf.get(m.key)} have the order ${i.order}: the order written decides`, i.link.key);
                seen.add(i.order);
            }
        if (!mine.length)
            add('SBN-TOPICMAP-EMPTY', 'This map includes nothing', m.key);
    }
    if (!maps.length)
        add('SBN-TOPICMAP-EMPTY', 'No map is written');
    if (!topics.length)
        add('SBN-TOPICMAP-EMPTY', 'No topic is written');
    // Where each element is included: the different maps that include it.
    const usedIn = new Map();
    for (const i of includes) {
        const list = usedIn.get(i.to) ?? [];
        if (!list.includes(i.from))
            list.push(i.from);
        usedIn.set(i.to, list);
    }
    for (const t of topics)
        if (!(usedIn.get(t.key)?.length))
            add('SBN-TOPICMAP-UNUSED', 'No map includes this topic', t.key);
    // The root: the map named by the option, else the first map that no other map includes, else the first map.
    let root;
    const rootWord = written(options.root);
    if (rootWord) {
        const found = maps.find(m => idOf.get(m.key)?.toLowerCase() === rootWord.toLowerCase());
        if (found)
            root = found.key;
        else
            add('SBN-TOPICMAP-ROOT', `The root must be the id word of a map, not ${rootWord}: the default root is used`, undefined, true);
    }
    if (root === undefined)
        root = (maps.find(m => !(usedIn.get(m.key) ?? []).some(f => f !== m.key)) ?? maps[0])?.key;
    // The cycles: the maps are followed through their includes, the root first and then every map in the order written; an include to a map that is on the path is a cycle.
    const cycles = [], state = new Map(), path = [];
    const walk = (k) => {
        state.set(k, 1);
        path.push(k);
        for (const i of childrenOf.get(k) ?? []) {
            if (!mapKeys.has(i.to))
                continue;
            const s = state.get(i.to) ?? 0;
            if (s === 1) {
                const names = [...path.slice(path.indexOf(i.to)).map(x => titleOf.get(x)), titleOf.get(i.to)];
                cycles.push(names.join(' includes '));
                add('SBN-TOPICMAP-CYCLE', `A map includes itself through other maps: ${names.join(' includes ')}`, i.link.key, true);
            }
            else if (s === 0)
                walk(i.to);
        }
        path.pop();
        state.set(k, 2);
    };
    for (const k of [...(root !== undefined ? [root] : []), ...maps.map(m => m.key)])
        if (!state.has(k))
            walk(k);
    // The outline: depth first from the root, numbered 1, 1.1, 1.2; a topic is shown in full where it is first reached.
    const topicByKey = new Map(topics.map(t => [t.key, t])), lines = [];
    const drawn = new Map(), onPath = new Set();
    const alsoOf = (k) => Math.max(0, (usedIn.get(k)?.length ?? 0) - 1);
    const visit = (k, number, depth) => {
        onPath.add(k);
        const kids = childrenOf.get(k) ?? [];
        if (depth >= TOPICMAP_MAX_DEPTH && kids.length) {
            lines.push({ kind: 'limit', number: '', depth: depth + 1, title: `${titleOf.get(k)} is not expanded: the outline has at most ${TOPICMAP_MAX_DEPTH} levels`, id: '', body: '', alsoIn: 0, first: '', chips: [] });
            add('SBN-TOPICMAP-LIMIT', `The outline has more than ${TOPICMAP_MAX_DEPTH} levels: ${titleOf.get(k)} is not expanded`, k);
            onPath.delete(k);
            return;
        }
        kids.forEach((i, n) => {
            const num = number ? `${number}.${n + 1}` : String(n + 1), c = i.to, title = titleOf.get(c);
            if (topicKeys.has(c)) {
                if (drawn.has(c))
                    lines.push({ kind: 'reuse', number: num, depth: depth + 1, title, id: '', body: '', alsoIn: 0, first: drawn.get(c), chips: [] });
                else {
                    drawn.set(c, num);
                    lines.push({ kind: 'topic', number: num, depth: depth + 1, title, id: idOf.get(c) ?? '', body: clean(topicByKey.get(c).body), alsoIn: alsoOf(c), first: '', chips: [], topic: c });
                }
            }
            else if (onPath.has(c))
                lines.push({ kind: 'cycle', number: num, depth: depth + 1, title, id: '', body: '', alsoIn: 0, first: '', chips: [] });
            else if (drawn.has(c))
                lines.push({ kind: 'reuse', number: num, depth: depth + 1, title, id: '', body: '', alsoIn: 0, first: drawn.get(c), chips: [] });
            else {
                drawn.set(c, num);
                lines.push({ kind: 'map', number: num, depth: depth + 1, title, id: idOf.get(c) ?? '', body: '', alsoIn: alsoOf(c), first: '', chips: [] });
                visit(c, num, depth + 1);
            }
        });
        onPath.delete(k);
    };
    if (root !== undefined) {
        drawn.set(root, '');
        lines.push({ kind: 'root', number: '', depth: 0, title: titleOf.get(root), id: idOf.get(root) ?? '', body: '', alsoIn: 0, first: '', chips: [] });
        visit(root, '', 0);
    }
    // The chips: the cross-references of each topic that is shown in full, resolved against the outline.
    for (const l of lines) {
        if (!l.topic)
            continue;
        const chips = [];
        for (const x of xrefs)
            if (x.from === l.topic) {
                const where = drawn.get(x.to) ?? '';
                if (!drawn.has(x.to))
                    add('SBN-TOPICMAP-TARGET', `The cross-reference ${x.text || 'with no link text'} from ${endText(x.link)}: target not in this map`, x.link.key);
                chips.push({ link: x.text, target: titleOf.get(x.to), where });
            }
        l.chips = chips;
    }
    const outline = lines.map(({ topic: _topic, ...rest }) => rest);
    // The tables.
    const orderText = (v) => missing(v) ? 'not written' : topicmapOrder(v) === undefined ? `not read: ${written(v)}` : String(topicmapOrder(v));
    const orderRows = [];
    for (const m of maps) {
        const kids = childrenOf.get(m.key) ?? [];
        if (!kids.length)
            orderRows.push([titleOf.get(m.key), '', '', '']);
        kids.forEach((i, n) => orderRows.push([n ? '' : titleOf.get(m.key), orderText(i.link.order), titleOf.get(i.to), topicKeys.has(i.to) ? 'topic' : 'map']));
    }
    const reuseRows = topics.map(t => { const list = usedIn.get(t.key) ?? []; return [titleOf.get(t.key), idOf.get(t.key) ?? (missing(t.id) ? 'not written' : `not read: ${written(t.id)}`), String(list.length), maps.filter(m => list.includes(m.key)).map(m => titleOf.get(m.key)).join(', ')]; });
    // The lists: what the outline does not show, the notes, and what is not counted.
    const unreached = [];
    for (const m of maps)
        if (!drawn.has(m.key))
            unreached.push(`Map ${titleOf.get(m.key)}${idOf.has(m.key) ? ` (${idOf.get(m.key)})` : ''}: not reached from the root.`);
    for (const t of topics)
        if (!drawn.has(t.key)) {
            const mine = xrefs.filter(x => x.from === t.key), body = clean(t.body);
            unreached.push(`Topic ${titleOf.get(t.key)}${idOf.has(t.key) ? ` (${idOf.get(t.key)})` : ''}: ${body ? body + ' ' : ''}${mine.length ? `Cross-references: ${mine.map(x => `${x.text || 'no link text'} to ${titleOf.get(x.to)}`).join('; ')}. ` : ''}${(usedIn.get(t.key)?.length ?? 0) ? 'Not reached from the root.' : 'Not included by any map.'}`.replace(/\s+$/, ''));
        }
    const notes = [];
    for (const m of maps)
        if (clean(m.note))
            notes.push(`${titleOf.get(m.key)}: ${clean(m.note)}`);
    for (const t of topics)
        if (clean(t.note))
            notes.push(`${titleOf.get(t.key)}: ${clean(t.note)}`);
    for (const i of includes)
        if (clean(i.link.note))
            notes.push(`Include of ${titleOf.get(i.to)} in ${titleOf.get(i.from)}: ${clean(i.link.note)}`);
    for (const x of xrefs)
        if (clean(x.link.note))
            notes.push(`Cross-reference from ${endText(x.link)}: ${clean(x.link.note)}`);
    const shown = lines.filter(l => l.kind === 'topic').length, reused = lines.filter(l => l.kind === 'reuse').length;
    return { topics: topics.length, maps: maps.length, includes: includes.length, xrefs: xrefs.length, rootTitle: root !== undefined ? titleOf.get(root) : '', rootId: root !== undefined ? idOf.get(root) ?? '' : '', outline, shown, reused, cycles, orderRows, reuseRows, unreached, notes, notDrawn, issues };
}
//# sourceMappingURL=topicmap.js.map