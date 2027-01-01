/**
 * role.resp@1 (catalogue C119): the table, the counts, the lists and the checks of one role and responsibility record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: roles (containers with x_role purpose and note), responsibilities (objects with x_role decision, process, asset and note) and the assignments, which are connectors
 * (assoc) from a role to a responsibility that carry one RACI letter (R, A, C or I) and an optional note. A record states what was written: the only derived values are the counts (of roles, responsibilities and
 * assignments, of the letters each role holds, of the responsibilities each role holds) and three plain checks on a responsibility: "no A", "2 A" (or any other number of roles holding A) and "no R". Nothing judges a
 * person, a role or a design, and no two relations are treated as one: each assignment keeps its own letter. The rules are in standard/codex/ROLE-RESP-RULES.md.
 */
export const ROLE_KIND = 'role', RESPONSIBILITY_KIND = 'responsibility', ASSIGN_KIND = 'assign';
/** The four letters, in the order a cell and a count draw them. */
export const ROLE_LETTERS = ['R', 'A', 'C', 'I'];
/** The four fixed decision-right words. */
export const ROLE_DECISIONS = ['decides', 'approves', 'recommends', 'informed'];
/** At most this many roles and responsibilities are drawn; a larger record is an error and the rest is listed, not drawn. */
export const ROLE_MAX_ROLES = 12, ROLE_MAX_RESPONSIBILITIES = 40;
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
const written = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const missing = (v) => written(v) === '';
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 roles, 4 responsibilities, 10 assignments" ("1 role", "1 responsibility", "1 assignment"). */
export const roleCaption = (roles, responsibilities, assignments) => `${plural(roles, 'role', 'roles')}, ${plural(responsibilities, 'responsibility', 'responsibilities')}, ${plural(assignments, 'assignment', 'assignments')}`;
/** The checks of one responsibility from the number of roles that hold A and the number that hold R: "no A" or "n A" (n above 1), then "no R". */
export const roleChecks = (holdA, holdR) => [...(holdA === 0 ? ['no A'] : holdA > 1 ? [`${holdA} A`] : []), ...(holdR === 0 ? ['no R'] : [])];
export function computeRoleResp(rolesIn, respIn, linksIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const roleKeys = new Set(rolesIn.map(c => c.key)), respKeys = new Set(respIn.map(o => o.key));
    const notDrawn = [], notResp = new Set();
    for (const c of rolesIn) {
        const kind = clean(c.kind);
        if (kind && kind !== ROLE_KIND)
            add('SBN-ROLE-KIND', 'A role kind must be role', c.key, true);
    }
    for (const o of respIn) {
        const kind = clean(o.kind);
        if (kind && kind !== RESPONSIBILITY_KIND) {
            add('SBN-ROLE-KIND', 'A responsibility kind must be responsibility', o.key, true);
            notResp.add(o.key);
            notDrawn.push(`${clean(o.title) || 'Untitled'}, kind ${kind}: not a responsibility, not counted`);
        }
    }
    // Nothing is written inside a role or inside a responsibility (errors, flagged once); what is written inside is still counted as what it is.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-ROLE-OUTSIDE', message, k, true);
    } };
    for (const c of rolesIn)
        for (const m of c.members)
            if (roleKeys.has(m))
                flag(m, 'No role inside a role');
            else if (respKeys.has(m))
                flag(m, 'No responsibility inside a role');
    for (const o of respIn)
        for (const m of o.members ?? [])
            if (roleKeys.has(m) || respKeys.has(m))
                flag(m, 'No element inside a responsibility');
    // The roles and responsibilities that are drawn: the first ROLE_MAX_ROLES roles and ROLE_MAX_RESPONSIBILITIES responsibilities, in the order written.
    const roleTitles = [], roleTitleSeen = new Set();
    let roleNo = 0;
    const drawnRoles = [];
    for (const c of rolesIn) {
        roleNo++;
        const raw = clean(c.title), id = same(raw), title = raw || `Role ${roleNo}`;
        if (!raw)
            add('SBN-ROLE-ROLE', 'This role has no title', c.key, false, true);
        else if (roleTitleSeen.has(id))
            add('SBN-ROLE-DUPLICATE', `Two roles have the same title: ${raw}`, c.key);
        else
            roleTitleSeen.add(id);
        roleTitles.push(title);
        if (drawnRoles.length < ROLE_MAX_ROLES)
            drawnRoles.push({ c, title, index: drawnRoles.length });
        else
            notDrawn.push(`${title}, role number ${roleNo}: beyond the ${ROLE_MAX_ROLES} roles drawn, not drawn`);
    }
    if (rolesIn.length > ROLE_MAX_ROLES)
        add('SBN-ROLE-LIMIT', `At most ${ROLE_MAX_ROLES} roles are drawn; ${rolesIn.length} are written`, undefined, true);
    const respTitleSeen = new Set();
    let respNo = 0;
    const drawnResp = [];
    let respWritten = 0;
    for (const o of respIn) {
        if (notResp.has(o.key))
            continue;
        respNo++;
        respWritten++;
        const raw = clean(o.title), id = same(raw), title = raw || `Responsibility ${respNo}`;
        if (!raw)
            add('SBN-ROLE-RESPONSIBILITY', 'This responsibility has no title', o.key, false, true);
        else if (respTitleSeen.has(id))
            add('SBN-ROLE-DUPLICATE', `Two responsibilities have the same title: ${raw}`, o.key);
        else
            respTitleSeen.add(id);
        let decision = '';
        if (!missing(o.decision)) {
            const word = same(written(o.decision));
            if (ROLE_DECISIONS.includes(word))
                decision = word;
            else {
                add('SBN-ROLE-DECISION', `The decision right must be one of ${ROLE_DECISIONS.join(', ')}, not ${written(o.decision)}`, o.key, true);
                decision = `not read: ${written(o.decision)}`;
            }
        }
        if (drawnResp.length < ROLE_MAX_RESPONSIBILITIES)
            drawnResp.push({ o, title, decision, index: drawnResp.length });
        else
            notDrawn.push(`${title}, responsibility number ${respNo}: beyond the ${ROLE_MAX_RESPONSIBILITIES} responsibilities drawn, not drawn`);
    }
    if (respWritten > ROLE_MAX_RESPONSIBILITIES)
        add('SBN-ROLE-LIMIT', `At most ${ROLE_MAX_RESPONSIBILITIES} responsibilities are drawn; ${respWritten} are written`, undefined, true);
    const roleAt = new Map(drawnRoles.map(r => [r.c.key, r])), respAt = new Map(drawnResp.map(r => [r.o.key, r]));
    const roleName = (k) => roleTitles[rolesIn.findIndex(c => c.key === k)] ?? '';
    const respName = (k) => { const o = respIn.find(x => x.key === k); return o ? clean(o.title) || 'Untitled' : ''; };
    // The assignments: from a role to a responsibility, one letter each. held[role][responsibility] is the set of letters.
    const held = new Map(), notes = [];
    const slot = (r, p) => { const k = r + '\0' + p; let s = held.get(k); if (!s) {
        s = new Set();
        held.set(k, s);
    } return s; };
    const linkNotes = [];
    for (const l of linksIn) {
        const kind = clean(l.kind), a = roleKeys.has(l.from), b = respKeys.has(l.to);
        const ends = `${roleName(l.from) || respName(l.from) || 'Untitled'} to ${respName(l.to) || roleName(l.to) || 'Untitled'}`;
        const detail = `${ends}${missing(l.raci) ? '' : ', letter ' + written(l.raci)}${clean(l.note) ? ', note ' + clean(l.note) : ''}`;
        if (kind && kind !== ASSIGN_KIND) {
            add('SBN-ROLE-KIND', 'An assignment kind must be assign', l.key, true);
            notDrawn.push(`${detail}: kind ${kind}, not an assignment, not counted`);
            continue;
        }
        if (!a || !b || notResp.has(l.to)) {
            add('SBN-ROLE-LINK', 'An assignment must go from a role to a responsibility', l.key, true);
            notDrawn.push(`${detail}: not from a role to a responsibility, not counted`);
            continue;
        }
        const letter = written(l.raci).toUpperCase();
        if (!letter) {
            add('SBN-ROLE-LINK', 'This assignment has no letter (R, A, C or I)', l.key, false, true);
            notDrawn.push(`${detail}: no letter written, not counted`);
            continue;
        }
        if (!ROLE_LETTERS.includes(letter) || written(l.raci).length !== 1) {
            add('SBN-ROLE-LINK', `The letter must be one of ${ROLE_LETTERS.join(', ')}, not ${written(l.raci)}`, l.key, true);
            notDrawn.push(`${detail}: letter not read, not counted`);
            continue;
        }
        const r = roleAt.get(l.from), p = respAt.get(l.to);
        if (!r || !p) {
            notDrawn.push(`${detail}: its role or its responsibility is not drawn, not counted`);
            continue;
        }
        const s = slot(l.from, l.to);
        if (s.has(letter))
            add('SBN-ROLE-DUPLICATE', `${roleName(l.from)} holds ${letter} on ${respName(l.to)} twice`, l.key);
        else
            s.add(letter);
        if (clean(l.note))
            linkNotes.push({ role: r.index, resp: p.index, text: `${r.title}, ${p.title} (${letter}): ${clean(l.note)}` });
    }
    const lettersOf = (r, p) => ROLE_LETTERS.filter(x => held.get(r + '\0' + p)?.has(x)).join(' ');
    // The table, the checks, the columns and the counts.
    const rows = [], roleCols = drawnRoles.map(r => ({ title: r.title, purpose: clean(r.c.purpose), key: r.c.key, cards: [] }));
    let assignments = 0;
    for (const p of drawnResp) {
        const cells = drawnRoles.map(r => lettersOf(r.c.key, p.o.key));
        const holdA = drawnRoles.filter(r => held.get(r.c.key + '\0' + p.o.key)?.has('A')).length, holdR = drawnRoles.filter(r => held.get(r.c.key + '\0' + p.o.key)?.has('R')).length;
        const checks = roleChecks(holdA, holdR);
        for (const c of checks)
            add('SBN-ROLE-RACI', `${p.title}: ${c}`, p.o.key);
        assignments += cells.reduce((n, c) => n + (c ? c.split(' ').length : 0), 0);
        rows.push({ title: p.title, decision: p.decision, cells, checks: checks.join(', ') });
        drawnRoles.forEach((r, k) => { if (cells[k])
            roleCols[k].cards.push({ title: p.title, letters: cells[k], decision: p.decision }); });
    }
    const counts = drawnRoles.map((r, k) => ({ title: r.title, counts: ROLE_LETTERS.map(x => drawnResp.filter(p => held.get(r.c.key + '\0' + p.o.key)?.has(x)).length), held: roleCols[k].cards.length }));
    for (const [k, r] of drawnRoles.entries())
        if (!roleCols[k].cards.length)
            add('SBN-ROLE-EMPTY', 'No assignment for this role', r.c.key);
    if (!rolesIn.length)
        add('SBN-ROLE-EMPTY', 'No role is written');
    if (!respWritten)
        add('SBN-ROLE-EMPTY', 'No responsibility is written');
    // The lists: the links to processes and assets, and the notes.
    const references = [];
    for (const p of drawnResp) {
        const process = clean(p.o.process), asset = clean(p.o.asset);
        if (process || asset)
            references.push(`${p.title}: ${[process ? 'Process: ' + process : '', asset ? 'Asset: ' + asset : ''].filter(Boolean).join('. ')}`);
    }
    for (const r of drawnRoles) {
        const n = clean(r.c.note);
        if (n)
            notes.push(`${r.title}: ${n}`);
    }
    for (const p of drawnResp) {
        const n = clean(p.o.note);
        if (n)
            notes.push(`${p.title}: ${n}`);
    }
    notes.push(...linkNotes.sort((a, b) => a.role - b.role || a.resp - b.resp).map(n => n.text));
    return { roles: roleCols, rows, counts, roleCount: drawnRoles.length, responsibilityCount: drawnResp.length, assignmentCount: assignments, references, notes, notDrawn, issues };
}
//# sourceMappingURL=role-resp.js.map