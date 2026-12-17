const DAY = 86400000;
/** A strict YYYY-MM-DD calendar day as a number of days since 1970-01-01, or undefined. */
export function parseDay(value) {
    if (typeof value !== 'string')
        return undefined;
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (!m)
        return undefined;
    const year = Number(m[1]), month = Number(m[2]), day = Number(m[3]), time = Date.UTC(year, month - 1, day);
    const d = new Date(time);
    return d.getUTCFullYear() === year && d.getUTCMonth() === month - 1 && d.getUTCDate() === day ? Math.round(time / DAY) : undefined;
}
export function formatDay(days) { return new Date(days * DAY).toISOString().slice(0, 10); }
/** The mean of `sum / count` to one decimal place, half up, by integer arithmetic; "n/a" for no items. */
export function oneDecimal(sum, count) {
    if (!count)
        return 'n/a';
    const tenths = Math.floor((20 * sum + count) / (2 * count));
    return `${Math.floor(tenths / 10)}.${tenths % 10}`;
}
export function computeFlow(inputs, cutoffText, windowText) {
    const issues = [];
    const missing = cutoffText === undefined || cutoffText === null || (typeof cutoffText === 'string' && !cutoffText.trim());
    const cutoff = missing ? undefined : parseDay(cutoffText);
    if (missing)
        issues.push({ code: 'DDN-FLOW-CUTOFF', message: 'A flow view needs an observation cutoff date (projection.options.cutoff, YYYY-MM-DD)' });
    else if (cutoff === undefined)
        issues.push({ code: 'DDN-FLOW-DATES', message: 'The observation cutoff is not a real date (write YYYY-MM-DD)' });
    let requested = windowText === undefined || windowText === null ? undefined : parseDay(windowText);
    if (windowText !== undefined && windowText !== null && requested === undefined)
        issues.push({ code: 'DDN-FLOW-DATES', message: 'The window start is not a real date (write YYYY-MM-DD)' });
    if (requested !== undefined && cutoff !== undefined && requested > cutoff) {
        issues.push({ code: 'DDN-FLOW-DATES', message: 'The window start is after the observation cutoff' });
        requested = undefined;
    }
    const items = [];
    for (const input of inputs) {
        const cls = typeof input.class === 'string' && input.class.trim() ? input.class : undefined;
        const bad = (message) => { issues.push({ code: 'DDN-FLOW-DATES', message, key: input.key }); items.push({ key: input.key, title: input.title, ...(cls ? { cls } : {}), status: 'invalid' }); };
        const written = (name, value) => {
            if (value === undefined || value === null)
                return { ok: true };
            const day = parseDay(value);
            if (day === undefined) {
                issues.push({ code: 'DDN-FLOW-DATES', message: `The ${name} date is not a real date (write YYYY-MM-DD)`, key: input.key });
                return { ok: false };
            }
            return { ok: true, day };
        };
        const list = Array.isArray(input.finished) ? input.finished : undefined;
        if (list && list.length > 1) {
            bad('An item can finish only once; reopened items are not supported');
            continue;
        }
        const arrived = written('arrived', input.arrived), started = written('started', input.started), finished = written('finished', list ? list[0] : input.finished);
        if (!arrived.ok || !started.ok || !finished.ok) {
            items.push({ key: input.key, title: input.title, ...(cls ? { cls } : {}), status: 'invalid' });
            continue;
        }
        if (finished.day !== undefined && started.day === undefined) {
            bad('This item has a finish date but no start date; the start is not guessed');
            continue;
        }
        if (finished.day !== undefined && started.day !== undefined && finished.day < started.day) {
            bad('This item finishes before it starts');
            continue;
        }
        const common = { key: input.key, title: input.title, ...(cls ? { cls } : {}), ...(arrived.day !== undefined ? { arrived: arrived.day } : {}), ...(started.day !== undefined ? { started: started.day } : {}), ...(finished.day !== undefined ? { finished: finished.day } : {}) };
        const dates = [arrived.day, started.day, finished.day].filter((d) => d !== undefined);
        if (cutoff !== undefined && dates.some(d => d > cutoff)) {
            issues.push({ code: 'DDN-FLOW-AFTERCUTOFF', message: 'This item has a date after the observation cutoff; it is ignored', key: input.key });
            items.push({ ...common, status: 'ignored' });
            continue;
        }
        items.push({ ...common, status: finished.day !== undefined ? 'done' : started.day !== undefined ? 'progress' : arrived.day !== undefined ? 'waiting' : 'none' });
    }
    const kept = items.filter(i => i.status !== 'ignored');
    const days = (i) => [i.arrived, i.started, i.finished].filter((d) => d !== undefined);
    const arrivals = kept.flatMap(i => i.status !== 'invalid' && i.arrived !== undefined ? [i.arrived] : []);
    const everything = kept.flatMap(i => i.status !== 'invalid' ? days(i) : []);
    const windowStart = cutoff === undefined ? undefined : requested ?? (arrivals.length ? Math.min(...arrivals) : everything.length ? Math.min(...everything) : cutoff);
    let wip = 0, throughput = 0, cycleSum = 0, oldest;
    if (cutoff !== undefined && windowStart !== undefined) {
        for (const i of kept) {
            if (i.status === 'progress') {
                wip++;
                const age = cutoff - i.started;
                if (!oldest || age > oldest.age)
                    oldest = { item: i, age };
            }
            else if (i.status === 'done' && i.finished >= windowStart) {
                throughput++;
                cycleSum += i.finished - i.started;
            }
        }
    }
    return { issues, ...(cutoff !== undefined ? { cutoff } : {}), ...(windowStart !== undefined ? { windowStart } : {}), items: kept, wip, throughput, windowDays: cutoff !== undefined && windowStart !== undefined ? cutoff - windowStart : 0, cycleSum, average: oneDecimal(cycleSum, throughput), ...(oldest ? { oldest } : {}) };
}
//# sourceMappingURL=flow-metrics.js.map