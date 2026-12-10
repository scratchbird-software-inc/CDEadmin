// PlantUML timing diagram → DDN uml.timing@2. Each player (robust, concise, binary, clock, analog) becomes one participant with
// numbered state changes (x_states); messages between players become uml.message relations placed at a time (x_message);
// `A@0 <-> @50 : {text}` time constraints become x_timeconstraint entries. Times must be plain numbers: DDN's time axis is numeric.
import { Names, q, Writer } from '../common.js';
import { plain } from './common.js';
const PROFILE = 'uml.timing@2';
const NUM = '[+-]?\\d+(?:\\.\\d+)?';
const num = (text) => /^[+-]?\d+(?:\.\d+)?$/.test(text.trim()) ? Number(text) : undefined;
const KINDS = 'robust|concise|clock|binary|analog';
const ARROW = '(?:-+>>?|<-+|-+\\\\\\\\|-+\\+>|<->|-+x|\\.+>)';
export function fromPlantUmlTiming(lines, context) {
    const notes = context.notes, players = new Map(), messages = [], pending = [];
    const named = new Map();
    let now, block, last, badTime = false;
    const initial = [];
    if (context.header)
        notes.dropped(lines[0]?.n ?? 0, 'Header not carried');
    if (context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Footer not carried');
    // A time as written: 10, +10, :name, :name+5. Undefined (with a note) when it is a date, a clock time or anything else.
    const time = (text, n, base, quiet = false) => {
        const t = text.trim();
        let m;
        if ((m = /^\+(\d+(?:\.\d+)?)$/.exec(t))) {
            if (base === undefined) {
                if (!quiet)
                    notes.unsupported(n, `Relative time "${t}" has no earlier time to count from`);
                return undefined;
            }
            return base + Number(m[1]);
        }
        if ((m = /^:(\w+)\s*([+-]\s*\d+(?:\.\d+)?)?$/.exec(t))) {
            const at = named.get(m[1]);
            if (at === undefined) {
                if (!quiet)
                    notes.unsupported(n, `Time name ":${m[1]}" is not defined before it is used`);
                return undefined;
            }
            return at + (m[2] ? Number(m[2].replace(/\s+/g, '')) : 0);
        }
        const value = num(t);
        if (value === undefined && !quiet)
            notes.unsupported(n, `Time "${t}" is not a plain number (DDN timing uses a numeric time axis; dates and clock times are not converted)`);
        return value;
    };
    const find = (name) => players.get(name) ?? [...players.values()].find(p => p.title === name);
    const addChange = (player, at, state, n) => {
        if (/^\{.*\}$/.test(state) && /^\{(-|hidden)\}$/.test(state))
            notes.approximated(n, `State ${state} (${state === '{-}' ? 'undefined level' : 'hidden'}) is kept as a state named "${state}"`);
        else if (/^\{.*,.*\}$/.test(state))
            notes.approximated(n, `The multi-level state ${state} is kept as one state with that text`);
        const same = player.changes.find(c => c.at === at);
        if (same) {
            notes.approximated(n, `${player.title} has two states at time ${at}; the later one ("${state}") replaces "${same.state}"`);
            same.state = state;
            same.line = n;
        }
        else
            player.changes.push({ at, state, line: n });
    };
    const stateText = (text) => plain(text.trim().replace(/^"(.*)"$/, '$1'));
    for (const { n, text } of lines) {
        const t = text.trim();
        let m;
        if (/^(@enduml|@startuml)$/i.test(t))
            continue;
        // Players: robust "Web Browser" as WB, clock clk with period 50 pulse 15 offset 10, analog "V" between 0 and 5 as V
        if ((m = new RegExp(`^(?:compact\\s+)?(${KINDS})\\s+(?:"([^"]+)"|(\\w+))(?:\\s+as\\s+(\\w+))?(.*)$`, 'i').exec(t))) {
            const kind = m[1].toLowerCase(), title = plain(m[2] ?? m[3]), id = m[4] ?? m[3] ?? m[2], rest = m[5] ?? '';
            if (players.has(id)) {
                notes.unsupported(n, `Player "${id}" is declared twice; the second declaration is ignored`);
                continue;
            }
            const player = { id, title, kind, changes: [], constraints: [], line: n };
            const period = new RegExp(`\\bperiod\\s+(${NUM})`, 'i').exec(rest), pulse = new RegExp(`\\bpulse\\s+(${NUM})`, 'i').exec(rest), offset = new RegExp(`\\boffset\\s+(${NUM})`, 'i').exec(rest);
            if (period)
                player.period = Number(period[1]);
            if (pulse)
                player.pulse = Number(pulse[1]);
            if (offset)
                player.offset = Number(offset[1]);
            if (/<<.*>>|#\w+/.test(rest))
                notes.dropped(n, `Stereotype or colour on "${title}" not carried`);
            if (kind === 'analog') {
                const between = /\bbetween\s+(\S+)\s+and\s+(\S+)/i.exec(rest);
                notes.approximated(n, `Analog player "${title}" is drawn as named states${between ? `; its range ${between[1]} to ${between[2]} is not carried` : ''}`);
            }
            else if (kind === 'binary')
                notes.approximated(n, `Binary player "${title}" is drawn as named states (for example high and low)`);
            else if (kind === 'clock' && !period)
                notes.unsupported(n, `Clock "${title}" has no "with period", so its edges cannot be computed`);
            players.set(id, player);
            last = id;
            continue;
        }
        // Block of one player's times: @WB
        if ((m = /^@(?:\s*)([A-Za-z_]\w*)\s*$/.exec(t)) && find(m[1])) {
            block = find(m[1]).id;
            now = undefined;
            badTime = false;
            continue;
        }
        // @time, @+n, @time as :name
        if ((m = /^@\s*(\S+?)(?:\s+as\s+:(\w+))?\s*$/.exec(t))) {
            const at = time(m[1], n, now);
            block = undefined;
            badTime = at === undefined;
            if (at !== undefined) {
                now = at;
                if (m[2])
                    named.set(m[2], at);
            }
            else
                now = undefined;
            continue;
        }
        // Block line: 0 is idle, +10 is busy
        if (block && (m = /^(\+?\s*[^\s]+?)\s+is\s+(.+)$/i.exec(t)) && time(m[1].replace(/\s+/g, ''), n, now, true) !== undefined) {
            const at = time(m[1].replace(/\s+/g, ''), n, now), player = players.get(block);
            now = at;
            addChange(player, at, stateText(m[2]), n);
            last = block;
            continue;
        }
        // Messages and constraints, with or without a time on each end: A -> B : text, A@0 <-> @50 : {50 ms}
        const constraint = /^(?:(\w+)\s*)?@\s*(\S+)\s*<->\s*@\s*(\S+)\s*(?::\s*(.*))?$/.exec(t) ?? /^(\w+)\s*@\s*(\S+)\s*<->\s*@\s*(\S+)\s*(?::\s*(.*))?$/.exec(t);
        if (constraint) {
            const owner = constraint[1] ? find(constraint[1]) : last ? players.get(last) : undefined;
            const a = time(constraint[2], n, now), b = time(constraint[3], n, a ?? now);
            if (!owner) {
                notes.dropped(n, 'Time constraint with no player to attach to not carried');
                continue;
            }
            if (a === undefined || b === undefined)
                continue;
            if (!constraint[1])
                notes.approximated(n, `The constraint names no player; it is attached to "${owner.title}", the player last used`);
            const label = plain(constraint[4] ?? '');
            if (owner.constraints.length >= 6) {
                notes.dropped(n, `More than 6 time constraints on "${owner.title}"; this one is not carried`);
                continue;
            }
            owner.constraints.push(`${label ? label + ' ' : ''}(from ${a} to ${b})`);
            continue;
        }
        if ((m = new RegExp(`^(\\w+)(?:\\s*@\\s*(\\S+))?\\s*(${ARROW})\\s*(\\w+)(?:\\s*@\\s*(\\S+))?\\s*(?::\\s*(.*))?$`).exec(t)) && !/^is$/i.test(m[1])) {
            const from = find(m[1]), to = find(m[4]);
            if (!from || !to) {
                notes.unsupported(n, `Message between "${m[1]}" and "${m[4]}": ${!from ? m[1] : m[4]} is not a declared player`);
                continue;
            }
            const at = m[2] ? time(m[2], n, now) : now;
            if (m[2] && at === undefined)
                continue;
            if (at === undefined) {
                notes.unsupported(n, 'Message with no time (it comes before any @time); not converted');
                continue;
            }
            if (/<-|<->|x|\\\\|\.\./.test(m[3]) && !/^-+>>?$/.test(m[3]))
                notes.approximated(n, `Arrow "${m[3]}" is drawn as a plain message`);
            if (m[5]) {
                const arrive = time(m[5], n, at);
                if (arrive !== undefined)
                    notes.approximated(n, `The message arrives at time ${arrive}; DDN keeps only the time it is sent (${at})`);
            }
            let source = from, target = to;
            if (m[3].startsWith('<') && m[3].length > 1 && !m[3].endsWith('>')) {
                source = to;
                target = from;
            }
            messages.push({ from: source.id, to: target.id, at, text: plain(m[6] ?? ''), line: n });
            continue;
        }
        // Player state at the current time: WB is Idle, WB@10 is Idle
        if ((m = /^(\w+)(?:\s*@\s*(\S+))?\s+is\s+(.+)$/i.exec(t))) {
            const player = find(m[1]);
            if (!player) {
                notes.unsupported(n, `"${m[1]}" is not a declared player`);
                continue;
            }
            const at = m[2] ? time(m[2], n, now) : now;
            if (m[2] && at === undefined)
                continue;
            last = player.id;
            if (at === undefined && badTime) {
                notes.unsupported(n, `"${player.title} is ${stateText(m[3])}" follows a time that could not be read; not converted`);
                continue;
            }
            if (at === undefined) {
                initial.push({ player, state: stateText(m[3]), line: n });
                continue;
            }
            addChange(player, at, stateText(m[3]), n);
            continue;
        }
        if ((m = /^(\w+)\s+has\s+(.+)$/i.exec(t))) {
            notes.dropped(n, `Extra state label on "${m[1]}" not carried`);
            continue;
        }
        if (/^highlight\b/i.test(t)) {
            notes.dropped(n, 'Highlighted time range not carried (DDN timing has no shaded ranges): ' + t);
            continue;
        }
        if (/^end\s*highlight$/i.test(t))
            continue;
        if (/^note\b/i.test(t)) {
            notes.dropped(n, 'Note not carried: ' + t);
            continue;
        }
        if (/^(use\s+date\s+format|manual\s+time-axis|use\s+.*time)/i.test(t)) {
            notes.dropped(n, 'Time-axis setting not carried: ' + t);
            continue;
        }
        if (/^(\w+)\s+(ticks|between)\b/i.test(t)) {
            notes.dropped(n, 'Analog axis setting not carried: ' + t);
            continue;
        }
        if (/^@\s*[\d/:\-T]+\s*$/.test(t))
            continue;
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    // States declared before any @time: placed at the earliest time of the diagram.
    const allTimes = [...players.values()].flatMap(p => p.changes.map(c => c.at)).concat(messages.map(x => x.at));
    for (const { player, state, line } of initial) {
        const at = allTimes.length ? Math.min(...allTimes) : 0;
        notes.approximated(line, `"${player.title} is ${state}" comes before any @time; it is placed at time ${at}, the earliest time in the diagram`);
        if (!player.changes.some(c => c.at <= at))
            player.changes.push({ at, state, line });
    }
    // Clocks: edges computed from period, pulse and offset up to the last time used.
    const end = allTimes.length ? Math.max(...allTimes) : undefined;
    for (const p of players.values()) {
        if (p.kind !== 'clock' || !p.period || p.period <= 0)
            continue;
        const pulse = p.pulse ?? p.period / 2, start = p.offset ?? 0;
        if (end === undefined || end <= start) {
            notes.unsupported(p.line, `Clock "${p.title}" has no time range to draw (no other times in the diagram), so its edges are not generated`);
            continue;
        }
        const count = Math.ceil((end - start) / p.period) * 2 + 2;
        if (count > 400) {
            notes.unsupported(p.line, `Clock "${p.title}" would need more than 400 edges up to time ${end}; not generated`);
            continue;
        }
        for (let at = start; at <= end; at += p.period) {
            p.changes.push({ at, state: 'high', line: p.line });
            if (at + pulse <= end && pulse < p.period)
                p.changes.push({ at: at + pulse, state: 'low', line: p.line });
        }
        notes.approximated(p.line, `Clock "${p.title}" is drawn as high/low states computed from its period ${p.period}${p.pulse ? `, pulse ${p.pulse}` : ''}${p.offset ? `, offset ${p.offset}` : ''} up to time ${end}`);
    }
    const kept = [];
    for (const p of players.values()) {
        p.changes.sort((a, b) => a.at - b.at);
        if (!p.changes.length) {
            if (p.kind !== 'clock' || p.period)
                notes.dropped(p.line, `Player "${p.title}" has no states, and DDN timing needs at least one; it is not carried`);
            continue;
        }
        kept.push(p);
    }
    if (!kept.length)
        return { ddn: '', diagram: 'timing', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: players.size ? 'No player has any state, so there is nothing to draw' : 'The timing diagram has no players' }] };
    const names = new Names(), out = new Writer(), ids = new Map();
    const viewName = names.fresh(context.title ?? 'Timing');
    for (const p of kept)
        ids.set(p.id, names.fresh(p.title));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    for (const p of kept) {
        out.line(1, `element ${q(ids.get(p.id))} as object`).line(2, 'with');
        out.block(3, { id: ids.get(p.id), metadata: { x_states: p.changes.map(c => ({ at: c.at, state: c.state })), ...(p.constraints.length ? { x_timeconstraint: p.constraints } : {}) } });
    }
    let index = 0;
    for (const message of messages.sort((a, b) => a.at - b.at)) {
        if (!ids.has(message.from) || !ids.has(message.to)) {
            notes.dropped(message.line, 'Message whose player has no states is not carried');
            continue;
        }
        const name = names.fresh(`message ${++index}`);
        out.line(1, `connect ${q(ids.get(message.from))} to ${q(ids.get(message.to))} as uml.message named ${q(name)}` + (message.text ? ' : ' + q(message.text) : ''));
        out.line(2, 'with').block(3, { id: name, metadata: { x_message: { at: message.at } } });
    }
    return { ddn: out.toString(), diagram: 'timing', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=timing.js.map