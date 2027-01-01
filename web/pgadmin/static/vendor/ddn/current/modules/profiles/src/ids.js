/**
 * bim.requirements@1 (catalogue C156): the specifications, their facets, the results and the checks of one set of information requirements, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: specifications (containers, in the order written), facets (objects inside a specification: the applicability side and the requirement side) and results
 * (objects outside every specification, supplied by the author or by a checker and never computed here). The only derived values are the counts and, for each result, passed = checked - failed.
 * Nothing is checked against a model: this is not an IFC engine and it does not read or write IDS files. The rules are in standard/codex/BIM-REQUIREMENTS-RULES.md.
 */
export const IDS_VERSIONS = ['IFC2X3', 'IFC4', 'IFC4X3'];
export const IDS_SIDES = ['applicability', 'requirement'];
export const IDS_FACET_TYPES = ['entity', 'attribute', 'classification', 'property', 'material', 'partof'];
export const IDS_CARDINALITIES = ['required', 'optional', 'prohibited'];
/** The words a facet type is drawn with. */
export const IDS_TYPE_LABELS = { entity: 'Entity', attribute: 'Attribute', classification: 'Classification', property: 'Property', material: 'Material', partof: 'Part of' };
/** Every parameter a facet may carry, and for each facet type the parameters it uses, in the order they are drawn (`required` ones must be written). */
export const IDS_PARAM_KEYS = ['name', 'value', 'predefined_type', 'system', 'property_set', 'data_type', 'entity', 'relation'];
export const IDS_PARAMS = {
    entity: [{ key: 'name', required: true }, { key: 'predefined_type', required: false }],
    attribute: [{ key: 'name', required: true }, { key: 'value', required: false }],
    classification: [{ key: 'value', required: true }, { key: 'system', required: false }],
    property: [{ key: 'property_set', required: true }, { key: 'name', required: true }, { key: 'value', required: false }, { key: 'data_type', required: false }],
    material: [{ key: 'value', required: false }],
    partof: [{ key: 'entity', required: true }, { key: 'relation', required: false }],
};
/** At most this many specifications, facets on one side of one specification and results are drawn; more is an error and the rest is listed, not drawn. */
export const IDS_MAX_SPECS = 20, IDS_MAX_FACETS = 12, IDS_MAX_RESULTS = 60;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "2 specifications, 7 facets, 3 results" ("1 specification", "1 facet", "1 result"). */
export const idsCaption = (s, f, r) => `${plural(s, 'specification', 'specifications')}, ${plural(f, 'facet', 'facets')}, ${plural(r, 'result', 'results')}`;
/** The label of a parameter: its key with a space for each underscore. */
export const idsParamLabel = (key) => key.replace(/_/g, ' ');
/** A count: digits only (a whole number that is not negative). */
const countOf = (v) => /^\d+$/.test(v) ? Number(v) : undefined;
export function computeIds(specsIn, objectsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], notes = [];
    const specKeys = new Set(specsIn.map(s => s.key)), objKeys = new Set(objectsIn.map(o => o.key));
    for (const s of specsIn) {
        const kind = text(s.x.kind);
        if (kind && kind !== 'spec')
            add('SBN-IDS-KIND', 'A specification kind must be spec', s.key, true);
    }
    // The nesting: a specification inside a specification, an object inside an object (errors, flagged once). The first specification that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-IDS-OUTSIDE', message, k, true);
    } };
    for (const s of specsIn)
        for (const m of s.members)
            if (specKeys.has(m))
                flag(m, 'No specification inside a specification');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (specKeys.has(m) || objKeys.has(m))
                flag(m, 'No object inside an object');
    const holder = new Map();
    for (const s of specsIn)
        for (const m of s.members)
            if (objKeys.has(m) && !holder.has(m))
                holder.set(m, s.key);
    // What each object is: a facet (inside a specification) or a result (outside every specification).
    const describe = (o) => {
        const kind = text(o.x.kind), parts = [text(o.title), kind && `kind ${kind}`, ...['side', 'facet_type', ...IDS_PARAM_KEYS, 'cardinality', 'spec', 'checker', 'checked', 'failed'].filter(k => text(o.x[k])).map(k => `${idsParamLabel(k)} ${text(o.x[k])}`), text(o.x.note) && `note ${text(o.x.note)}`].filter(Boolean);
        return parts.join(', ') || 'Untitled';
    };
    const kinds = new Map();
    for (const o of objectsIn) {
        const kind = text(o.x.kind), name = describe(o);
        if (holder.has(o.key)) {
            if (kind === 'facet')
                kinds.set(o.key, kind);
            else if (kind === 'result') {
                flag(o.key, 'A result must not stand inside a specification');
                notDrawn.push(`Inside a specification, not read as a result: ${name}`);
            }
            else if (kind === '') {
                add('SBN-IDS-KIND', 'This element needs a kind (facet)', o.key, false, true);
                notDrawn.push(`No kind written: ${name}`);
            }
            else {
                add('SBN-IDS-KIND', 'An element kind inside a specification must be facet', o.key, true);
                notDrawn.push(`Kind not read: ${name}`);
            }
        }
        else if (kind === 'facet') {
            flag(o.key, 'A facet must stand inside a specification');
            notDrawn.push(`Outside every specification, not read as a facet: ${name}`);
        }
        else if (kind === 'result')
            kinds.set(o.key, kind);
        else if (kind === '') {
            add('SBN-IDS-KIND', 'This element needs a kind (result)', o.key, false, true);
            notDrawn.push(`No kind written: ${name}`);
        }
        else {
            add('SBN-IDS-KIND', 'An element kind outside every specification must be result', o.key, true);
            notDrawn.push(`Kind not read: ${name}`);
        }
    }
    const byKey = new Map(objectsIn.map(o => [o.key, o]));
    const specs = [], titles = new Map(), identifiers = new Set();
    let facetCount = 0, drawnSpecs = 0, limitSpecs = false;
    for (const s of specsIn) {
        const title = text(s.title), note = text(s.x.note);
        // A specification that is left out is written, with its note, its description and every element it holds, so no authored text is lost.
        const leftOut = (why) => { notDrawn.push(why + (note ? `: ${note}` : '') + (text(s.x.description) ? `. Description: ${text(s.x.description)}` : '')); for (const m of s.members) {
            const o = byKey.get(m);
            if (o && holder.get(m) === s.key)
                notDrawn.push(`In the specification left out: ${describe(o)}`);
        } };
        if (!title) {
            add('SBN-IDS-SPEC', 'This specification has no title', s.key, false, true);
            leftOut('A specification with no title');
            continue;
        }
        if (titles.has(fold(title))) {
            add('SBN-IDS-SPEC', `Two specifications have the same title: ${title}`, s.key);
            leftOut(`Specification left out (same title as another): ${title}`);
            continue;
        }
        if (drawnSpecs >= IDS_MAX_SPECS) {
            if (!limitSpecs) {
                limitSpecs = true;
                add('SBN-IDS-LIMIT', `At most ${IDS_MAX_SPECS} specifications are drawn; ${specsIn.length} are written`, undefined, true);
            }
            leftOut(`Specification beyond the ${IDS_MAX_SPECS} drawn, left out: ${title}`);
            continue;
        }
        drawnSpecs++;
        titles.set(fold(title), title);
        const vw = text(s.x.ifc_version), idw = text(s.x.identifier);
        let versionRead = false;
        if (!vw)
            add('SBN-IDS-SPEC', `${title} needs an ifc_version (IFC2X3, IFC4 or IFC4X3)`, s.key, false, true);
        else if (!IDS_VERSIONS.includes(vw))
            add('SBN-IDS-SPEC', `${title}: unknown ifc_version: ${vw}`, s.key, true);
        else
            versionRead = true;
        if (idw) {
            if (identifiers.has(fold(idw)))
                add('SBN-IDS-SPEC', `Two specifications have the identifier ${idw}`, s.key, true);
            else
                identifiers.add(fold(idw));
        }
        if (note)
            notes.push(`${title}: ${note}`);
        const sides = { applicability: [], requirement: [] }, limited = new Set(), facetNotes = [];
        for (const m of s.members) {
            const o = byKey.get(m);
            if (!o || holder.get(m) !== s.key || kinds.get(m) !== 'facet')
                continue;
            const side = text(o.x.side), type = text(o.x.facet_type), word = describe(o);
            let bad = false;
            if (!side) {
                add('SBN-IDS-FACET', `A facet of ${title} needs a side (applicability or requirement)`, m, false, true);
                bad = true;
            }
            else if (!IDS_SIDES.includes(side)) {
                add('SBN-IDS-FACET', `Unknown facet side: ${side}`, m, true);
                bad = true;
            }
            if (!type) {
                add('SBN-IDS-FACET', `A facet of ${title} needs a facet_type (entity, attribute, classification, property, material or partof)`, m, false, true);
                bad = true;
            }
            else if (!IDS_FACET_TYPES.includes(type)) {
                add('SBN-IDS-FACET', `Unknown facet type: ${type}`, m, true);
                bad = true;
            }
            if (bad) {
                notDrawn.push(`Facet not placed (side or type not read): ${word}`);
                continue;
            }
            const label = IDS_TYPE_LABELS[type], used = IDS_PARAMS[type], pairs = [];
            for (const p of used) {
                const v = text(o.x[p.key]);
                if (v)
                    pairs.push([idsParamLabel(p.key), v]);
                else if (p.required) {
                    add('SBN-IDS-FACET', `A ${label} facet of ${title} needs ${idsParamLabel(p.key)}`, m, false, true);
                    pairs.push([idsParamLabel(p.key), 'not written']);
                }
            }
            for (const k of IDS_PARAM_KEYS)
                if (text(o.x[k]) && !used.some(p => p.key === k)) {
                    add('SBN-IDS-FACET', `${idsParamLabel(k)} is not used by a ${label} facet`, m, true);
                    notDrawn.push(`Parameter not used by a ${label} facet, not drawn: ${idsParamLabel(k)} ${text(o.x[k])} (${title})`);
                }
            const cw = text(o.x.cardinality);
            let stripe = 'applicability', head = label;
            if (side === 'applicability') {
                if (cw) {
                    add('SBN-IDS-CARDINALITY', `An applicability facet has no cardinality: ${cw}`, m, true);
                    notDrawn.push(`Cardinality not drawn on an applicability facet: ${cw} (${title}, ${label})`);
                }
            }
            else if (!cw) {
                add('SBN-IDS-CARDINALITY', `A requirement facet of ${title} needs a cardinality (required, optional or prohibited)`, m, false, true);
                head += ' (cardinality not written)';
                stripe = 'unread';
            }
            else if (!IDS_CARDINALITIES.includes(cw)) {
                add('SBN-IDS-CARDINALITY', `Unknown cardinality: ${cw}`, m, true);
                head += ` (cardinality not read: ${cw})`;
                stripe = 'unread';
            }
            else {
                head += ` (${cw})`;
                stripe = cw;
            }
            const list = sides[side];
            if (list.length >= IDS_MAX_FACETS) {
                if (!limited.has(side)) {
                    limited.add(side);
                    add('SBN-IDS-LIMIT', `At most ${IDS_MAX_FACETS} ${side} facets are drawn for ${title}`, s.key, true);
                }
                notDrawn.push(`Facet beyond the ${IDS_MAX_FACETS} drawn on the ${side} side of ${title}, not drawn: ${word}`);
                continue;
            }
            const fnote = text(o.x.note);
            list.push({ key: m, side, type, title: text(o.title), head, pairs, stripe, note: fnote });
            facetCount++;
            if (fnote)
                facetNotes.push(`${title}, ${[label, pairs[0]?.[1]].filter(Boolean).join(' ')}: ${fnote}`);
        }
        notes.push(...facetNotes);
        if (!sides.applicability.length)
            add('SBN-IDS-SPEC', `${title} has no applicability facet`, s.key, false, true);
        if (!sides.requirement.length)
            add('SBN-IDS-SPEC', `${title} has no requirement facet`, s.key);
        specs.push({ key: s.key, title, version: vw, versionRead, identifier: idw, description: text(s.x.description), applicability: sides.applicability, requirements: sides.requirement, results: 0 });
    }
    if (!specsIn.length)
        add('SBN-IDS-EMPTY', 'No specification is written');
    // The results: a specification that is drawn, a checker, and checked and failed as whole numbers with failed no more than checked. Results are taken in the order written; one specification may have several.
    const rows = [], counts = new Map();
    let seen = 0, limitResults = false;
    for (const o of objectsIn) {
        if (kinds.get(o.key) !== 'result')
            continue;
        const sw = text(o.x.spec), cw = text(o.x.checked), fw = text(o.x.failed), checker = text(o.x.checker), label = text(o.title), rnote = text(o.x.note);
        const desc = `${sw || 'no specification'}, ${label || 'no label'}, checked ${cw || 'not written'}, failed ${fw || 'not written'}${rnote ? ': ' + rnote : ''}`;
        let bad = false;
        const specTitle = sw ? titles.get(fold(sw)) : undefined;
        if (!sw) {
            add('SBN-IDS-RESULT', 'A result needs spec (the title of a specification)', o.key, false, true);
            bad = true;
        }
        else if (specTitle === undefined) {
            add('SBN-IDS-RESULT', `spec is not a specification: ${sw}`, o.key, true);
            bad = true;
        }
        if (!checker)
            add('SBN-IDS-RESULT', `The result for ${specTitle ?? (sw || 'a specification')} needs a checker (who or what supplied it)`, o.key, false, true);
        let c, f;
        if (!cw) {
            add('SBN-IDS-RESULT', `The result for ${specTitle ?? (sw || 'a specification')} needs a checked count`, o.key, false, true);
            bad = true;
        }
        else {
            c = countOf(cw);
            if (c === undefined) {
                add('SBN-IDS-RESULT', `checked is not a whole number that is not negative: ${cw}`, o.key, true);
                bad = true;
            }
        }
        if (!fw) {
            add('SBN-IDS-RESULT', `The result for ${specTitle ?? (sw || 'a specification')} needs a failed count`, o.key, false, true);
            bad = true;
        }
        else {
            f = countOf(fw);
            if (f === undefined) {
                add('SBN-IDS-RESULT', `failed is not a whole number that is not negative: ${fw}`, o.key, true);
                bad = true;
            }
        }
        if (c !== undefined && f !== undefined && f > c) {
            add('SBN-IDS-RESULT', `failed (${f}) is more than checked (${c})`, o.key, true);
            bad = true;
        }
        if (!bad && ++seen > IDS_MAX_RESULTS) {
            if (!limitResults) {
                limitResults = true;
                add('SBN-IDS-LIMIT', `At most ${IDS_MAX_RESULTS} results are drawn`, undefined, true);
            }
            notDrawn.push(`Result beyond the ${IDS_MAX_RESULTS} drawn, left out: ${desc}`);
            continue;
        }
        if (bad || specTitle === undefined || c === undefined || f === undefined) {
            notDrawn.push(`Result left out: ${desc}`);
            continue;
        }
        rows.push({ key: o.key, spec: specTitle, label, checker: checker || 'not written', checked: c, failed: f, passed: c - f });
        counts.set(fold(specTitle), (counts.get(fold(specTitle)) ?? 0) + 1);
        if (rnote)
            notes.push(`${specTitle}, result${label ? ' ' + label : ''}: ${rnote}`);
    }
    const final = specs.map(s => ({ ...s, results: counts.get(fold(s.title)) ?? 0 }));
    return { specs: final, rows, facetCount, resultCount: rows.length, notes, notDrawn, issues };
}
//# sourceMappingURL=ids.js.map