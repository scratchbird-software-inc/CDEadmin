/**
 * burndown.chart@1 (added to catalogue entry C042): the days, the axis and the checks of one burndown chart, shared by the verifier and the renderer.
 * Everything comes from numbers the author wrote: one element for each day (objects with x_burndown day, remaining and ideal) and the view options unit and
 * sprint. The only derived values are the axis step and maximum (a "nice" number chosen from the largest written number, the rule is in
 * standard/codex/BURNDOWN-RULES.md) and the count of days. Nothing is forecast, no trend line, velocity or finish date is worked out, a day without a valid
 * remaining is never interpolated, and the ideal line is the author's own numbers. The rules are in standard/codex/BURNDOWN-RULES.md.
 */
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "1 day", "10 days". */
export const burndownCaption = (n) => n === 1 ? '1 day' : `${n} days`;
const valid = (value) => typeof value === 'number' && Number.isFinite(value) && value >= 0;
/** A day label: the trimmed text, or a written number shown with String; anything else is missing. */
export const dayLabel = (value) => typeof value === 'number' && Number.isFinite(value) ? String(value) : clean(value);
/**
 * The axis: the step is the smallest of 1, 2 or 5 times a power of ten for which at most 5 steps reach the largest number; the maximum is the step times the number of
 * steps (at least 1 step). With no number, or only zeros, the step is 1 and the maximum 1. The ticks are 0, step, 2 step, ... maximum.
 */
export function burndownAxis(largest) {
    const round = (v) => Number(v.toPrecision(12));
    let step = 1;
    if (largest > 0) {
        const start = Math.floor(Math.log10(largest)) - 1;
        search: for (let exp = start; exp <= start + 3; exp++)
            for (const m of [1, 2, 5]) {
                const s = round(m * Math.pow(10, exp));
                if (Math.ceil(round(largest / s)) <= 5) {
                    step = s;
                    break search;
                }
            }
    }
    const steps = Math.max(1, Math.ceil(round(largest / step)));
    return { step, max: round(step * steps), ticks: Array.from({ length: steps + 1 }, (_, i) => round(step * i)) };
}
export function computeBurndown(inputs, unit, sprint) {
    const issues = [];
    const seen = new Set();
    const days = inputs.map(n => {
        const label = dayLabel(n.day);
        if (!label)
            issues.push({ code: 'DDN-BURNDOWN-DAY', message: 'This element has no day label: set x_burndown.day', key: n.key, incomplete: true });
        else if (seen.has(label))
            issues.push({ code: 'DDN-BURNDOWN-DUPLICATE', message: `Two days are labelled "${label}"`, key: n.key });
        else
            seen.add(label);
        const check = (name, value) => {
            if (value === undefined || value === null)
                return undefined;
            if (valid(value))
                return value;
            issues.push({ code: 'DDN-BURNDOWN-NUMBER', message: `${name} is a number that is not negative, and ${typeof value === 'number' ? String(value) : '"' + String(value) + '"'} is not one`, key: n.key, error: true });
            return undefined;
        };
        return { key: n.key, title: n.title, label, remaining: check('remaining', n.remaining), ideal: check('ideal', n.ideal) };
    });
    if (!inputs.length)
        issues.push({ code: 'DDN-BURNDOWN-EMPTY', message: 'This chart has no days: add one element for each day with x_burndown.day and remaining' });
    const withIdeal = inputs.filter(n => n.ideal !== undefined && n.ideal !== null).length;
    if (withIdeal > 0 && withIdeal < inputs.length)
        issues.push({ code: 'DDN-BURNDOWN-IDEAL', message: `${withIdeal} of ${inputs.length} days have an ideal value, so the dashed line has gaps` });
    const largest = Math.max(0, ...days.flatMap(d => [d.remaining, d.ideal]).filter((v) => v !== undefined));
    return { unit: clean(unit), sprint: clean(sprint), days, count: inputs.length, ...burndownAxis(largest), issues };
}
//# sourceMappingURL=burndown.js.map