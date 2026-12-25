/**
 * runlin.record@1 (catalogue C091): the jobs, the runs, the datasets, the events, the matches, the numbers, the caption and the checks of one run lineage record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options runlin_record, runlin_namespace and runlin_note, and the objects with x_runlin (kind, id, job, state, started, ended, inputs, outputs, run, type, time, note).
 * The record only writes down what the author wrote: it never schedules, runs or captures anything, never reads a real system, never checks that a run really read or wrote what is listed and never claims completeness.
 * The only derived values are the matches, the numbers J, R, D and E, and the caption. The rules are in standard/codex/RUNLIN-RULES.md.
 */
import { pmClean as clean, pmList, pmSame } from './pm.js';
export const RUNLIN_KINDS = ['dataset', 'job', 'run', 'event'];
export const RUNLIN_STATES = ['running', 'completed', 'failed', 'aborted', 'unknown'];
export const RUNLIN_TYPES = ['start', 'running', 'complete', 'fail', 'abort', 'other'];
export function computeRunlin(inputs, options) {
    const problems = [], record = clean(options.record), others = [], by = { job: [], run: [], dataset: [], event: [] };
    if (!record)
        problems.push({ code: 'DDN-RUNLIN-RECORD', message: 'No record name is written (runlin_record)', incomplete: true });
    for (const s of inputs) {
        const k = clean(s.kind);
        if (by[k] && RUNLIN_KINDS.includes(k))
            by[k].push(s);
        else {
            problems.push({ code: 'DDN-RUNLIN-KIND', message: k ? `The kind "${k}" is not one of ${RUNLIN_KINDS.join(', ')}` : `This element has no kind: write x_runlin.kind ${RUNLIN_KINDS.join(', ')}`, key: s.key, ...(k ? { error: true } : { incomplete: true }) });
            others.push({ key: s.key, title: clean(s.title), kind: k });
        }
    }
    // A text matches an element when it equals the title or the id ignoring capital letters and spaces at both ends; the first element in the order written wins.
    const thing = (s, i) => ({ key: s.key, number: i + 1, title: clean(s.title), id: clean(s.id), note: clean(s.note) });
    const jobs = by.job.map(thing), datasets = by.dataset.map(thing), runList = by.run.map(thing);
    const at = (list, text) => text ? list.findIndex(t => pmSame(t.title) === pmSame(text) || (t.id !== '' && pmSame(t.id) === pmSame(text))) : -1;
    const dup = (list, what) => list.forEach((t, i) => { if (t.title && list.findIndex(o => pmSame(o.title) === pmSame(t.title)) < i)
        problems.push({ code: 'DDN-RUNLIN-DUPLICATE', message: `Two ${what}s have the title "${t.title}"`, key: t.key }); });
    dup(jobs, 'job');
    dup(datasets, 'dataset');
    dup(runList, 'run');
    const used = new Set(), counts = Object.fromEntries(RUNLIN_STATES.map(w => [w, 0]));
    const runs = by.run.map((s, i) => {
        const p = (code, message, extra = {}) => problems.push({ code, message, key: s.key, ...extra });
        const t = runList[i], job = clean(s.job), jobAt = at(jobs, job), state = clean(s.state) || 'unknown';
        if (!RUNLIN_STATES.includes(state))
            p('DDN-RUNLIN-STATE', `The state "${state}" is not one of ${RUNLIN_STATES.join(', ')}`, { error: true });
        else
            counts[state]++;
        if (jobAt < 0)
            p('DDN-RUNLIN-JOB', job ? `The job "${job}" matches no job` : 'This run names no job');
        const use = (list, what) => pmList(list).map((text) => { const d = at(datasets, text); if (d < 0)
            p('DDN-RUNLIN-DATASET', `The ${what} "${text}" matches no dataset`);
        else
            used.add(d); return { text, at: d }; });
        const ins = use(s.inputs, 'input'), outs = use(s.outputs, 'output');
        if (!ins.length && !outs.length)
            p('DDN-RUNLIN-NOIO', 'This run has no inputs and no outputs');
        return { ...t, job, jobAt, state, started: clean(s.started), ended: clean(s.ended), inputs: ins, outputs: outs };
    });
    const events = by.event.map((s, i) => {
        const p = (code, message, extra = {}) => problems.push({ code, message, key: s.key, ...extra });
        const run = clean(s.run), runAt = at(runList, run), type = clean(s.type) || 'other';
        if (!RUNLIN_TYPES.includes(type))
            p('DDN-RUNLIN-TYPE', `The event type "${type}" is not one of ${RUNLIN_TYPES.join(', ')}`, { error: true });
        if (runAt < 0)
            p('DDN-RUNLIN-RUN', run ? `The run "${run}" matches no run` : 'This event names no run');
        return { key: s.key, number: i + 1, title: clean(s.title), run, runAt, type, time: clean(s.time), note: clean(s.note) };
    });
    // A run whose state and events disagree is reported once, on the run.
    runs.forEach((r, i) => {
        const has = (types) => events.some(e => e.runAt === i && types.includes(e.type));
        if ((r.state === 'completed' && has(['fail', 'abort'])) || (r.state === 'failed' && has(['complete'])))
            problems.push({ code: 'DDN-RUNLIN-EVENTSTATE', message: `The run "${r.title}" is ${r.state} but has ${r.state === 'completed' ? 'a fail or abort' : 'a complete'} event: state and events disagree`, key: r.key });
    });
    const unused = datasets.map((_, i) => i).filter(i => !used.has(i));
    for (const i of unused)
        problems.push({ code: 'DDN-RUNLIN-UNUSED', message: `The dataset "${datasets[i].title}" is named by no run`, key: datasets[i].key });
    if (!jobs.length)
        problems.push({ code: 'DDN-RUNLIN-EMPTY', message: 'No job is written' });
    return { record, namespace: clean(options.namespace), jobs, datasets, runs, events, unused, others, counts, problems };
}
/** "3 jobs, 6 runs, 6 datasets, 8 events: running 1, completed 2, failed 1": the singular words for one; one count for each run state in the order running, completed, failed, aborted, unknown (zero counts left out; no colon when there is none). */
export function runlinCaption(r) {
    const n = (c, one, many) => `${c} ${c === 1 ? one : many}`, states = RUNLIN_STATES.filter(w => r.counts[w]).map(w => `${w} ${r.counts[w]}`);
    return `${n(r.jobs.length, 'job', 'jobs')}, ${n(r.runs.length, 'run', 'runs')}, ${n(r.datasets.length, 'dataset', 'datasets')}, ${n(r.events.length, 'event', 'events')}` + (states.length ? ': ' + states.join(', ') : '');
}
//# sourceMappingURL=runlin.js.map