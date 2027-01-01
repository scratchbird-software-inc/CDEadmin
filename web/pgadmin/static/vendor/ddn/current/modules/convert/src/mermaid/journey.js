// Mermaid journey → SBN journey map (panels.journey@1): sections become phase columns, tasks become the actions lane,
// and each phase gets one emotion value (1..5) from the task scores.
import { label, Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'panels.journey@1';
export function journey(lines, title, notes) {
    const phases = [], loose = [];
    let heading = title, current;
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title\s+(.*)$/i.exec(t))) {
            heading = label(m[1]);
            continue;
        }
        if ((m = /^section\s+(.*)$/i.exec(t))) {
            current = { title: label(m[1]), tasks: [], line: n };
            phases.push(current);
            continue;
        }
        if (/^(accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/[\s:]/)[0]}" not carried`);
            continue;
        }
        const parts = t.split(':').map(s => s.trim());
        const score = Number(parts[1]);
        if (parts.length < 2 || !parts[0] || parts[1] === '' || !Number.isFinite(score)) {
            notes.unsupported(n, 'Task needs "name: score: actors": ' + t);
            continue;
        }
        if (score < 1 || score > 5) {
            notes.unsupported(n, `Task "${parts[0]}" has score ${score}; SBN journey values run from 1 to 5, so the task was left out`);
            continue;
        }
        const task = { text: label(parts[0]), score, actors: (parts[2] ?? '').split(',').map(label).filter(Boolean), line: n };
        if (parts.length > 3)
            notes.unsupported(n, `Extra text after the actors not carried: ${parts.slice(3).join(':')}`);
        if (current)
            current.tasks.push(task);
        else
            loose.push(task);
    }
    if (loose.length)
        phases.unshift({ title: '', tasks: loose, line: loose[0].line });
    const filled = phases.filter(p => p.tasks.length);
    for (const p of phases)
        if (!p.tasks.length)
            notes.dropped(p.line, `Section "${p.title}" has no tasks, so no phase was made for it`);
    const total = filled.reduce((sum, p) => sum + p.tasks.length, 0);
    if (!total)
        return { sbn: '', diagram: 'journey', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The journey has no tasks, so there is nothing to draw' }] };
    // A phase is a section; a diagram with fewer than two sections uses each task as its own phase so the scores stay exact.
    let columns = filled;
    if (filled.length < 2) {
        columns = filled.flatMap(p => p.tasks).map(task => ({ title: task.text, tasks: [task], line: task.line }));
        if (filled[0]?.title)
            notes.dropped(filled[0].line, `Section "${filled[0].title}" not carried: each task is drawn as its own phase`);
    }
    if (columns.length < 2 || columns.length > 8) {
        const why = columns.length < 2 ? 'an SBN journey map needs at least 2 phases (sections), and this one has 1 task' : `an SBN journey map has 2 to 8 phases, and this one has ${columns.length}`;
        return { sbn: '', diagram: 'journey', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: `The journey cannot be drawn: ${why}` }] };
    }
    if (loose.length && filled.length > 1)
        notes.approximated(loose[0].line, 'Tasks before the first section are drawn as a phase with no name');
    if (filled.length < 2 && columns.length >= 2)
        notes.approximated(columns[0].line, 'The journey has fewer than two sections, so each task is drawn as its own phase');
    if (filled.flatMap(p => p.tasks).some(task => task.actors.length))
        notes.approximated(columns[0].line, 'Actors are kept as text in each task\'s description; SBN journey lanes have no actor field');
    notes.approximated(columns[0].line, 'The touchpoints and opportunities lanes are left empty: Mermaid journeys have neither');
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(heading ?? 'Journey');
    const slugs = columns.map((_, i) => `p${i + 1}`);
    const panel = (kind, slug) => `${viewName}::panel::${kind}-${slug}`;
    const panels = [], emotions = [], defs = [];
    columns.forEach((p, i) => {
        const slug = slugs[i];
        const phaseNote = names.fresh(`${p.title || 'Phase'} phase`);
        defs.push({ name: phaseNote, text: p.title || 'Phase ' + (i + 1), extra: {} });
        const actions = p.tasks.map(task => {
            const name = names.fresh(task.text);
            const detail = `Score ${task.score}` + (task.actors.length ? `; actors: ${task.actors.join(', ')}` : '');
            defs.push({ name, text: task.text, extra: { description: detail } });
            return name;
        });
        const average = p.tasks.reduce((s, task) => s + task.score, 0) / p.tasks.length;
        const value = Math.min(5, Math.max(1, Math.round(average)));
        if (p.tasks.length > 1 || average !== value)
            notes.approximated(p.line, `Phase "${p.title}": one emotion value is needed per phase, so ${p.tasks.length} task score(s) (${p.tasks.map(t => t.score).join(', ')}) became their average, rounded to ${value}; each task keeps its own score in its description`);
        const emotion = names.fresh(`${p.title || 'Phase ' + (i + 1)} emotion`);
        emotions.push(emotion);
        defs.push({ name: emotion, text: `Emotion / ${p.title || i + 1}`, extra: { metadata: { x_record: { phase: slug, value } } } });
        panels.push({ id: panel('phase', slug), title: p.title || 'Phase ' + (i + 1), row: 0, column: i, span: 1, items: [phaseNote] });
        panels.push({ id: panel('actions', slug), title: 'ACTIONS', row: 1, column: i, span: 1, items: actions });
        panels.push({ id: panel('touchpoints', slug), title: 'TOUCHPOINTS', row: 2, column: i, span: 1, items: [] });
        panels.push({ id: panel('opportunities', slug), title: 'OPPORTUNITIES', row: 3, column: i, span: 1, items: [] });
    });
    panels.push({ id: `${viewName}::panel::emotions`, title: 'EMOTIONS (1..5)', row: 4, column: 0, span: columns.length, items: emotions });
    out.line(0, `view ${q(viewName)} as ${PROFILE}`).line(1, 'with');
    out.block(2, { projection: { options: { columns: columns.length, panels: panels.map(p => ({ target: { id: p.id }, kind: 'text', title: p.title })) } } });
    for (const d of defs) {
        const isEmotion = 'metadata' in d.extra;
        out.line(1, `element ${q(d.name)} as ${isEmotion ? 'record' : 'note'}` + (d.name !== d.text ? ' : ' + q(d.text) : ''));
        out.line(2, 'with').block(3, { id: d.name, ...d.extra });
    }
    for (const p of panels) {
        out.line(1, `element ${q(p.id)} as note : ${q(p.title)}`);
        out.line(2, 'with').block(3, { id: p.id, metadata: { x_record: { id: p.id.slice(p.id.lastIndexOf('::') + 2), row: p.row, column: p.column, rowspan: 1, colspan: p.span, items: p.items.map(id => ({ id })) } } });
    }
    return { sbn: out.toString(), diagram: 'journey', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=journey.js.map