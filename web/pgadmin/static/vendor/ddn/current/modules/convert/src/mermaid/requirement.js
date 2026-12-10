// Mermaid requirementDiagram → DDN SysML requirements diagram (sysml.requirements@1).
import { label, Names, Notes, q, unquote, Writer } from '../common.js';
const PROFILE = 'sysml.requirements@1';
const KINDS = {
    requirement: 'Requirement', functionalrequirement: 'Functional requirement', performancerequirement: 'Performance requirement',
    interfacerequirement: 'Interface requirement', physicalrequirement: 'Physical requirement', designconstraint: 'Design constraint',
};
const RELATIONS = {
    contains: 'sysml.composition', copies: 'sysml.copy', derives: 'sysml.derive', satisfies: 'sysml.satisfy',
    verifies: 'sysml.verify', refines: 'sysml.refine', traces: 'sysml.trace',
};
export function requirement(lines, title, notes) {
    const items = new Map(), links = [];
    let open, direction;
    const NAME = '("[^"]*"|[^\\s{}<>-][^\\s{}<>]*?)';
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if (open) {
            if (t === '}') {
                open = undefined;
                continue;
            }
            if ((m = /^(\w+)\s*:\s*(.*)$/.exec(t))) {
                const key = m[1].toLowerCase();
                if (!['id', 'text', 'risk', 'verifymethod', 'type', 'docref'].includes(key)) {
                    notes.unsupported(n, `${open.id}: property "${m[1]}" is not a Mermaid requirement property`);
                    continue;
                }
                open.fields.set(key, label(m[2]));
                continue;
            }
            notes.unsupported(n, 'Property not understood: ' + t);
            continue;
        }
        if ((m = new RegExp(`^(requirement|functionalRequirement|performanceRequirement|interfaceRequirement|physicalRequirement|designConstraint|element)\\s+${NAME}\\s*(?::::\\w+)?\\s*\\{$`, 'i').exec(t))) {
            const id = unquote(m[2]), kind = m[1].toLowerCase();
            if (items.has(id))
                notes.unsupported(n, `"${id}" is defined twice; the later definition is ignored`);
            const item = { id, requirement: kind !== 'element', kind: KINDS[kind] ?? '', fields: new Map(), line: n };
            if (!items.has(id))
                items.set(id, item);
            open = items.has(id) && items.get(id) === item ? item : { ...item };
            continue;
        }
        if ((m = new RegExp(`^${NAME}\\s*-\\s*(\\w+)\\s*->\\s*${NAME}$`).exec(t))) {
            links.push({ from: unquote(m[1]), to: unquote(m[3]), type: m[2].toLowerCase(), line: n });
            continue;
        }
        if ((m = new RegExp(`^${NAME}\\s*<-\\s*(\\w+)\\s*-\\s*${NAME}$`).exec(t))) {
            links.push({ from: unquote(m[3]), to: unquote(m[1]), type: m[2].toLowerCase(), line: n });
            continue;
        }
        if ((m = /^direction\s+(TB|TD|BT|LR|RL)$/i.exec(t))) {
            direction = m[1].toUpperCase();
            continue;
        }
        if (/^(classDef|class|style|accTitle|accDescr)\b/.test(t) || /:::/.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" not carried`);
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (open)
        notes.unsupported(0, `"${open.id}" is not closed with "}"`);
    // Relations: unknown types and missing endpoints are reported; endpoints that were never defined are not invented.
    const good = [];
    for (const l of links) {
        if (!RELATIONS[l.type]) {
            notes.unsupported(l.line, `Relation "${l.type}" is not one of contains, copies, derives, satisfies, verifies, refines, traces`);
            continue;
        }
        const a = items.get(l.from), b = items.get(l.to);
        if (!a || !b) {
            notes.unsupported(l.line, `${l.from} - ${l.type} -> ${l.to}: "${!a ? l.from : l.to}" is not defined as a requirement or element`);
            continue;
        }
        if (l.from === l.to) {
            notes.unsupported(l.line, `${l.from} - ${l.type} -> ${l.to}: a relation to itself cannot be drawn`);
            continue;
        }
        good.push(l);
    }
    // Roles: DDN lets only a verification case be the source of a verify relation.
    const role = new Map();
    for (const item of items.values())
        role.set(item.id, item.requirement ? 'req.requirement' : 'req.implementation');
    const final = [];
    for (const l of good) {
        const from = items.get(l.from);
        if (l.type === 'verifies') {
            if (from.requirement) {
                notes.unsupported(l.line, `${l.from} - verifies -> ${l.to}: DDN allows only a verification case to verify, and ${l.from} is a requirement`);
                continue;
            }
            if (role.get(l.from) !== 'req.test')
                notes.approximated(l.line, `${l.from} is drawn as a verification case because it verifies ${l.to} (DDN allows only a verification case to verify)`);
            role.set(l.from, 'req.test');
        }
        if (l.type === 'satisfies' && from.requirement) {
            notes.unsupported(l.line, `${l.from} - satisfies -> ${l.to}: DDN allows only a design element to satisfy, and ${l.from} is a requirement`);
            continue;
        }
        final.push(l);
    }
    for (const l of final)
        if (l.type === 'satisfies' && role.get(l.from) === 'req.test') {
            notes.unsupported(l.line, `${l.from} both verifies and satisfies; DDN gives an element one role`);
        }
    const usable = final.filter(l => !(l.type === 'satisfies' && role.get(l.from) === 'req.test'));
    const names = new Names(), out = new Writer();
    if (!items.size)
        return { ddn: '', diagram: 'requirementDiagram', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The requirement diagram defines nothing to convert' }] };
    const viewName = names.fresh(title ?? 'Requirements');
    const ids = new Map([...items.keys()].map(id => [id, names.name(id)]));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    const layout = direction ? { TB: 'down', TD: 'down', BT: 'up', LR: 'right', RL: 'left' }[direction] : undefined;
    if (layout)
        out.line(1, 'with').block(2, { layout: { direction: layout } });
    const codes = new Set();
    for (const item of items.values()) {
        const name = ids.get(item.id), r = role.get(item.id);
        out.line(1, `element ${q(name)} as ${r}`);
        const detail = [];
        const f = item.fields;
        if (item.requirement) {
            const risk = f.get('risk'), method = f.get('verifymethod');
            if (risk)
                detail.push('Risk: ' + risk);
            if (method)
                detail.push('Verification method: ' + method);
            if (risk || method)
                notes.approximated(item.line, `${item.id}: risk and verification method are kept in the element's description (DDN has no property for them)`);
        }
        else {
            const type = f.get('type'), docref = f.get('docref');
            if (type)
                detail.push('Type: ' + type);
            if (docref)
                detail.push('Document reference: ' + docref);
            if (type || docref)
                notes.approximated(item.line, `${item.id}: type and document reference are kept in the element's description (DDN has no property for them)`);
        }
        const code = f.get('id'), body = f.get('text');
        const block = {};
        if (item.requirement) {
            if (item.kind && item.kind !== 'Requirement')
                notes.approximated(item.line, `${item.id}: ${item.kind} is drawn as a plain requirement; the kind is kept as the stereotype`);
            if (!code || !body)
                notes.unsupported(item.line, `${item.id}: ${!code ? 'id' : 'text'} is missing; DDN requires every requirement to have a code and text`);
            else if (codes.has(code))
                notes.unsupported(item.line, `${item.id}: the id "${code}" is already used by another requirement; DDN requires unique codes`);
            if (code && body && !codes.has(code)) {
                codes.add(code);
                block['x_diagram'] = { code, text: body, ...(item.kind && item.kind !== 'Requirement' ? { stereotype: item.kind } : {}) };
            }
        }
        else if (code || body)
            notes.dropped(item.line, `${item.id}: an element's id/text are not Mermaid element properties and were ignored`);
        if (detail.length || Object.keys(block).length) {
            out.line(2, 'with');
            if (detail.length)
                out.line(3, `description ${q(detail.join('. '))}`);
            if (Object.keys(block).length)
                out.line(3, 'metadata').block(4, block);
        }
    }
    for (const l of usable)
        out.line(1, `connect ${q(ids.get(l.from))} to ${q(ids.get(l.to))} as ${RELATIONS[l.type]}`);
    return { ddn: out.toString(), diagram: 'requirementDiagram', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=requirement.js.map