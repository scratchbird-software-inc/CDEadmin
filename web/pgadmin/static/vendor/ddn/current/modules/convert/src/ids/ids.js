// IDS 1.0 (buildingSMART Information Delivery Specification, XML) <-> bim.requirements@1.
// Import: every <specification> becomes a specification block (container, kind spec) holding its facets (objects, kind facet).
// Export: the specifications of a bim.requirements@1 view become an IDS 1.0 file. Results are not part of IDS and are not exported.
// Values are plain text on the SBN side: an IDS value restriction (enumeration, pattern, range, length) is written as text on import,
// and every value is written as a simple value on export. Nothing is checked against an IFC model here.
import { Names, Notes, Writer, q } from '../common.js';
import { attr, kid, kids, parseXml, textOf } from '../bpmn/xml.js';
import { readSbnView, field } from '../sbn-read.js';
const PROFILE = 'bim.requirements@1';
/** An SBN value is one line: a line break in the source becomes a space. */
const oneLine = (v) => v.replace(/\s*[\r\n]+\s*/g, ' ');
const BAG = 'x_ids';
const MAX_SPECS = 20, MAX_FACETS = 12;
const IDS_NS = 'http://standards.buildingsmart.org/IDS';
/** The facet types of SBN, in the order IDS 1.0 requires its facet elements to stand. */
const FACET_ORDER = ['entity', 'partof', 'classification', 'attribute', 'property', 'material'];
/** The parameters of each facet type in SBN (the IDS 1.0 names, underscores for spaces) and which must be written. */
const PARAMS = {
    entity: { keys: ['name', 'predefined_type'], required: ['name'] },
    attribute: { keys: ['name', 'value'], required: ['name'] },
    classification: { keys: ['value', 'system'], required: ['value'] },
    property: { keys: ['property_set', 'name', 'value', 'data_type'], required: ['property_set', 'name'] },
    material: { keys: ['value'], required: [] },
    partof: { keys: ['entity', 'relation'], required: ['entity'] },
};
const IDS_ELEMENT = { entity: 'entity', partof: 'partOf', classification: 'classification', attribute: 'attribute', property: 'property', material: 'material' };
const FROM_ELEMENT = new Map(Object.entries(IDS_ELEMENT).map(([k, v]) => [v, k]));
const VERSIONS = { IFC2X3: 'IFC2X3', IFC4: 'IFC4', IFC4X3: 'IFC4X3', IFC4X3_ADD2: 'IFC4X3' };
// ---------------------------------------------------------------- import
/** The text of an IDS value: a simple value as written, a restriction as a plain-text phrase (reported by the caller). */
function valueText(node, restricted) {
    if (!node)
        return undefined;
    const simple = kid(node, 'simpleValue');
    if (simple)
        return simple.text.trim() === '' && simple.text !== '' ? simple.text.trim() : textOf(simple);
    const r = kid(node, 'restriction');
    if (!r)
        return undefined;
    restricted();
    const enums = kids(r, 'enumeration').map(e => attr(e, 'value') ?? '');
    const parts = [];
    if (enums.length)
        parts.push('one of: ' + enums.join(', '));
    for (const p of kids(r, 'pattern'))
        parts.push('pattern: ' + (attr(p, 'value') ?? ''));
    const bounds = [['minInclusive', '>= '], ['minExclusive', '> '], ['maxInclusive', '<= '], ['maxExclusive', '< '], ['length', 'length '], ['minLength', 'min length '], ['maxLength', 'max length ']];
    const range = bounds.flatMap(([local, prefix]) => kids(r, local).map(b => prefix + (attr(b, 'value') ?? '')));
    if (range.length)
        parts.push(range.join(', '));
    return parts.join('; ');
}
/** Convert an IDS 1.0 file to SBN (bim.requirements@1). Never throws. */
export function fromIds(source) {
    const notes = new Notes();
    const empty = (message) => ({ sbn: '', diagram: 'ids', report: [...notes.list, { line: 0, kind: 'unsupported', message }] });
    try {
        const text = String(source ?? '');
        if (!text.trim())
            return empty('No IDS found');
        const xml = parseXml(text);
        for (const p of xml.problems)
            notes.unsupported(p.line, p.message);
        const root = xml.root;
        if (!root || root.local !== 'ids')
            return empty(root ? `The file is "${root.name}", not IDS (<ids>)` : 'No IDS found');
        return convertIds(root, notes);
    }
    catch (error) {
        return empty('The file could not be read: ' + (error instanceof Error ? error.message : String(error)));
    }
}
function convertIds(root, notes) {
    const once = new Set();
    const report = (kind, key, line, message) => { if (once.has(key))
        return; once.add(key); notes[kind](line, message); };
    const info = kid(root, 'info');
    const title = oneLine(textOf(kid(info ?? root, 'title'))) || undefined;
    if (!title)
        notes.approximated(info?.line ?? root.line, 'The file has no title; the view is called "Requirements"');
    if (info)
        for (const local of ['copyright', 'version', 'description', 'author', 'date', 'purpose', 'milestone']) {
            const el = kid(info, local);
            if (el && textOf(el))
                notes.dropped(el.line, `The ${local} of the file (${textOf(el).slice(0, 60)}) is not carried: SBN holds only the title`);
        }
    const holder = kid(root, 'specifications');
    const all = holder ? kids(holder, 'specification') : [];
    if (!all.length)
        return { sbn: '', diagram: 'ids', report: [...notes.list, { line: root.line, kind: 'unsupported', message: 'The file has no <specification>' }] };
    const specs = [];
    all.forEach((s, index) => {
        if (specs.length >= MAX_SPECS) {
            notes.dropped(s.line, `Specification ${index + 1} ("${attr(s, 'name') ?? ''}") is not carried: SBN draws at most ${MAX_SPECS} specifications`);
            return;
        }
        const spec = { name: (attr(s, 'name') ?? '').trim(), applicability: [], requirements: [], line: s.line };
        if (!spec.name) {
            spec.name = `Specification ${index + 1}`;
            notes.approximated(s.line, `Specification ${index + 1} has no name; it is called "${spec.name}"`);
        }
        const versions = (attr(s, 'ifcVersion') ?? '').split(/\s+/).filter(Boolean);
        const mapped = versions.map(v => VERSIONS[v]).filter((v) => !!v);
        for (const v of versions)
            if (!VERSIONS[v])
                notes.unsupported(s.line, `The IFC version "${v}" of "${spec.name}" is not one SBN knows (IFC2X3, IFC4, IFC4X3)`);
        if (mapped.length) {
            spec.version = mapped[0];
            if (mapped.length > 1)
                notes.approximated(s.line, `"${spec.name}" is for ${versions.join(' ')}; SBN holds one IFC version, so ${versions[0]} is kept`);
            if (versions[0] === 'IFC4X3_ADD2')
                report('approximated', 'add2', s.line, 'IFC4X3_ADD2 is written as IFC4X3 (SBN has one word for IFC 4.3)');
        }
        else if (!versions.length)
            notes.unsupported(s.line, `"${spec.name}" has no ifcVersion; SBN needs one for a review`);
        const identifier = attr(s, 'identifier');
        if (identifier?.trim())
            spec.identifier = identifier.trim();
        const description = attr(s, 'description');
        if (description?.trim())
            spec.description = description.trim();
        if (attr(s, 'instructions')?.trim())
            notes.dropped(s.line, `The instructions of "${spec.name}" are not carried (SBN has no instructions field)`);
        for (const side of ['applicability', 'requirements']) {
            const part = kid(s, side);
            if (!part)
                continue;
            if (side === 'applicability') {
                const min = attr(part, 'minOccurs'), max = attr(part, 'maxOccurs');
                if ((min !== undefined && min !== '1') || (max !== undefined && max !== 'unbounded'))
                    notes.dropped(part.line, `The applicability of "${spec.name}" has the occurrence ${min ?? '1'} to ${max ?? 'unbounded'}; SBN holds no occurrence for the applicability, so it is read as required`);
            }
            else if (attr(part, 'description')?.trim())
                notes.dropped(part.line, `The description of the requirements of "${spec.name}" is not carried`);
            const list = side === 'applicability' ? spec.applicability : spec.requirements;
            for (const f of part.children) {
                const type = FROM_ELEMENT.get(f.local);
                if (!type) {
                    notes.unsupported(f.line, `The element <${f.name}> inside the ${side} of "${spec.name}" is not an IDS facet and is ignored`);
                    continue;
                }
                if (list.length >= MAX_FACETS) {
                    notes.dropped(f.line, `The ${f.local} facet of "${spec.name}" is not carried: SBN draws at most ${MAX_FACETS} facets on one side of a specification`);
                    continue;
                }
                const restricted = () => report('approximated', 'restriction', f.line, 'An IDS value restriction (enumeration, pattern, range or length) is written as plain text; SBN does not interpret it (further ones are not repeated)');
                const params = {};
                const put = (key, node) => { const v = valueText(node, restricted); if (v !== undefined && v !== '')
                    params[key] = v; };
                if (type === 'entity') {
                    put('name', kid(f, 'name'));
                    put('predefined_type', kid(f, 'predefinedType'));
                }
                else if (type === 'attribute') {
                    put('name', kid(f, 'name'));
                    put('value', kid(f, 'value'));
                }
                else if (type === 'classification') {
                    put('value', kid(f, 'value'));
                    put('system', kid(f, 'system'));
                }
                else if (type === 'property') {
                    put('property_set', kid(f, 'propertySet'));
                    put('name', kid(f, 'baseName'));
                    put('value', kid(f, 'value'));
                    const dt = attr(f, 'dataType');
                    if (dt?.trim())
                        params['data_type'] = dt.trim();
                }
                else if (type === 'material')
                    put('value', kid(f, 'value'));
                else {
                    const inner = kid(f, 'entity');
                    put('entity', kid(inner ?? f, 'name'));
                    if (inner && kid(inner, 'predefinedType'))
                        notes.dropped(inner.line, 'The predefined type inside a part-of facet is not carried (SBN holds the entity name and the relation)');
                    const rel = attr(f, 'relation');
                    if (rel?.trim())
                        params['relation'] = rel.trim();
                }
                if (attr(f, 'instructions')?.trim())
                    report('dropped', 'instructions', f.line, 'The instructions of facets are not carried (SBN has no instructions field; further ones are not repeated)');
                if (attr(f, 'uri')?.trim())
                    report('dropped', 'uri', f.line, 'The uri of facets is not carried (further ones are not repeated)');
                const facet = { type, side: side === 'applicability' ? 'applicability' : 'requirement', params, line: f.line };
                if (side === 'requirements') {
                    const c = (attr(f, 'cardinality') ?? 'required').trim();
                    if (c === 'required' || c === 'optional' || c === 'prohibited')
                        facet.cardinality = c;
                    else {
                        facet.cardinality = 'required';
                        notes.unsupported(f.line, `The cardinality "${c}" is not one of required, optional, prohibited; it is read as required`);
                    }
                }
                else if (attr(f, 'cardinality'))
                    notes.dropped(f.line, 'An applicability facet carries no cardinality in SBN');
                for (const key of PARAMS[type].required)
                    if (!(key in params))
                        notes.approximated(f.line, `The ${f.local} facet of "${spec.name}" has no ${key.replace(/_/g, ' ')}; SBN asks for one (a review reports it)`);
                list.push(facet);
            }
        }
        specs.push(spec);
    });
    // SBN finds a specification by its title, ignoring capital letters: make the titles unique.
    const seen = new Set();
    for (const s of specs) {
        let name = s.name, n = 2;
        while (seen.has(name.toLowerCase().replace(/\s+/g, ' ')))
            name = `${s.name} (${n++})`;
        if (name !== s.name) {
            notes.approximated(s.line, `The name "${s.name}" is used twice; this one is called "${name}"`);
            s.name = name;
        }
        seen.add(name.toLowerCase().replace(/\s+/g, ' '));
    }
    for (const s of specs) {
        s.name = oneLine(s.name);
        if (s.identifier)
            s.identifier = oneLine(s.identifier);
        if (s.description)
            s.description = oneLine(s.description);
        for (const f of [...s.applicability, ...s.requirements])
            for (const k of Object.keys(f.params))
                f.params[k] = oneLine(f.params[k]);
    }
    const out = new Writer(), names = new Names();
    out.line(0, 'version sbnd_v1.00').blank();
    out.line(0, `view ${q(names.fresh(title ?? 'Requirements'))} as ${PROFILE}`);
    if (title)
        out.line(1, 'with').block(2, { title });
    specs.forEach((s, i) => {
        const sid = `S${i + 1}`;
        out.line(1, `element ${q(sid)} as container : ${q(s.name)}`);
        out.line(2, 'with').block(3, { metadata: { [BAG]: { kind: 'spec', ...(s.version ? { ifc_version: s.version } : {}), ...(s.identifier ? { identifier: s.identifier } : {}), ...(s.description ? { description: s.description } : {}) } } });
        let n = 0;
        for (const f of [...s.applicability, ...s.requirements]) {
            out.line(2, `element ${q(`${sid}F${++n}`)} as object`);
            out.line(3, 'with').block(4, { metadata: { [BAG]: { kind: 'facet', side: f.side, facet_type: f.type, ...(f.cardinality ? { cardinality: f.cardinality } : {}), ...f.params } } });
        }
    });
    return { sbn: out.toString(), diagram: 'ids', profile: PROFILE, report: notes.list };
}
// ---------------------------------------------------------------- export
const esc = (v) => v.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/\t/g, '&#9;').replace(/\n/g, '&#10;').replace(/\r/g, '&#13;');
/** Characters XML 1.0 cannot carry are replaced by a space. */
const clean = (v) => v.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g, ' ');
const value = (tag, text, depth) => '    '.repeat(depth) + `<${tag}><simpleValue>${esc(clean(text))}</simpleValue></${tag}>\n`;
/** Export the first bim.requirements@1 view of SBN text as an IDS 1.0 file. Never throws. */
export function toIds(sbn) {
    const notes = new Notes();
    const fail = (message) => ({ text: '', format: 'ids', report: [...notes.list, { line: 0, kind: 'unsupported', message }] });
    try {
        const view = readSbnView(sbn, [PROFILE], { problem: (line, message) => notes.unsupported(line, message) });
        if (!view)
            return fail('Nothing was exported');
        const specs = [];
        let results = 0;
        for (const item of view.items) {
            const kind = field(item, BAG, 'kind');
            if (item.role === 'note') {
                notes.dropped(item.line, 'A note of the drawing is not exported (IDS has no place for it)');
                continue;
            }
            if (item.role === 'container' && kind === 'spec') {
                specs.push(readSpec(item, specs.length + 1, notes));
                continue;
            }
            if (item.role === 'object' && kind === 'result') {
                results++;
                continue;
            }
            notes.unsupported(item.line, `"${item.title ?? item.name}" is not a specification (container, kind spec) or a result; it is not exported`);
        }
        if (results)
            notes.dropped(0, `${results} result${results === 1 ? '' : 's'} not exported: IDS holds requirements only, not the results of a check`);
        if (view.relations)
            notes.dropped(0, `${view.relations} connector${view.relations === 1 ? '' : 's'} not exported`);
        if (!specs.length)
            return fail('The view has no specification to export');
        let title = view.title?.trim();
        if (!title) {
            title = 'Requirements';
            notes.approximated(0, 'The view has no title; IDS needs one, so the file is titled "Requirements"');
        }
        let x = '<?xml version="1.0" encoding="UTF-8"?>\n';
        x += `<ids xmlns="${IDS_NS}" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="${IDS_NS} ${IDS_NS}/1.0/ids.xsd">\n`;
        x += `    <info>\n        <title>${esc(clean(title))}</title>\n    </info>\n    <specifications>\n`;
        for (const s of specs) {
            x += `        <specification name="${esc(clean(s.name))}" ifcVersion="${s.version === 'IFC4X3' ? 'IFC4X3_ADD2' : s.version}"${s.identifier ? ` identifier="${esc(clean(s.identifier))}"` : ''}${s.description ? ` description="${esc(clean(s.description))}"` : ''}>\n`;
            x += '            <applicability minOccurs="1" maxOccurs="unbounded">\n' + facetsXml(s.applicability, 4) + '            </applicability>\n';
            if (s.requirements.length)
                x += '            <requirements>\n' + facetsXml(s.requirements, 4) + '            </requirements>\n';
            x += '        </specification>\n';
        }
        x += '    </specifications>\n</ids>\n';
        return { text: x, format: 'ids', profile: PROFILE, report: notes.list };
    }
    catch (error) {
        return fail('The SBN text could not be exported: ' + (error instanceof Error ? error.message : String(error)));
    }
}
function readSpec(item, index, notes) {
    let name = (item.title ?? '').trim();
    if (!name) {
        name = `Specification ${index}`;
        notes.approximated(item.line, `A specification has no title; IDS needs a name, so it is called "${name}"`);
    }
    const spec = { name, applicability: [], requirements: [], line: item.line };
    const v = field(item, BAG, 'ifc_version');
    if (v === 'IFC2X3' || v === 'IFC4' || v === 'IFC4X3')
        spec.version = v;
    else {
        spec.version = 'IFC4';
        notes.approximated(item.line, v ? `"${name}": "${v}" is not an IFC version SBN knows; IFC4 is written` : `"${name}" has no IFC version; IDS needs one, so IFC4 is written`);
    }
    const identifier = field(item, BAG, 'identifier');
    if (identifier)
        spec.identifier = identifier;
    const description = field(item, BAG, 'description');
    if (description)
        spec.description = description;
    if (field(item, BAG, 'note'))
        notes.dropped(item.line, `The note of "${name}" is not exported (IDS has no place for a drawing note)`);
    for (const c of item.children) {
        if (c.role !== 'object' || field(c, BAG, 'kind') !== 'facet') {
            notes.unsupported(c.line, `"${c.title ?? c.name}" inside "${name}" is not a facet and is not exported`);
            continue;
        }
        const type = field(c, BAG, 'facet_type'), side = field(c, BAG, 'side');
        if (!type || !(type in PARAMS) || (side !== 'applicability' && side !== 'requirement')) {
            notes.unsupported(c.line, `A facet of "${name}" has no usable side or facet type and is not exported`);
            continue;
        }
        const params = {};
        for (const key of PARAMS[type].keys) {
            const val = field(c, BAG, key);
            if (val !== undefined && val !== '')
                params[key] = val;
        }
        const facet = { type, side, params, line: c.line };
        for (const key of [...PARAMS[type].required, ...(type === 'classification' ? ['system'] : [])])
            if (!(key in params))
                notes.approximated(c.line, `The ${type} facet of "${name}" has no ${key.replace(/_/g, ' ')}; IDS needs one, so it is written empty`);
        if (params['data_type'] && params['data_type'] !== params['data_type'].toUpperCase())
            notes.approximated(c.line, `The data type "${params['data_type']}" is written in capital letters, as IDS requires`);
        for (const key of Object.keys((c.meta[BAG] ?? {})))
            if (!['kind', 'side', 'facet_type', 'cardinality', 'note', ...PARAMS[type].keys].includes(key))
                notes.dropped(c.line, `The field "${key}" is not used by a ${type} facet and is not exported`);
        if (c.title?.trim())
            notes.dropped(c.line, `The label "${c.title}" of a facet is not exported (IDS facets have no label)`);
        if (field(c, BAG, 'note'))
            notes.dropped(c.line, 'The note of a facet is not exported (IDS has no place for it)');
        const card = field(c, BAG, 'cardinality');
        if (side === 'requirement') {
            facet.cardinality = card === 'optional' || card === 'prohibited' || card === 'required' ? card : 'required';
            if (!card)
                notes.approximated(c.line, `A requirement facet of "${name}" has no cardinality; IDS defaults to required, so that is written`);
            if (type === 'entity' && facet.cardinality !== 'required') {
                notes.approximated(c.line, `An IDS entity requirement has no cardinality; "${facet.cardinality}" cannot be written, so it is exported as required`);
                facet.cardinality = 'required';
            }
            if (type === 'partof' && facet.cardinality === 'optional') {
                notes.approximated(c.line, 'An IDS part-of requirement is required or prohibited, never optional; "optional" cannot be written, so it is exported as required');
                facet.cardinality = 'required';
            }
        }
        else if (card)
            notes.dropped(c.line, 'A cardinality on an applicability facet is not exported');
        (side === 'applicability' ? spec.applicability : spec.requirements).push(facet);
    }
    return spec;
}
function facetsXml(facets, depth) {
    let x = '';
    const pad = '    '.repeat(depth);
    const ordered = FACET_ORDER.flatMap(t => facets.filter(f => f.type === t));
    for (const f of ordered) {
        const p = f.params, tag = IDS_ELEMENT[f.type];
        const card = f.side === 'requirement' && f.type !== 'entity' ? ` cardinality="${f.cardinality ?? 'required'}"` : '';
        const need = (key, tagName) => value(tagName, p[key] ?? '', depth + 1);
        let inner = '';
        if (f.type === 'entity') {
            inner += need('name', 'name');
            if (p['predefined_type'])
                inner += value('predefinedType', p['predefined_type'], depth + 1);
        }
        else if (f.type === 'attribute') {
            inner += need('name', 'name');
            if (p['value'])
                inner += value('value', p['value'], depth + 1);
        }
        else if (f.type === 'classification') {
            if (p['value'])
                inner += value('value', p['value'], depth + 1);
            inner += need('system', 'system');
        }
        else if (f.type === 'property') {
            inner += need('property_set', 'propertySet') + need('name', 'baseName');
            if (p['value'])
                inner += value('value', p['value'], depth + 1);
        }
        else if (f.type === 'material') {
            if (p['value'])
                inner += value('value', p['value'], depth + 1);
        }
        else
            inner += '    '.repeat(depth + 1) + '<entity>\n' + '    ' + need('entity', 'name') + '    '.repeat(depth + 1) + '</entity>\n';
        const attrs = f.type === 'property' && p['data_type'] ? ` dataType="${esc(clean(p['data_type'].toUpperCase()))}"` : f.type === 'partof' && p['relation'] ? ` relation="${esc(clean(p['relation']))}"` : '';
        const open = `${pad}<${tag}${attrs}${card}>\n`;
        x += open + inner + `${pad}</${tag}>\n`;
    }
    return x;
}
//# sourceMappingURL=ids.js.map