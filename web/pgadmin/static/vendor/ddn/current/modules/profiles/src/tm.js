/**
 * tm.model@1 (catalogue C104): the assets, flows, boundaries, threats, badges and checks of one threat model, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options tm_checklist, tm_scope and tm_review, objects (assets and threats), containers (trust boundaries) and assoc connects (data flows), all with x_tm metadata.
 * The model records what was written: it never discovers a threat, never says that a system is secure or that a checklist is covered and never scores risk. The only derived values are the threat numbers, the
 * badges on each target, the boundaries each flow crosses and the caption counts. The rules are in standard/codex/TM-RULES.md.
 */
export const TM_STATUSES = ['open', 'mitigated', 'accepted', 'transferred'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
/** The mitigations: split at every semicolon, each item trimmed, empty items dropped. */
export const tmItems = (value) => typeof value === 'string' ? value.split(';').map(s => s.trim()).filter(Boolean) : [];
export function computeTm(itemsIn, boundariesIn, flowsIn, checklist, known = new Set()) {
    const issues = [], unread = [];
    const add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    if (!clean(checklist))
        add('DDN-TM-CHECKLIST', 'No tm_checklist is written', undefined, false, true);
    // The kind of each element: a missing kind is the usual one (asset, boundary, flow); another word is an error and the element is not read.
    const assetsIn = [], threatsIn = [], boundaries = boundariesIn.filter(b => { const k = clean(b.kind); if (k && k !== 'boundary') {
        add('DDN-TM-KIND', 'The kind of a container must be boundary', b.key, true);
        unread.push({ title: clean(b.title), why: 'kind ' + k });
        return false;
    } return true; });
    for (const s of itemsIn) {
        const k = clean(s.kind);
        if (k === 'threat')
            threatsIn.push(s);
        else if (!k || k === 'asset')
            assetsIn.push(s);
        else {
            add('DDN-TM-KIND', 'The kind of an object must be asset or threat', s.key, true);
            unread.push({ title: clean(s.title), why: 'kind ' + k });
        }
    }
    const assetKeys = new Set(assetsIn.map(a => a.key)), threatKeys = new Set(threatsIn.map(t => t.key)), boundaryKeys = new Set(boundaries.map(b => b.key));
    // The nesting: the first container that lists an item holds it. A threat or a flow in a container, anything in an asset or a threat and a boundary three deep are errors (flagged once).
    const flowKeys = new Set(flowsIn.map(f => f.key)), flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('DDN-TM-NEST', message, k, true);
    } };
    const holder = new Map();
    for (const b of boundaries)
        for (const m of b.members) {
            if (threatKeys.has(m))
                flag(m, 'A threat cannot be inside a container: it is written outside and names its target');
            else if (flowKeys.has(m))
                flag(m, 'A flow cannot be inside a container');
            else if ((assetKeys.has(m) || boundaryKeys.has(m)) && !holder.has(m))
                holder.set(m, b.key);
        }
    for (const s of itemsIn)
        if (s.members?.length)
            flag(s.key, 'Nothing can be inside an asset or a threat');
    const depthOf = (key) => { const seen = new Set(); let d = 0, at = key; while (at && boundaryKeys.has(at)) {
        if (seen.has(at))
            return 99;
        seen.add(at);
        d++;
        at = holder.get(at);
    } return d; };
    const chainOf = (key) => { const out = []; let at = holder.get(key); while (at && !out.includes(at)) {
        out.push(at);
        at = holder.get(at);
    } return out; };
    for (const b of boundaries) {
        const d = depthOf(b.key);
        if (d > 2)
            flag(b.key, d === 99 ? 'Boundaries cannot hold each other' : 'A boundary can be inside one boundary but not inside two');
    }
    const titleOf = new Map([...itemsIn, ...boundaries].map(x => [x.key, clean(x.title)]));
    const assets = assetsIn.map(a => ({ key: a.key, title: clean(a.title), type: clean(a.type), note: clean(a.note), chain: chainOf(a.key) }));
    const bounds = boundaries.map(b => ({ key: b.key, title: clean(b.title), depth: Math.min(depthOf(b.key), 3), parent: holder.get(b.key), members: b.members.filter(m => assetKeys.has(m) || boundaryKeys.has(m)) }));
    // The flows: both ends must be two different assets; a flow with an end outside the view is not this profile's business.
    const flows = [], names = new Set(), chains = new Map(assets.map(a => [a.key, a.chain]));
    for (const f of flowsIn) {
        const k = clean(f.kind), ends = `${titleOf.get(f.from) ?? ''} to ${titleOf.get(f.to) ?? ''}`;
        if (k && k !== 'flow') {
            add('DDN-TM-KIND', 'The kind of a connect must be flow', f.key, true);
            unread.push({ title: ends, why: 'kind ' + k });
            continue;
        }
        if (!assetKeys.has(f.from) || !assetKeys.has(f.to)) {
            if (known.has(f.from) && known.has(f.to)) {
                add('DDN-TM-FLOW', 'A flow must join two assets: it is not drawn and not counted', f.key, true);
                unread.push({ title: ends, why: 'an end is not an asset' });
            }
            continue;
        }
        if (f.from === f.to) {
            add('DDN-TM-FLOW', 'A flow cannot start and end at the same asset: it is not drawn and not counted', f.key, true);
            unread.push({ title: ends, why: 'from an asset to itself' });
            continue;
        }
        const name = clean(f.name), id = same(name);
        if (id) {
            if (names.has(id))
                add('DDN-TM-DUPLICATE', `Two flows have the same name: ${name}`, f.key);
            else
                names.add(id);
        }
        const a = chains.get(f.from), b = chains.get(f.to);
        flows.push({ key: f.key, from: f.from, to: f.to, name, data: clean(f.data), protocol: clean(f.protocol), crossings: [...a.filter(x => !b.includes(x)), ...b.filter(x => !a.includes(x)).reverse()] });
    }
    const titles = new Set();
    for (const a of assets) {
        const id = same(a.title);
        if (id) {
            if (titles.has(id))
                add('DDN-TM-DUPLICATE', `Two assets have the same title: ${a.title}`, a.key);
            else
                titles.add(id);
        }
    }
    // The threats: numbered in the order written; the target is compared with every asset title, boundary title and flow name, ignoring capital letters and spaces at both ends only.
    const lookup = (text) => text.trim().toLowerCase();
    const targets = [...assets.map(a => ({ type: 'asset', key: a.key, id: lookup(a.title) })), ...bounds.map(b => ({ type: 'boundary', key: b.key, id: lookup(b.title) })), ...flows.map(f => ({ type: 'flow', key: f.key, id: lookup(f.name) }))];
    const seen = new Set(), badges = new Map();
    const threats = threatsIn.map((s, i) => {
        const target = clean(s.target), status = clean(s.status), mitigations = tmItems(s.mitigations), evidence = clean(s.evidence), title = clean(s.title);
        const matches = target ? targets.filter(t => t.id && t.id === lookup(target)).map(t => ({ type: t.type, key: t.key })) : [];
        if (!target)
            add('DDN-TM-TARGET', 'A threat needs a target: an asset, a boundary or a flow name', s.key, true);
        else if (!matches.length)
            add('DDN-TM-TARGET', `The target "${target}" matches no asset, boundary or flow name`, s.key, true);
        else if (matches.length > 1)
            add('DDN-TM-TARGET', `The target "${target}" matches more than one thing: a badge is drawn on each`, s.key);
        if (!status)
            add('DDN-TM-STATUS', 'This threat has no status', s.key, false, true);
        else if (!TM_STATUSES.includes(status))
            add('DDN-TM-STATUS', `The status "${status}" is not one of open, mitigated, accepted, transferred`, s.key, true);
        if (status === 'mitigated' && !mitigations.length)
            add('DDN-TM-MITIGATION', 'A mitigated threat with no mitigations', s.key);
        if ((status === 'mitigated' || status === 'accepted') && !evidence)
            add('DDN-TM-EVIDENCE', `A ${status} threat with no evidence`, s.key);
        const id = same(title);
        if (id) {
            if (seen.has(id))
                add('DDN-TM-DUPLICATE', `The threat is written twice: ${title}`, s.key);
            else
                seen.add(id);
        }
        for (const m of matches)
            badges.set(m.key, [...(badges.get(m.key) ?? []), i + 1]);
        return { key: s.key, number: i + 1, title, category: clean(s.category), target, status, mitigations, evidence, note: clean(s.note), matches };
    });
    if (!assets.length)
        add('DDN-TM-EMPTY', 'No asset is written');
    return { assets, boundaries: bounds, flows, threats, badges, unread, issues };
}
/** "6 assets, 7 flows, 2 boundaries, 9 threats: 4 open, 3 mitigated, 1 accepted, 1 transferred": a count of zero is left out; a threat with another or no status is in the threat count only. */
export function tmCaption(result) {
    const one = (n, a, b) => n ? [`${n} ${n === 1 ? a : b}`] : [];
    const head = [...one(result.assets.length, 'asset', 'assets'), ...one(result.flows.length, 'flow', 'flows'), ...one(result.boundaries.length, 'boundary', 'boundaries'), ...one(result.threats.length, 'threat', 'threats')];
    const status = TM_STATUSES.flatMap(s => { const n = result.threats.filter(t => t.status === s).length; return n ? [`${n} ${s}`] : []; });
    return (head.length ? head.join(', ') : '0 assets') + (status.length ? ': ' + status.join(', ') : '');
}
//# sourceMappingURL=tm.js.map