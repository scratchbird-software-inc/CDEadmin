/**
 * rbac.record@1 (new catalogue entry C158): the roles, the resources, the grants, the matrix placement, the numbers, the caption and the checks of one role-based access record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options rbac_record, rbac_scope and rbac_note, and the objects with x_rbac (kind, id, holders, inherits, role, resource, actions, effect, note). The record only writes down
 * what the author wrote: it never evaluates, grants, enforces or tests access, never resolves an inheritance into permissions and never judges whether the arrangement is safe. The only derived values are the matrix placement
 * (a grant goes to the cell of its matched role and resource), the numbers R1 and S1 and the caption. The rules are in standard/codex/RBAC-RULES.md.
 */
import { pmClean as clean, pmList, pmSame } from './pm.js';
export const RBAC_KINDS = ['role', 'resource', 'grant'];
export const RBAC_ACTIONS = ['read', 'write', 'delete', 'admin', 'approve', 'none'];
export const RBAC_EFFECTS = ['allow', 'deny'];
export function computeRbac(inputs, options) {
    const problems = [], record = clean(options.record), scope = clean(options.scope), others = [], rs = [], ss = [], gs = [];
    if (!record)
        problems.push({ code: 'DDN-RBAC-RECORD', message: 'No record name is written (rbac_record)', incomplete: true });
    for (const s of inputs) {
        const k = clean(s.kind);
        if (k === 'role')
            rs.push(s);
        else if (k === 'resource')
            ss.push(s);
        else if (k === 'grant')
            gs.push(s);
        else {
            problems.push({ code: 'DDN-RBAC-KIND', message: k ? `The kind "${k}" is not one of role, resource, grant` : 'This element has no kind: write x_rbac.kind role, resource or grant', key: s.key, ...(k ? { error: true } : { incomplete: true }) });
            others.push({ key: s.key, title: clean(s.title), kind: k });
        }
    }
    const names = rs.map(s => pmSame(clean(s.title))), things = ss.map(s => pmSame(clean(s.title))), at = (list, text) => text ? list.indexOf(pmSame(text)) : -1;
    const dup = (list, items, what) => list.forEach((n, i) => { if (n && list.indexOf(n) < i)
        problems.push({ code: 'DDN-RBAC-DUPLICATE', message: `Two ${what}s have the title "${clean(items[i].title)}"`, key: items[i].key }); });
    dup(names, rs, 'role');
    dup(things, ss, 'resource');
    const edges = rs.map(() => new Set());
    const roles = rs.map((s, i) => {
        const holders = pmList(s.holders), title = clean(s.title);
        if (!holders.length)
            problems.push({ code: 'DDN-RBAC-HOLDERS', message: `The role "${title}" has no holders`, key: s.key });
        const inherits = pmList(s.inherits).map(t => {
            const j = at(names, t);
            if (j < 0) {
                problems.push({ code: 'DDN-RBAC-INHERIT', message: `The inherited role "${t}" matches no role`, key: s.key });
                return t;
            }
            if (j === i)
                problems.push({ code: 'DDN-RBAC-INHERIT', message: `The role "${title}" inherits from itself`, key: s.key });
            else
                edges[i].add(j);
            return clean(rs[j].title);
        });
        return { key: s.key, number: i + 1, title, id: clean(s.id), holders, inherits, note: clean(s.note) };
    });
    // A cycle among written roles is reported once: for the first role (in the order written) of each group of roles that all reach each other.
    const reach = rs.map((_, i) => { const seen = new Set(), todo = [...edges[i]]; while (todo.length) {
        const j = todo.pop();
        if (!seen.has(j)) {
            seen.add(j);
            todo.push(...edges[j]);
        }
    } return seen; });
    const done = new Set();
    rs.forEach((_, i) => {
        if (done.has(i) || !reach[i].has(i))
            return;
        const group = rs.map((_, j) => j).filter(j => j === i || (reach[i].has(j) && reach[j].has(i)));
        group.forEach(j => done.add(j));
        problems.push({ code: 'DDN-RBAC-INHERIT', message: `These roles inherit from each other in a cycle: ${group.map(j => clean(rs[j].title)).join(', ')}`, key: rs[i].key });
    });
    const resources = ss.map((s, i) => ({ key: s.key, number: i + 1, title: clean(s.title), id: clean(s.id), note: clean(s.note) }));
    const seen = new Map();
    let allow = 0, deny = 0;
    const grants = gs.map((s) => {
        const p = (code, message, extra = {}) => problems.push({ code, message, key: s.key, ...extra });
        const role = clean(s.role), resource = clean(s.resource), actions = pmList(s.actions), effect = clean(s.effect) || 'allow', roleAt = at(names, role), resourceAt = at(things, resource);
        if (!RBAC_EFFECTS.includes(effect))
            p('DDN-RBAC-EFFECT', `The effect "${effect}" is not one of ${RBAC_EFFECTS.join(', ')}`, { error: true });
        else if (effect === 'deny')
            deny++;
        else
            allow++;
        for (const a of actions)
            if (!RBAC_ACTIONS.includes(a))
                p('DDN-RBAC-ACTION', `The action "${a}" is not one of ${RBAC_ACTIONS.join(', ')}`, { error: true });
        if (!actions.length)
            p('DDN-RBAC-ACTION', 'This grant has no action');
        else if (actions.includes('none') && actions.length > 1)
            p('DDN-RBAC-ACTION', 'The action none is written with another action');
        if (roleAt < 0)
            p('DDN-RBAC-ROLE', role ? `The role "${role}" matches no role` : 'This grant names no role');
        if (resourceAt < 0)
            p('DDN-RBAC-RESOURCE', resource ? `The resource "${resource}" matches no resource` : 'This grant names no resource');
        if (roleAt >= 0 && resourceAt >= 0 && (effect === 'allow' || effect === 'deny'))
            for (const a of new Set(actions)) {
                const id = `${roleAt}:${resourceAt}:${a}`, have = seen.get(id) ?? new Set(), other = effect === 'allow' ? 'deny' : 'allow';
                if (have.has(other) && !have.has(effect))
                    p('DDN-RBAC-CONFLICT', `The role "${clean(rs[roleAt].title)}" on "${clean(ss[resourceAt].title)}" is recorded both allow and deny for ${a}`);
                have.add(effect);
                seen.set(id, have);
            }
        return { key: s.key, title: clean(s.title), role, resource, actions, effect, note: clean(s.note), roleAt, resourceAt };
    });
    if (!roles.length)
        problems.push({ code: 'DDN-RBAC-EMPTY', message: 'No role is written' });
    return { record, scope, roles, resources, grants, others, allow, deny, holders: roles.reduce((n, r) => n + r.holders.length, 0), problems };
}
/** "5 roles, 5 resources, 12 grants: 9 allow, 3 deny; 7 holders written": the singular words for one ("1 role", "1 resource", "1 grant", "1 holder written"); both counts of the effects are always written. */
export function rbacCaption(r) {
    const n = (c, one, many) => `${c} ${c === 1 ? one : many}`;
    return `${n(r.roles.length, 'role', 'roles')}, ${n(r.resources.length, 'resource', 'resources')}, ${n(r.grants.length, 'grant', 'grants')}: ${r.allow} allow, ${r.deny} deny; ${n(r.holders, 'holder', 'holders')} written`;
}
//# sourceMappingURL=rbac.js.map