/**
 * resource.load@1 (catalogue C054): the figures of a resource-load picture, shared by the verifier and the renderer.
 * Everything is computed from what the author declared: the capacity of each resource, and the dates and amount of each assignment.
 * Nothing is levelled, optimised or inferred. A date is YYYY-MM-DD, a real calendar day, counted as a whole number of days since
 * 1970-01-01 (UTC). Capacities and amounts are read in hundredths (rounded to the nearest hundredth) so that sums and comparisons are
 * exact. The rules are in standard/codex/RESOURCE-LOAD-RULES.md.
 */
import { parseDay, formatDay } from './flow-metrics.js';
/** The most buckets one picture draws. */
export const MAX_BUCKETS = 60;
const BUCKETS = ['day', 'week', 'month'];
const DAY = 86400000;
/** The Monday on or before a day (1970-01-01 was a Thursday). */
export function weekStart(day) { return day - ((((day + 3) % 7) + 7) % 7); }
/** The first day of the month that holds a day. */
export function monthStart(day) { const d = new Date(day * DAY); return Math.round(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1) / DAY); }
function nextMonth(day) { const d = new Date(day * DAY); return Math.round(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1) / DAY); }
export function bucketStart(day, bucket) { return bucket === 'day' ? day : bucket === 'week' ? weekStart(day) : monthStart(day); }
function bucketNext(start, bucket) { return bucket === 'day' ? start + 1 : bucket === 'week' ? start + 7 : nextMonth(start); }
/** Hundredths from a number written by the author (at least 0), or undefined. */
export function hundredths(value) {
    return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.round(value * 100) : undefined;
}
/** Hundredths written as a number: whole when whole, else with the hundredths, trailing zero dropped (4050 is 40.5, 4005 is 40.05). */
export function formatUnits(h) {
    const whole = Math.floor(h / 100), rest = h % 100;
    return rest === 0 ? String(whole) : `${whole}.${String(rest).padStart(2, '0').replace(/0$/, '')}`;
}
/** a / b rounded half up, a and b whole numbers, b above 0. */
const share = (a, b) => Math.floor((2 * a + b) / (2 * b));
/** The days from a to b (both included) that pass a test (all of them without one). */
const tally = (a, b, test) => { if (!test)
    return b - a + 1; let n = 0; for (let d = a; d <= b; d++)
    if (test(d))
        n++; return n; };
/** Days off as [first, after-last) runs: dates and `YYYY-MM-DD/YYYY-MM-DD` ranges; undefined when an entry is wrong. */
function daysOffRuns(value) {
    if (!Array.isArray(value))
        return undefined;
    const runs = [];
    for (const v of value) {
        const [a, b, c] = typeof v === 'string' ? v.split('/') : [];
        const from = parseDay(a), to = b === undefined ? from : parseDay(b);
        if (from === undefined || to === undefined || c !== undefined || (b !== undefined && to <= from))
            return undefined;
        runs.push([from, b === undefined ? from + 1 : to]);
    }
    return runs;
}
export function computeLoad(resourceInputs, looseInputs, bucketText, startText, endText, mode = {}) {
    const issues = [];
    const given = (v) => !(v === undefined || v === null || (typeof v === 'string' && !v.trim()));
    let bucket = 'week';
    if (given(bucketText)) {
        if (typeof bucketText === 'string' && BUCKETS.includes(bucketText))
            bucket = bucketText;
        else
            issues.push({ code: 'SBN-LOAD-DATES', message: 'The bucket must be day, week or month; week is used' });
    }
    const choice = (name, value, allowed) => {
        if (given(value)) {
            if (typeof value === 'string' && allowed.includes(value))
                return value;
            issues.push({ code: 'SBN-LOAD-DATES', message: `${name} must be ${allowed.join(' or ')}; ${allowed[0]} is used` });
        }
        return allowed[0];
    };
    const count = choice('count', mode.count, ['full', 'prorate']), calendar = choice('calendar', mode.calendar, ['none', 'business']);
    const business = calendar === 'business';
    if (!business && resourceInputs.some(r => given(r.daysOff) || given(r.weekdays)))
        issues.push({ code: 'SBN-LOAD-RANGE', message: 'days_off and weekdays are ignored: set calendar to business' });
    // Resources and their assignments, checked one by one.
    const seen = new Set();
    const staged = resourceInputs.map(resource => {
        const capacity = hundredths(resource.capacity);
        if (capacity === undefined)
            issues.push({ code: 'SBN-LOAD-DATES', message: given(resource.capacity) ? `${resource.title}: the capacity must be a number, 0 or more` : `${resource.title}: the capacity is missing (x_load.capacity, a number per bucket)`, key: resource.key, ...(given(resource.capacity) ? {} : { incomplete: true }) });
        const assignments = [];
        for (const input of resource.assignments) {
            if (seen.has(input.key)) {
                issues.push({ code: 'SBN-LOAD-DATES', message: 'An assignment can be under only one resource', key: input.key });
                continue;
            }
            seen.add(input.key);
            const bad = (message, incomplete = false) => issues.push({ code: 'SBN-LOAD-DATES', message: `${input.title}: ${message}`, key: input.key, ...(incomplete ? { incomplete: true } : {}) });
            let ok = true;
            const day = (name, value) => {
                if (!given(value)) {
                    bad(`the ${name} date is missing (write YYYY-MM-DD)`, true);
                    ok = false;
                    return undefined;
                }
                const parsed = parseDay(value);
                if (parsed === undefined) {
                    bad(`the ${name} date is not a real date (write YYYY-MM-DD)`);
                    ok = false;
                }
                return parsed;
            };
            const from = day('from', input.from), to = day('to', input.to);
            if (from !== undefined && to !== undefined && to < from) {
                bad('the to date is before the from date');
                ok = false;
            }
            const amount = hundredths(input.amount);
            if (amount === undefined) {
                bad(given(input.amount) ? 'the amount must be a number, 0 or more' : 'the amount is missing (x_load.amount, units per bucket)', !given(input.amount));
                ok = false;
            }
            assignments.push({ key: input.key, title: input.title, status: ok ? 'ok' : 'invalid', ...(from !== undefined ? { from } : {}), ...(to !== undefined ? { to } : {}), ...(amount !== undefined ? { amount } : {}) });
        }
        let off = [], days = [1, 2, 3, 4, 5];
        if (business) {
            if (given(resource.daysOff)) {
                const runs = daysOffRuns(resource.daysOff);
                if (runs)
                    off = runs;
                else
                    issues.push({ code: 'SBN-LOAD-DATES', message: `${resource.title}: days_off must list dates YYYY-MM-DD or ranges YYYY-MM-DD/YYYY-MM-DD (end after start)`, key: resource.key });
            }
            const w = resource.weekdays;
            if (given(w)) {
                if (Array.isArray(w) && w.every(d => Number.isInteger(d) && d >= 1 && d <= 7) && new Set(w).size === w.length)
                    days = w;
                else
                    issues.push({ code: 'SBN-LOAD-DATES', message: `${resource.title}: weekdays must be distinct whole numbers 1 (Monday) to 7 (Sunday)`, key: resource.key });
            }
        }
        return { resource, capacity, assignments, off, days };
    });
    for (const l of looseInputs)
        issues.push({ code: 'SBN-LOAD-DATES', message: `${l.title}: an assignment must be under a resource`, key: l.key, incomplete: true });
    // The range: the stated days, else the earliest from and the latest to.
    const valid = staged.flatMap(s => s.assignments.filter(a => a.status === 'ok'));
    const stated = (name, value) => {
        if (!given(value))
            return undefined;
        const day = parseDay(value);
        if (day === undefined)
            issues.push({ code: 'SBN-LOAD-DATES', message: `The ${name} is not a real date (write YYYY-MM-DD)` });
        return day;
    };
    const statedStart = stated('range_start', startText), statedEnd = stated('range_end', endText);
    let rangeStart = statedStart ?? (valid.length ? Math.min(...valid.map(a => a.from)) : undefined);
    let rangeEnd = statedEnd ?? (valid.length ? Math.max(...valid.map(a => a.to)) : undefined);
    const buckets = [];
    if (rangeStart !== undefined && rangeEnd !== undefined) {
        if (rangeEnd < rangeStart) {
            issues.push({ code: 'SBN-LOAD-DATES', message: 'The range ends before it starts' });
            rangeStart = rangeEnd = undefined;
        }
        else {
            for (let s = bucketStart(rangeStart, bucket); s <= rangeEnd && buckets.length <= MAX_BUCKETS; s = bucketNext(s, bucket))
                buckets.push({ start: s, end: bucketNext(s, bucket) - 1 });
            if (buckets.length > MAX_BUCKETS) {
                issues.push({ code: 'SBN-LOAD-DATES', message: `The range needs more than ${MAX_BUCKETS} ${bucket} buckets: use a larger bucket or a shorter range` });
                buckets.length = 0;
                rangeStart = rangeEnd = undefined;
            }
        }
    }
    else {
        rangeStart = rangeEnd = undefined;
    }
    const indexOf = (day) => buckets.findIndex(b => b.start <= day && day <= b.end);
    const resources = staged.map(({ resource, capacity, assignments, off, days }) => {
        const placed = [], laneEnds = [], loads = buckets.map(() => 0);
        // A day of the resource's week (weekday 1 Monday to 7 Sunday); a working day is one of those that is not a day off.
        const inWeek = (d) => days.includes((((d + 3) % 7) + 7) % 7 + 1), working = (d) => inWeek(d) && !off.some(([a, b]) => a <= d && d < b);
        const ref = buckets.map(b => business ? tally(b.start, b.end, inWeek) : 0), open = buckets.map(b => business ? tally(b.start, b.end, working) : 0);
        for (const a of assignments) {
            if (a.status !== 'ok' || rangeStart === undefined || rangeEnd === undefined) {
                placed.push(a);
                continue;
            }
            const from = Math.max(a.from, rangeStart), to = Math.min(a.to, rangeEnd);
            if (from > to) {
                issues.push({ code: 'SBN-LOAD-RANGE', message: `${a.title}: it is outside the stated range and is not drawn`, key: a.key });
                placed.push({ ...a, status: 'outside' });
                continue;
            }
            if (from !== a.from || to !== a.to)
                issues.push({ code: 'SBN-LOAD-RANGE', message: `${a.title}: it is clipped to the stated range`, key: a.key });
            const first = indexOf(from), last = indexOf(to);
            // What counts: every day, or only the working days on a calendar. n is the days of the whole dated span, k the days of the kept span in a bucket.
            const test = business ? working : undefined, n = tally(a.from, a.to, test);
            if (!n)
                issues.push({ code: 'SBN-LOAD-RANGE', message: `${a.title}: no working day, so it counts nowhere`, key: a.key });
            else
                for (let i = first; i <= last; i++) {
                    const k = tally(Math.max(from, buckets[i].start), Math.min(to, buckets[i].end), test);
                    if (k)
                        loads[i] += count === 'full' ? a.amount : share(a.amount * k, n);
                }
            let lane = laneEnds.findIndex(end => end < first);
            if (lane < 0) {
                lane = laneEnds.length;
                laneEnds.push(last);
            }
            else
                laneEnds[lane] = last;
            placed.push({ ...a, first, last, lane });
        }
        const unit = typeof resource.unit === 'string' && resource.unit.trim() ? resource.unit : undefined;
        // The capacity of each bucket: whole, or on a calendar scaled by the working days over the days of the resource's week in that bucket (0 when it has none).
        const capacities = capacity === undefined ? [] : buckets.map((_, i) => business ? (ref[i] ? share(capacity * open[i], ref[i]) : 0) : capacity);
        buckets.forEach((b, i) => {
            if (capacity !== undefined && loads[i] > capacities[i])
                issues.push({ code: 'SBN-LOAD-OVER', message: `${resource.title} is booked ${formatUnits(loads[i])} against a capacity of ${formatUnits(capacities[i])}${unit ? ' ' + unit : ''} in the ${bucket} bucket starting ${formatDay(b.start)}`, key: resource.key });
        });
        return { key: resource.key, title: resource.title, ...(capacity !== undefined ? { capacity } : {}), ...(unit ? { unit } : {}), assignments: placed, loads, capacities, off: open.map(o => business && !o), lanes: laneEnds.length };
    });
    return { issues, bucket, count, calendar, buckets, resources, loose: looseInputs, ...(rangeStart !== undefined ? { rangeStart } : {}), ...(rangeEnd !== undefined ? { rangeEnd } : {}) };
}
//# sourceMappingURL=resource-load.js.map