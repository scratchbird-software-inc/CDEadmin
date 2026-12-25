import { num } from './model.js';
const K = 0.5522847498;
const same = (a, b) => a[0] === b[0] && a[1] === b[1];
const dist = (a, b) => Math.sqrt((b[0] - a[0]) * (b[0] - a[0]) + (b[1] - a[1]) * (b[1] - a[1]));
const round = (v) => Math.floor(v * 100 + .5) / 100 || 0;
function generator(seed) {
    let a = seed >>> 0;
    return () => {
        a = (a + 0x6D2B79F5) | 0;
        let t = Math.imul(a ^ (a >>> 15), 1 | a);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return (((t ^ (t >>> 14)) >>> 0) >>> 21) / 1024 - 1;
    };
}
function shape(primitive) {
    if (primitive.kind === 'rect') {
        const { x, y, width: w, height: h } = primitive.bounds, paint = primitive.paint;
        const rx = Math.min(num(paint.rx ?? paint.ry), w / 2), ry = Math.min(num(paint.ry ?? paint.rx), h / 2);
        if (!(rx > 0 && ry > 0))
            return [{ start: [x, y], closed: true, segs: [[x + w, y], [x + w, y + h], [x, y + h], [x, y]].map(p => ({ t: 'L', p })) }];
        const L = (px, py) => ({ t: 'L', p: [px, py] }), C = (a, b, c, d, e, f) => ({ t: 'C', c1: [a, b], c2: [c, d], p: [e, f] });
        return [{ start: [x + rx, y], closed: true, segs: [
                    L(x + w - rx, y), C(x + w - rx + K * rx, y, x + w, y + ry - K * ry, x + w, y + ry),
                    L(x + w, y + h - ry), C(x + w, y + h - ry + K * ry, x + w - rx + K * rx, y + h, x + w - rx, y + h),
                    L(x + rx, y + h), C(x + rx - K * rx, y + h, x, y + h - ry + K * ry, x, y + h - ry),
                    L(x, y + ry), C(x, y + ry - K * ry, x + rx - K * rx, y, x + rx, y),
                ] }];
    }
    if (primitive.kind === 'ellipse') {
        const { x, y, width, height } = primitive.bounds, cx = x + width / 2, cy = y + height / 2, rx = width / 2, ry = height / 2;
        const C = (a, b, c, d, e, f) => ({ t: 'C', c1: [a, b], c2: [c, d], p: [e, f] });
        return [{ start: [cx + rx, cy], closed: true, segs: [
                    C(cx + rx, cy + ry * K, cx + rx * K, cy + ry, cx, cy + ry), C(cx - rx * K, cy + ry, cx - rx, cy + ry * K, cx - rx, cy),
                    C(cx - rx, cy - ry * K, cx - rx * K, cy - ry, cx, cy - ry), C(cx + rx * K, cy - ry, cx + rx, cy - ry * K, cx + rx, cy),
                ] }];
    }
    if (primitive.kind !== 'path')
        return undefined;
    const tokens = primitive.d.match(/[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?/g) ?? [];
    const out = [];
    let sub, cur = [0, 0], first = [0, 0], command = '', previous = '', control = [0, 0], i = 0;
    const n = () => Number(tokens[i++]);
    const begin = () => { if (!sub) {
        sub = { start: cur, segs: [], closed: false };
        out.push(sub);
    } return sub; };
    while (i < tokens.length) {
        if (/[A-Za-z]/.test(tokens[i]))
            command = tokens[i++];
        else if (command === 'M')
            command = 'L';
        else if (command === 'm')
            command = 'l';
        const C = command.toUpperCase(), ox = command === C ? 0 : cur[0], oy = command === C ? 0 : cur[1];
        if (C === 'Z') {
            if (sub) {
                if (!same(cur, first))
                    sub.segs.push({ t: 'L', p: first });
                sub.closed = true;
            }
            cur = first;
            sub = undefined;
            previous = C;
            continue;
        }
        if (C === 'M') {
            cur = [ox + n(), oy + n()];
            first = cur;
            sub = { start: cur, segs: [], closed: false };
            out.push(sub);
        }
        else if (C === 'L') {
            const s = begin();
            cur = [ox + n(), oy + n()];
            s.segs.push({ t: 'L', p: cur });
        }
        else if (C === 'H') {
            const s = begin();
            cur = [ox + n(), cur[1]];
            s.segs.push({ t: 'L', p: cur });
        }
        else if (C === 'V') {
            const s = begin();
            cur = [cur[0], oy + n()];
            s.segs.push({ t: 'L', p: cur });
        }
        else if (C === 'C' || C === 'S' || C === 'Q') {
            const s = begin();
            let c1, c2, p;
            if (C === 'Q') {
                const q = [ox + n(), oy + n()];
                p = [ox + n(), oy + n()];
                c1 = [cur[0] + 2 / 3 * (q[0] - cur[0]), cur[1] + 2 / 3 * (q[1] - cur[1])];
                c2 = [p[0] + 2 / 3 * (q[0] - p[0]), p[1] + 2 / 3 * (q[1] - p[1])];
            }
            else {
                c1 = C === 'C' ? [ox + n(), oy + n()] : previous === 'C' || previous === 'S' ? [2 * cur[0] - control[0], 2 * cur[1] - control[1]] : cur;
                c2 = [ox + n(), oy + n()];
                p = [ox + n(), oy + n()];
            }
            s.segs.push({ t: 'C', c1, c2, p });
            control = c2;
            cur = p;
        }
        else if (C === 'A') {
            const s = begin(), arc = [n(), n(), n(), n(), n()];
            cur = [ox + n(), oy + n()];
            s.segs.push({ t: 'A', arc, p: cur });
        }
        else
            return undefined;
        previous = C;
    }
    return out.filter(s => s.segs.length);
}
/** One pass over the subpaths: the path text. */
function pass(subs, seed, A, overshoot) {
    const next = generator(seed), pair = () => [next(), next()];
    if (overshoot) {
        const s = subs[0], P = s.start, Q = s.segs[0].p, c = dist(P, Q), o0 = (next() + 1) / 2 * A, o1 = (next() + 1) / 2 * A, tx = (Q[0] - P[0]) / c, ty = (Q[1] - P[1]) / c;
        subs = [{ start: [P[0] - tx * o0, P[1] - ty * o0], closed: false, segs: [{ t: 'L', p: [Q[0] + tx * o1, Q[1] + ty * o1] }] }];
    }
    let text = '';
    const pt = (p) => round(p[0]) + ',' + round(p[1]);
    for (const s of subs) {
        const ends = [];
        let count = 1;
        for (const g of s.segs)
            ends.push(same(g.p, s.start) ? 0 : count++);
        const chord = Array(count).fill(Infinity);
        s.segs.forEach((g, k) => { const c = dist(k ? s.segs[k - 1].p : s.start, g.p); if (c > 0)
            for (const v of [k ? ends[k - 1] : 0, ends[k]])
                chord[v] = Math.min(chord[v], c); });
        const offset = [], draws = [], vertex = (v) => { const u = pair(), a = Math.min(.6 * A, chord[v] / 4); offset[v] = [u[0] * a, u[1] * a]; };
        vertex(0);
        s.segs.forEach((g, k) => { if (ends[k] !== 0)
            vertex(ends[k]); draws.push(g.t === 'L' ? [...pair()] : g.t === 'C' ? [...pair(), ...pair()] : []); });
        const at = (p, v) => [p[0] + offset[v][0], p[1] + offset[v][1]];
        text += 'M' + pt(at(s.start, 0));
        s.segs.forEach((g, k) => {
            const from = k ? ends[k - 1] : 0, P0 = k ? s.segs[k - 1].p : s.start, P = at(P0, from), Q = at(g.p, ends[k]), c = dist(P0, g.p), d = draws[k];
            if (g.t === 'L') {
                if (c === 0) {
                    text += 'L' + pt(Q);
                    return;
                }
                const bow = Math.min(.8 * A, c / 5), nx = -(g.p[1] - P0[1]) / c, ny = (g.p[0] - P0[0]) / c;
                text += 'C' + pt([P[0] + (Q[0] - P[0]) / 3 + nx * d[0] * bow, P[1] + (Q[1] - P[1]) / 3 + ny * d[0] * bow]) + ' ' + pt([P[0] + 2 * (Q[0] - P[0]) / 3 + nx * d[1] * bow, P[1] + 2 * (Q[1] - P[1]) / 3 + ny * d[1] * bow]) + ' ' + pt(Q);
            }
            else if (g.t === 'C') {
                const a = c > 0 ? Math.min(.6 * A, c / 4) : 0, o1 = offset[from], o2 = offset[ends[k]];
                text += 'C' + pt([g.c1[0] + o1[0] + d[0] * a, g.c1[1] + o1[1] + d[1] * a]) + ' ' + pt([g.c2[0] + o2[0] + d[2] * a, g.c2[1] + o2[1] + d[3] * a]) + ' ' + pt(Q);
            }
            else
                text += 'A' + g.arc[0] + ',' + g.arc[1] + ' ' + g.arc[2] + ' ' + g.arc[3] + ',' + g.arc[4] + ' ' + pt(Q);
        });
        if (s.closed)
            text += 'Z';
    }
    return text;
}
/** One primitive: the primitives it becomes (itself when it stays). */
export function sketchPrimitive(primitive, layer, itemIndex, primitiveIndex, seed, roughness) {
    if (layer === 'views' || primitive.kind === 'text' || primitive.kind === 'image' || primitive.paint['ddn-decoration'] !== undefined)
        return [primitive];
    const paint = primitive.paint, stroked = paint.stroke !== undefined && paint.stroke !== 'none' && paint['stroke-width'] !== 0, filled = paint.fill !== undefined && paint.fill !== 'none';
    const R = Math.max(0, Math.min(3, roughness));
    if ((!stroked && !filled) || !(R > 0))
        return [primitive];
    const subs = shape(primitive);
    if (!subs?.length)
        return [primitive];
    const xs = [], ys = [];
    for (const s of subs)
        for (const p of [s.start, ...s.segs.flatMap(g => [g.c1, g.c2, g.p].filter((q) => !!q))]) {
            xs.push(p[0]);
            ys.push(p[1]);
        }
    const A = R * Math.min(2.5, Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) / 50);
    const s0 = subs[0], overshoot = layer !== 'relations' && primitive.kind === 'path' && subs.length === 1 && s0.segs.length === 1 && s0.segs[0].t === 'L' && !s0.closed && !same(s0.start, s0.segs[0].p);
    const base = (seed + Math.imul(itemIndex + 1, 0x9E3779B1) + Math.imul(primitiveIndex + 1, 0x85EBCA6B)) >>> 0;
    const { rx: _rx, ry: _ry, ...rest } = paint, common = { ...rest, 'stroke-linejoin': 'round', ...(rest['stroke-dasharray'] === undefined ? { 'stroke-linecap': 'round' } : {}) };
    const out = [{ kind: 'path', d: pass(subs, base, A, overshoot), paint: common }];
    if (stroked)
        out.push({ kind: 'path', d: pass(subs, (base ^ 0xA5A5A5A5) >>> 0, A, overshoot), paint: { ...common, fill: 'none' } });
    return out;
}
//# sourceMappingURL=handdrawn.js.map