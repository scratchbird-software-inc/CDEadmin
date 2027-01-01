import { parseExpression, evaluate, freeSymbols, dependencyOrder, formatNumber } from './expression.js';
/**
 * scenario.calc@1 (catalogue C150): the inputs, the calculations, the named scenarios, the parameter sweeps and the observed values of one scenario calculation, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: inputs (objects with a name and a number), calculations (objects with a name and a formula in the built-in expression language of expression.ts), scenarios
 * (containers that hold overrides of inputs and observed values), sweeps (objects: one input from a to b, at most 200 points) and observed values (a number written with the name of the tool that produced it).
 * It computes with the built-in expression language only, states the values it used, and never trusts an observed value or feeds it back: the difference drawn next to a computed value is only
 * observed minus computed. It is no optimiser, no Monte Carlo and no calculator of any other tool. The rules are in standard/codex/SCENARIO-CALC-RULES.md.
 */
export const SCENARIO_MAX_POINTS = 200;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "2 inputs, 3 calculations, 2 scenarios" ("1 input", "1 calculation", "1 scenario"); the base column is not a scenario. */
export const scenarioCaption = (i, c, s) => `${plural(i, 'input', 'inputs')}, ${plural(c, 'calculation', 'calculations')}, ${plural(s, 'scenario', 'scenarios')}`;
const foldTitle = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/, NUMBER = /^-?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;
/** A number as written: a finite number, or text of an optional minus, digits with an optional decimal part and an optional exponent. Never an expression. */
const read = (v) => { const t = text(v); if (!NUMBER.test(t))
    return undefined; const x = Number(t); return Number.isFinite(x) ? x : undefined; };
/** The sign in front of a difference: plus for more, the minus of formatNumber for less, nothing for zero. */
export const scenarioDifference = (observed, computed) => { const d = formatNumber(observed - Number(formatNumber(computed))); return d === '0' || d.startsWith('-') ? d : '+' + d; };
const REASON = { 'divide-by-zero': 'division by zero', 'ln-domain': 'the logarithm of a number that is not positive', 'sqrt-domain': 'the square root of a negative number', 'not-finite': 'a result that is not a finite number' };
export function computeScenarioCalc(containersIn, objectsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], notes = [], missing = (v) => text(v) === '';
    const containerKeys = new Set(containersIn.map(c => c.key)), objectKeys = new Set(objectsIn.map(o => o.key)), byKey = new Map(objectsIn.map(o => [o.key, o]));
    for (const c of containersIn) {
        const kind = text(c.kind);
        if (kind && kind !== 'scenario')
            add('SBN-SCENARIO-KIND', 'A scenario kind must be scenario', c.key, true);
    }
    // The nesting: a scenario inside a scenario, an object inside an object (errors, flagged once). The first scenario that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-SCENARIO-OUTSIDE', message, k, true);
    } };
    for (const c of containersIn)
        for (const m of c.members)
            if (containerKeys.has(m))
                flag(m, 'No scenario inside a scenario');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (containerKeys.has(m) || objectKeys.has(m))
                flag(m, 'No object inside an object');
    const holder = new Map();
    for (const c of containersIn)
        for (const m of c.members)
            if (objectKeys.has(m) && !holder.has(m))
                holder.set(m, c.key);
    // What each object is: an override or an observed value inside a scenario; an input, a calculation, a sweep or an observed value outside every scenario.
    const kinds = new Map(), KNOWN = ['input', 'calc', 'sweep', 'override', 'observed'];
    objectsIn.forEach(o => {
        const kind = text(o.kind), label = text(o.title) || text(o.name) || 'Untitled', inside = holder.has(o.key);
        if (kind === '') {
            add('SBN-SCENARIO-KIND', 'This element needs a kind (input, calc, sweep, override or observed)', o.key, false, true);
            notDrawn.push(`No kind written: ${label}`);
        }
        else if (!KNOWN.includes(kind)) {
            add('SBN-SCENARIO-KIND', 'An element kind must be input, calc, sweep, override or observed', o.key, true);
            notDrawn.push(`${label} (kind written: ${kind})`);
        }
        else if (inside && kind !== 'override' && kind !== 'observed') {
            flag(o.key, `A ${kind} must not stand inside a scenario`);
            notDrawn.push(`Inside a scenario, not read as ${kind}: ${label}`);
        }
        else if (!inside && kind === 'override') {
            flag(o.key, 'An override must stand inside a scenario');
            notDrawn.push(`Outside every scenario, not read as an override: ${label}`);
        }
        else
            kinds.set(o.key, kind);
    });
    // The inputs and the calculations share one set of names, matched exactly (capital letters count).
    const inputs = [], pending = new Set(), calcs = [], names = new Set(), inputAt = new Map(), calcAt = new Map();
    const asts = [], structural = new Map();
    const claim = (o, what) => {
        const name = text(o.name), label = text(o.title) || name || 'Untitled', code = what === 'input' ? 'SBN-SCENARIO-INPUT' : 'SBN-SCENARIO-CALC';
        if (!name) {
            add(code, `This ${what} needs a name`, o.key, false, true);
            notDrawn.push(`An ${what} with no name: ${label}`);
            return undefined;
        }
        if (!NAME.test(name)) {
            add(code, `A name is letters, digits and underscores and does not start with a digit: ${name}`, o.key, true);
            notDrawn.push(`${what[0].toUpperCase() + what.slice(1)} not read: ${name} is not a valid name`);
            return undefined;
        }
        if (names.has(name)) {
            add(code, `The name ${name} is used twice (inputs and calculations share their names)`, o.key, true);
            notDrawn.push(`${what[0].toUpperCase() + what.slice(1)} left out (the name ${name} is already used): ${label}`);
            return undefined;
        }
        names.add(name);
        return name;
    };
    for (const o of objectsIn) {
        if (kinds.get(o.key) === 'input') {
            const name = claim(o, 'input');
            if (name === undefined)
                continue;
            if (missing(o.value)) {
                add('SBN-SCENARIO-INPUT', `The input ${name} needs a value`, o.key, false, true);
                notDrawn.push(`Input left out (no value): ${name}`);
                pending.add(name);
                continue;
            }
            const x = read(o.value);
            if (x === undefined) {
                add('SBN-SCENARIO-INPUT', `The value of ${name} is not a number: ${text(o.value)}`, o.key, true);
                notDrawn.push(`Input left out (not a number: ${text(o.value)}): ${name}`);
                pending.add(name);
                continue;
            }
            inputAt.set(name, inputs.length);
            inputs.push({ key: o.key, name, label: text(o.title), written: text(o.value), value: x, unit: text(o.unit) });
            if (text(o.note))
                notes.push(`${name}: ${text(o.note)}`);
        }
    }
    for (const o of objectsIn) {
        if (kinds.get(o.key) !== 'calc')
            continue;
        const name = claim(o, 'calc');
        if (name === undefined)
            continue;
        const formula = text(o.formula);
        calcAt.set(name, calcs.length);
        calcs.push({ key: o.key, name, label: text(o.title), formula, unit: text(o.unit) });
        asts.push(undefined);
        if (text(o.note))
            notes.push(`${name}: ${text(o.note)}`);
        if (!formula) {
            add('SBN-SCENARIO-CALC', `The calculation ${name} needs a formula`, o.key, false, true);
            structural.set(name, 'it has no formula');
            continue;
        }
        const parsed = parseExpression(formula);
        if (!parsed.ok) {
            add('SBN-SCENARIO-CALC', `The formula of ${name} does not read (at character ${parsed.error.position}): ${parsed.error.message}`, o.key, true);
            structural.set(name, `its formula does not read: ${parsed.error.message}`);
            continue;
        }
        asts[calcs.length - 1] = parsed.ast;
    }
    // A formula that reads a symbol that is neither an input nor a calculation is an error; then a cycle among the rest is cut: every calculation on a cycle is not computed.
    calcs.forEach((c, i) => {
        const ast = asts[i];
        if (!ast)
            return;
        const unknown = freeSymbols(ast).filter(s => !names.has(s));
        if (unknown.length) {
            add('SBN-SCENARIO-CALC', `${c.name} reads ${unknown.join(', ')}, which ${unknown.length === 1 ? 'is' : 'are'} neither an input nor a calculation`, c.key, true);
            structural.set(c.name, `it reads ${unknown.join(', ')}, which ${unknown.length === 1 ? 'is' : 'are'} not defined`);
            asts[i] = undefined;
        }
    });
    let order = [];
    for (;;) {
        const live = calcs.map((c, i) => [c.name, asts[i]]).filter((e) => e[1] !== undefined);
        const r = dependencyOrder(live);
        if (r.ok) {
            order = r.order;
            break;
        }
        const loop = r.cycle.slice(0, -1);
        for (const n of loop) {
            const i = calcAt.get(n);
            asts[i] = undefined;
            structural.set(n, `it is part of a cycle: ${r.cycle.join(' reads ')}`);
        }
        add('SBN-SCENARIO-CALC', `A cycle: ${r.cycle.join(' reads ')}`, calcs[calcAt.get(loop[0])].key, true);
    }
    for (const [n, why] of structural)
        notDrawn.push(`Calculation not computed: ${n} (${why})`);
    // One evaluation: the inputs written, some set to other values, in the order of dependencies. A calculation that fails is left out of the values, so those that read it come back unbound.
    const evaluateAll = (values, tell) => {
        const env = new Map(values), out = new Map();
        for (const n of order) {
            const c = calcs[calcAt.get(n)], r = evaluate(asts[calcAt.get(n)], env);
            if (r.ok) {
                env.set(n, r.value);
                out.set(n, r.value);
            }
            else if (r.error.code === 'unbound')
                tell(c, `it reads ${r.error.symbol}, which has no value here`, false);
            else
                tell(c, REASON[r.error.code] ?? r.error.message, true);
        }
        return out;
    };
    const base = new Map(inputs.map(i => [i.name, i.value]));
    const scenarios = [], titles = new Map();
    for (const c of containersIn) {
        const title = text(c.title);
        if (!title) {
            add('SBN-SCENARIO-SCENARIO', 'This scenario has no title', c.key, false, true);
            notDrawn.push('A scenario with no title');
            continue;
        }
        if (titles.has(foldTitle(title)))
            add('SBN-SCENARIO-SCENARIO', `Two scenarios have the same title: ${title}`, c.key);
        titles.set(foldTitle(title), scenarios.length);
        if (text(c.note))
            notes.push(`${title}: ${text(c.note)}`);
        const set = new Map(), sc = { title, key: c.key, set };
        for (const m of c.members) {
            const o = byKey.get(m);
            if (!o || kinds.get(m) !== 'override' || holder.get(m) !== c.key)
                continue;
            const input = text(o.input), written = text(o.value);
            if (!input) {
                add('SBN-SCENARIO-OVERRIDE', `An override in ${title} needs an input`, m, false, true);
                notDrawn.push(`Override left out (no input) in ${title}`);
                continue;
            }
            if (calcAt.has(input) && !inputAt.has(input)) {
                add('SBN-SCENARIO-OVERRIDE', `${input} is a calculation, not an input, so ${title} cannot set it`, m, true);
                notDrawn.push(`Override left out (${input} is a calculation) in ${title}`);
                continue;
            }
            if (pending.has(input)) {
                notDrawn.push(`Override left out (${input} has no value yet) in ${title}`);
                continue;
            }
            if (!inputAt.has(input)) {
                add('SBN-SCENARIO-OVERRIDE', `${title} sets ${input}, which is not an input`, m, true);
                notDrawn.push(`Override left out (unknown input ${input}) in ${title}`);
                continue;
            }
            if (!written) {
                add('SBN-SCENARIO-OVERRIDE', `The override of ${input} in ${title} needs a value`, m, false, true);
                notDrawn.push(`Override left out (no value) of ${input} in ${title}`);
                continue;
            }
            if (read(written) === undefined) {
                add('SBN-SCENARIO-OVERRIDE', `The value of ${input} in ${title} is not a number: ${written}`, m, true);
                notDrawn.push(`Override left out (not a number: ${written}) of ${input} in ${title}`);
                continue;
            }
            if (set.has(input)) {
                add('SBN-SCENARIO-OVERRIDE', `${title} sets ${input} twice`, m, true);
                notDrawn.push(`Override left out (${input} is set twice) in ${title}`);
                continue;
            }
            set.set(input, written);
            if (text(o.note))
                notes.push(`${title}, ${input}: ${text(o.note)}`);
        }
        if (!set.size)
            add('SBN-SCENARIO-SCENARIO', `The scenario ${title} sets no input, so it repeats the base`, c.key);
        scenarios.push(sc);
    }
    // The observed values: outside every scenario they belong to the base column.
    const observedOf = (column, scKey) => {
        const seen = new Map(), where = scKey === undefined ? 'the base' : scenarios[column - 1].title;
        for (const o of objectsIn) {
            if (kinds.get(o.key) !== 'observed')
                continue;
            if ((scKey === undefined) === holder.has(o.key) || (scKey !== undefined && holder.get(o.key) !== scKey))
                continue;
            const calc = text(o.calc), written = text(o.value), tool = text(o.tool);
            if (!calc) {
                add('SBN-SCENARIO-OBSERVED', `An observed value in ${where} needs a calculation`, o.key, false, true);
                notDrawn.push(`Observed value left out (no calculation) in ${where}`);
                continue;
            }
            if (!calcAt.has(calc)) {
                add('SBN-SCENARIO-OBSERVED', `The observed value names ${calc}, which is not a calculation`, o.key, true);
                notDrawn.push(`Observed value left out (${calc} is not a calculation) in ${where}`);
                continue;
            }
            if (!written) {
                add('SBN-SCENARIO-OBSERVED', `The observed value of ${calc} in ${where} needs a value`, o.key, false, true);
                notDrawn.push(`Observed value left out (no value) of ${calc} in ${where}`);
                continue;
            }
            const value = read(written);
            if (value === undefined) {
                add('SBN-SCENARIO-OBSERVED', `The observed value of ${calc} in ${where} is not a number: ${written}`, o.key, true);
                notDrawn.push(`Observed value left out (not a number: ${written}) of ${calc} in ${where}`);
                continue;
            }
            if (!tool) {
                add('SBN-SCENARIO-OBSERVED', `The observed value of ${calc} in ${where} needs the name of the tool`, o.key, false, true);
                notDrawn.push(`Observed value left out (no tool) of ${calc} in ${where}`);
                continue;
            }
            if (seen.has(calc)) {
                add('SBN-SCENARIO-OBSERVED', `${where} has two observed values for ${calc}`, o.key, true);
                notDrawn.push(`Observed value left out (a second one for ${calc}) in ${where}`);
                continue;
            }
            seen.set(calc, { written, value, tool });
            if (text(o.note))
                notes.push(`${where === 'the base' ? 'Base' : where}, observed ${calc}: ${text(o.note)}`);
        }
        return seen;
    };
    const columns = [];
    [{ title: 'Base', key: undefined, set: new Map() }, ...scenarios].forEach((sc, column) => {
        const values = new Map(base);
        for (const [n, w] of sc.set)
            values.set(n, read(w));
        const got = evaluateAll(values, (c, why, root) => {
            notDrawn.push(`${column ? sc.title : 'Base'}: ${c.name} not computed (${why})`);
            if (root)
                add('SBN-SCENARIO-EVAL', `${c.name} cannot be computed ${column ? 'in ' + sc.title : 'in the base'}: ${why}`, c.key, true);
        });
        const obs = observedOf(column, column ? sc.key : undefined);
        columns.push({
            title: sc.title, base: column === 0, used: inputs.map(i => sc.set.get(i.name) ?? i.written), set: inputs.map(i => sc.set.has(i.name)),
            cells: calcs.map(c => got.has(c.name) ? formatNumber(got.get(c.name)) : 'n/a'),
            observed: calcs.map(c => { const o = obs.get(c.name); return o ? { written: o.written, tool: o.tool, difference: got.has(c.name) ? scenarioDifference(o.value, got.get(c.name)) : 'n/a' } : undefined; }),
        });
    });
    // The sweeps: one input from a number to a number, over the base values.
    const sweeps = [];
    for (const o of objectsIn) {
        if (kinds.get(o.key) !== 'sweep')
            continue;
        const label = text(o.title) || text(o.name) || `Sweep ${sweeps.length + 1}`, left = (why) => notDrawn.push(`Sweep left out: ${label} (${why})`);
        if (text(o.note))
            notes.push(`${label}: ${text(o.note)}`);
        const input = text(o.input);
        let bad = false;
        const fail = (message, why) => { add('SBN-SCENARIO-SWEEP', message, o.key, true); if (!bad)
            left(why); bad = true; };
        const need = (v, what) => { if (missing(v)) {
            add('SBN-SCENARIO-SWEEP', `${label} needs ${what}`, o.key, false, true);
            if (!bad)
                left(`${what} is not written`);
            bad = true;
            return false;
        } return true; };
        const hasInput = need(o.input, 'an input'), hasFrom = need(o.from, 'from'), hasTo = need(o.to, 'to');
        const hasStep = !missing(o.step), hasPoints = !missing(o.points);
        if (!hasStep && !hasPoints && !bad) {
            add('SBN-SCENARIO-SWEEP', `${label} needs step or points`, o.key, false, true);
            left('neither step nor points is written');
            bad = true;
        }
        if (hasStep && hasPoints)
            fail(`${label} writes both step and points; write one`, 'both step and points are written');
        if (hasInput && pending.has(input) && !bad) {
            left(`${input} has no value yet`);
            bad = true;
        }
        else if (hasInput && !inputAt.has(input))
            fail(`${label} sweeps ${input}, which is not an input`, `${input} is not an input`);
        const from = hasFrom ? read(o.from) : undefined, to = hasTo ? read(o.to) : undefined;
        if (hasFrom && from === undefined)
            fail(`${label}: from is not a number: ${text(o.from)}`, 'from is not a number');
        if (hasTo && to === undefined)
            fail(`${label}: to is not a number: ${text(o.to)}`, 'to is not a number');
        let xs = [];
        if (!bad && from !== undefined && to !== undefined) {
            if (from === to)
                fail(`${label}: from and to are the same number`, 'from and to are the same');
            else if (hasStep) {
                const step = read(o.step);
                if (step === undefined)
                    fail(`${label}: step is not a number: ${text(o.step)}`, 'step is not a number');
                else if (step === 0 || Math.sign(step) !== Math.sign(to - from))
                    fail(`${label}: step must move from toward to, not ${text(o.step)}`, 'step does not move from toward to');
                else {
                    const count = Math.floor((to - from) / step + 1e-9) + 1;
                    if (count > SCENARIO_MAX_POINTS)
                        fail(`${label} has ${count} points; at most ${SCENARIO_MAX_POINTS} are allowed`, `${count} points are more than ${SCENARIO_MAX_POINTS}`);
                    else
                        xs = Array.from({ length: count }, (_, k) => from + k * step);
                }
            }
            else {
                const n = read(o.points);
                if (n === undefined || !Number.isInteger(n) || n < 2)
                    fail(`${label}: points must be a whole number of at least 2, not ${text(o.points)}`, 'points is not a whole number of at least 2');
                else if (n > SCENARIO_MAX_POINTS)
                    fail(`${label} has ${n} points; at most ${SCENARIO_MAX_POINTS} are allowed`, `${n} points are more than ${SCENARIO_MAX_POINTS}`);
                else
                    xs = Array.from({ length: n }, (_, k) => k === n - 1 ? to : from + k * (to - from) / (n - 1));
            }
        }
        const plotWanted = text(o.plot);
        if (plotWanted && !calcAt.has(plotWanted))
            fail(`${label} plots ${plotWanted}, which is not a calculation`, `${plotWanted} is not a calculation`);
        if (bad || !xs.length)
            continue;
        const sweepValues = (x) => { const v = new Map(base); v.set(input, x); return v; };
        const rows = [], series = calcs.map(() => []), why = new Map();
        xs.forEach(x => {
            const got = evaluateAll(sweepValues(x), (c, reason, root) => {
                const w = why.get(c.name);
                if (w) {
                    w.count++;
                    w.root ||= root;
                }
                else
                    why.set(c.name, { first: `${input} = ${formatNumber(x)}: ${reason}`, count: 1, root });
            });
            rows.push([formatNumber(x), ...calcs.map((c, k) => { series[k].push(got.get(c.name)); return got.has(c.name) ? formatNumber(got.get(c.name)) : 'n/a'; })]);
        });
        for (const [n, w] of why) {
            if (w.root)
                add('SBN-SCENARIO-EVAL', `${label}: ${n} cannot be computed at ${w.count} of ${xs.length} points (first at ${w.first})`, o.key);
            notDrawn.push(`${label}: ${n} not computed at ${w.count} of ${xs.length} points (first at ${w.first}); the cell reads n/a`);
        }
        const pk = plotWanted ? calcAt.get(plotWanted) : calcs.findIndex((_, k) => asts[k] !== undefined);
        const stepText = hasStep ? `step ${text(o.step)} (${xs.length} points)` : `${xs.length} points`;
        sweeps.push({
            key: o.key, heading: `${label}: ${input} from ${text(o.from)} to ${text(o.to)}, ${stepText}`, input, xs: xs.map(formatNumber), columns: calcs.map(c => c.name + (c.unit ? ` (${c.unit})` : '')), rows,
            plotName: pk >= 0 ? calcs[pk].name + (calcs[pk].unit ? ` (${calcs[pk].unit})` : '') : '', plotX: xs, plotY: pk >= 0 ? series[pk] : xs.map(() => undefined), xName: input + (inputs[inputAt.get(input)].unit ? ` (${inputs[inputAt.get(input)].unit})` : ''),
        });
    }
    if (!inputs.length)
        add('SBN-SCENARIO-EMPTY', 'No input is written');
    if (!calcs.length)
        add('SBN-SCENARIO-EMPTY', 'No calculation is written');
    return { inputs, calcs, columns, sweeps, scenarios: scenarios.length, notes, notDrawn, issues };
}
//# sourceMappingURL=scenario-calc.js.map