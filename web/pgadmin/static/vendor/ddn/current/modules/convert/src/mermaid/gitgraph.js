// Mermaid gitGraph → DDN git history (git.history@1): commits in source order, one lane per branch, branch-off / merge / cherry-pick arrows, tags.
import { Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'git.history@1';
/** Read `key: value` pairs, where a value is a "quoted string" or a single word. */
function attributes(text) {
    const found = new Map();
    const pattern = /(\w+)\s*:\s*(?:"([^"]*)"|'([^']*)'|([^\s"']+))/g;
    let m;
    while ((m = pattern.exec(text)))
        found.set(m[1].toLowerCase(), m[2] ?? m[3] ?? m[4] ?? '');
    return found;
}
export function gitGraph(lines, title, notes) {
    const first = lines[0];
    const header = /^gitgraph\s*(?:(LR|TB|BT)\s*)?:?\s*$/i.exec(first?.text.trim() ?? '');
    if (header?.[1] && header[1].toUpperCase() !== 'LR')
        notes.approximated(first.n, `Direction ${header[1].toUpperCase()} not carried: DDN draws git history left to right`);
    const commits = [], arrows = [], names = new Names();
    const viewName = names.fresh(title ?? 'Git history');
    const branches = new Map([['main', { name: 'main', line: 0 }]]);
    let current = branches.get('main'), counter = 0;
    const byId = new Map();
    const tip = (b) => b.head ?? b.base;
    const add = (b, id, label, tag, line) => {
        const shown = id ?? label;
        if (!id)
            notes.approximated(line, `${label}: Mermaid gives this commit a generated id, so DDN names it "${shown}"`);
        const commit = { name: names.fresh(shown), title: shown, branch: b.name, ...(tag ? { tag } : {}), line };
        if (!b.head && b.base)
            arrows.push({ from: b.base, to: commit.name, line });
        b.head = commit.name;
        commits.push(commit);
        if (id)
            byId.set(id, commit);
        return commit;
    };
    const switchTo = (name, line) => {
        const target = branches.get(name);
        if (target)
            current = target;
        else
            notes.unsupported(line, `Branch "${name}" does not exist, so the checkout was ignored`);
    };
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^commit\b(.*)$/i.exec(t))) {
            const a = attributes(m[1]);
            const type = a.get('type');
            if (type && type.toUpperCase() !== 'NORMAL')
                notes.dropped(n, `Commit type ${type} not carried (DDN draws every commit alike)`);
            if (a.has('msg'))
                notes.dropped(n, 'Commit message (msg) not carried');
            counter++;
            add(current, a.get('id'), `Commit ${counter}`, a.get('tag'), n);
        }
        else if ((m = /^branch\s+("[^"]+"|\S+)(.*)$/i.exec(t))) {
            const name = m[1].replace(/^"|"$/g, '');
            if (branches.has(name)) {
                notes.unsupported(n, `Branch "${name}" already exists`);
                continue;
            }
            if (/\border\s*:/i.test(m[2]))
                notes.dropped(n, `Branch order of "${name}" not carried: lanes follow first appearance`);
            const base = tip(current);
            const branch = { name, line: n, ...(base ? { base } : {}) };
            branches.set(name, branch);
            current = branch;
        }
        else if ((m = /^(?:checkout|switch)\s+("[^"]+"|\S+)\s*$/i.exec(t)))
            switchTo(m[1].replace(/^"|"$/g, ''), n);
        else if ((m = /^merge\s+("[^"]+"|\S+)(.*)$/i.exec(t))) {
            const name = m[1].replace(/^"|"$/g, ''), a = attributes(m[2]), source = branches.get(name);
            const type = a.get('type');
            if (type && type.toUpperCase() !== 'NORMAL')
                notes.dropped(n, `Merge type ${type} not carried`);
            if (!source) {
                notes.unsupported(n, `Cannot merge: branch "${name}" does not exist`);
                continue;
            }
            if (source === current) {
                notes.unsupported(n, `Cannot merge branch "${name}" into itself`);
                continue;
            }
            const from = tip(source);
            if (!from) {
                notes.unsupported(n, `Cannot merge: branch "${name}" has no commits`);
                continue;
            }
            const before = current.head, base = current.base;
            const commit = add(current, a.get('id'), `Merge ${name} into ${current.name}`, a.get('tag'), n);
            // The first parent is the previous commit on the lane (drawn by DDN); only a different second parent needs an arrow.
            const firstParent = before ?? base;
            if (from !== firstParent)
                arrows.push({ from, to: commit.name, line: n });
        }
        else if ((m = /^cherry-pick\b(.*)$/i.exec(t))) {
            const a = attributes(m[1]), id = a.get('id'), source = id ? byId.get(id) : undefined;
            if (!source) {
                notes.unsupported(n, `Cannot cherry-pick: commit "${id ?? ''}" not found`);
                continue;
            }
            if (a.has('parent'))
                notes.dropped(n, 'Cherry-pick parent not carried');
            const commit = add(current, undefined, `cherry-pick: ${source.title}`, a.get('tag') ?? `cherry-pick: ${source.title}`, n);
            arrows.push({ from: source.name, to: commit.name, line: n });
        }
        else if (/^(accTitle|accDescr)\b/.test(t))
            notes.dropped(n, `"${t.split(/[\s:]/)[0]}" not carried`);
        else
            notes.unsupported(n, 'Statement not understood: ' + t);
    }
    for (const b of branches.values())
        if (!b.head && b.name !== 'main')
            notes.approximated(b.line, `Branch "${b.name}" has no commits, so DDN draws no lane for it`);
    if (!commits.length)
        return { ddn: '', diagram: 'gitGraph', report: [...notes.list, { line: first?.n ?? 0, kind: 'unsupported', message: 'The gitGraph has no commits, so there is nothing to draw' }] };
    const out = new Writer();
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    for (const c of commits) {
        out.line(1, `element ${q(c.name)} as object` + (c.title !== c.name ? ' : ' + q(c.title) : ''));
        if (c.branch !== 'main' || c.tag)
            out.line(2, 'with').block(3, { metadata: { x_git: { ...(c.branch !== 'main' ? { branch: c.branch } : {}), ...(c.tag ? { tag: c.tag } : {}) } } });
    }
    for (const a of arrows)
        out.line(1, `connect ${q(a.from)} to ${q(a.to)} as assoc`);
    return { ddn: out.toString(), diagram: 'gitGraph', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=gitgraph.js.map