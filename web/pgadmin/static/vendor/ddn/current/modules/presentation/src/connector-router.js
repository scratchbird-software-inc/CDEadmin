// Orthogonal connector router (owner decision 2026-12-05). Pure geometry: no DOM, no records.
//
// Procedure (also written up for the layout specification):
//  1. Obstacles are the boxes grown by a margin. A connector end either has a fixed point and direction (a port,
//     or an author's choice) or only a box, in which case it leaves by the side facing the other end.
//  2. A routing grid is made from interesting lines: each obstacle's four edges, the centre line of every gap between
//     two neighbouring obstacles, and each end's stub line. Grid points inside an obstacle are dropped; two
//     neighbouring points on a line are joined when the segment between them stays outside every obstacle.
//  3. Each connector is found by a cheapest-path search over (point, heading) states. Cost = length + a bend cost
//     per turn + a crossing cost per crossing with connectors already routed + a small cost for running along a
//     line another connector already uses. Connectors are routed shortest first, then each is ripped up and
//     re-routed once with all the others in place. Ties break by declaration order, so the result is deterministic.
//  4. Nudging: segments of different connectors that lie on the same line and overlap form a channel. They are
//     ordered so that their turns do not cross, then spread apart by the spacing, centred on the line, without
//     leaving the free corridor. Moving a connector's first or last segment moves its end along the box side, so
//     ends that share a side are spread too.
// Everything is bounded: large views (more grid points than `maxGrid`) return undefined and the caller falls back.
const NORMAL = { north: [0, -1], south: [0, 1], east: [1, 0], west: [-1, 0] };
const centre = (b) => [b.x + b.width / 2, b.y + b.height / 2];
/** The side of `from` that faces `to`, weighting by box shape as the automatic endpoint rule does. */
export function facingSide(from, to) {
    const a = centre(from), b = centre(to), dx = b[0] - a[0], dy = b[1] - a[1];
    return Math.abs(dx) / Math.max(1, from.width) >= Math.abs(dy) / Math.max(1, from.height) ? (dx >= 0 ? 'east' : 'west') : (dy >= 0 ? 'south' : 'north');
}
const sideMid = (b, side) => side === 'north' ? [b.x + b.width / 2, b.y] : side === 'south' ? [b.x + b.width / 2, b.y + b.height] : side === 'east' ? [b.x + b.width, b.y + b.height / 2] : [b.x, b.y + b.height / 2];
const sideOfPoint = (b, p) => {
    const d = [['north', Math.abs(p[1] - b.y)], ['south', Math.abs(p[1] - b.y - b.height)], ['west', Math.abs(p[0] - b.x)], ['east', Math.abs(p[0] - b.x - b.width)]];
    return d.sort((u, v) => u[1] - v[1])[0][0];
};
export function routeConnectors(boxes, connectors, options = {}) {
    const margin = options.margin ?? 14, spacing = options.spacing ?? 16, bendCost = options.bendCost ?? 30, crossingCost = options.crossingCost ?? 400, maxGrid = options.maxGrid ?? 40000;
    // A box that contains another box (a frame, screen, region or composite) is not an obstacle: lines may cross
    // its border to reach what is inside. Its sides still serve as attachment points.
    const contains = (outer, inner) => outer !== inner && inner.x >= outer.x - .5 && inner.y >= outer.y - .5 && inner.x + inner.width <= outer.x + outer.width + .5 && inner.y + inner.height <= outer.y + outer.height + .5;
    const container = boxes.map(o => boxes.some(i => contains(o, i)));
    const grownAll = boxes.map(b => ({ x: b.x - margin, y: b.y - margin, width: b.width + margin * 2, height: b.height + margin * 2 }));
    const grown = grownAll.filter((_, i) => !container[i]);
    // Ends: the attachment point on the box and the stub point just outside the margin.
    const ends = connectors.map(c => [c.source, c.target].map((end, k) => {
        const box = boxes[end.box], otherEnd = k ? c.source : c.target, other = boxes[otherEnd.box];
        // Both ends on one box (a box and its own port): the free end uses the fixed end's side, keeping the line short.
        const sameBox = end.box === otherEnd.box, otherSide = otherEnd.side ?? (otherEnd.point ? sideOfPoint(box, otherEnd.point) : undefined);
        const side = end.side ?? (end.point ? sideOfPoint(box, end.point) : sameBox && otherSide ? otherSide : facingSide(box, other));
        const at = end.point ?? sideMid(box, side), n = NORMAL[side];
        const g = grownAll[end.box], reach = side === 'north' ? at[1] - g.y : side === 'south' ? g.y + g.height - at[1] : side === 'east' ? g.x + g.width - at[0] : at[0] - g.x;
        return { at, side, stub: [at[0] + n[0] * Math.max(reach, margin / 2), at[1] + n[1] * Math.max(reach, margin / 2)], fixed: !!end.point };
    }));
    // Grid lines.
    const xs = new Set(), ys = new Set();
    for (const g of grown) {
        xs.add(g.x);
        xs.add(g.x + g.width);
        ys.add(g.y);
        ys.add(g.y + g.height);
    }
    const gaps = (lo, hi, into) => {
        const spans = grown.map(g => [lo(g), hi(g)]).sort((a, b) => a[0] - b[0]);
        for (let i = 0; i < spans.length; i++)
            for (let j = 0; j < spans.length; j++) {
                const gap = spans[j][0] - spans[i][1];
                if (gap > 0 && !spans.some(s => s[0] < spans[j][0] && s[1] > spans[i][1]))
                    into.add((spans[i][1] + spans[j][0]) / 2);
            }
    };
    gaps(g => g.x, g => g.x + g.width, xs);
    gaps(g => g.y, g => g.y + g.height, ys);
    for (const pair of ends)
        for (const e of pair) {
            xs.add(e.stub[0]);
            ys.add(e.stub[1]);
        }
    const all = grown.reduce((u, g) => ({ x0: Math.min(u.x0, g.x), y0: Math.min(u.y0, g.y), x1: Math.max(u.x1, g.x + g.width), y1: Math.max(u.y1, g.y + g.height) }), { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity });
    xs.add(all.x0 - spacing);
    xs.add(all.x1 + spacing);
    ys.add(all.y0 - spacing);
    ys.add(all.y1 + spacing);
    const X = [...xs].map(v => Math.round(v * 100) / 100).sort((a, b) => a - b).filter((v, i, a) => !i || v - a[i - 1] > .01);
    const Y = [...ys].map(v => Math.round(v * 100) / 100).sort((a, b) => a - b).filter((v, i, a) => !i || v - a[i - 1] > .01);
    if (X.length * Y.length > maxGrid)
        return undefined;
    const inside = (x, y) => grown.some(g => x > g.x + .01 && x < g.x + g.width - .01 && y > g.y + .01 && y < g.y + g.height - .01);
    const open = (x0, y0, x1, y1) => !grown.some(g => {
        const lx = Math.min(x0, x1), hx = Math.max(x0, x1), ly = Math.min(y0, y1), hy = Math.max(y0, y1);
        return lx < g.x + g.width - .01 && hx > g.x + .01 && ly < g.y + g.height - .01 && hy > g.y + .01;
    });
    const W = X.length, id = (i, j) => j * W + i, free = new Uint8Array(W * Y.length);
    for (let j = 0; j < Y.length; j++)
        for (let i = 0; i < W; i++)
            free[id(i, j)] = inside(X[i], Y[j]) ? 0 : 1;
    // Directions: 0 east, 1 south, 2 west, 3 north.
    const step = [[1, 0], [0, 1], [-1, 0], [0, -1]];
    const linkOpen = new Map();
    const canMove = (i, j, d) => {
        const ni = i + step[d][0], nj = j + step[d][1];
        if (ni < 0 || nj < 0 || ni >= W || nj >= Y.length || !free[id(ni, nj)])
            return false;
        const key = id(i, j) * 4 + d;
        let v = linkOpen.get(key);
        if (v === undefined) {
            v = open(X[i], Y[j], X[ni], Y[nj]);
            linkOpen.set(key, v);
        }
        return v;
    };
    const index = (v, list) => list.findIndex(x => Math.abs(x - v) < .02);
    const dirOf = (side) => side === 'east' ? 0 : side === 'south' ? 1 : side === 'west' ? 2 : 3;
    let placed = [];
    // A grid step a→b crosses a perpendicular routed segment when the segment's line lies in (a, b] along the step
    // and the step's line lies strictly inside the segment. Steps end on grid points, which often lie on other
    // routes, so the arrival point counts; the departure point was counted by the previous step.
    const segCross = (a, b, s) => {
        const stepH = Math.abs(a[1] - b[1]) < .01, segH = Math.abs(s.a[1] - s.b[1]) < .01;
        if (stepH === segH)
            return false;
        const [along, fixedStep, lo, hi, at] = stepH ? [s.a[0], a[1], Math.min(s.a[1], s.b[1]), Math.max(s.a[1], s.b[1]), [a[0], b[0]]] : [s.a[1], a[0], Math.min(s.a[0], s.b[0]), Math.max(s.a[0], s.b[0]), [a[1], b[1]]];
        if (!(fixedStep > lo + .01 && fixedStep < hi - .01))
            return false;
        const [from, to] = at;
        return to > from ? along > from + .01 && along <= to + .01 : along < from - .01 && along >= to - .01;
    };
    const shares = (a, b, s) => {
        if (Math.abs(a[1] - b[1]) < .01 && Math.abs(s.a[1] - s.b[1]) < .01 && Math.abs(a[1] - s.a[1]) < .01)
            return Math.max(0, Math.min(Math.max(a[0], b[0]), Math.max(s.a[0], s.b[0])) - Math.max(Math.min(a[0], b[0]), Math.min(s.a[0], s.b[0])));
        if (Math.abs(a[0] - b[0]) < .01 && Math.abs(s.a[0] - s.b[0]) < .01 && Math.abs(a[0] - s.a[0]) < .01)
            return Math.max(0, Math.min(Math.max(a[1], b[1]), Math.max(s.a[1], s.b[1])) - Math.max(Math.min(a[1], b[1]), Math.min(s.a[1], s.b[1])));
        return 0;
    };
    const hugsNow = (a, b) => grown.some(g => {
        if (Math.abs(a[1] - b[1]) < .01)
            return (Math.abs(a[1] - g.y) < .01 || Math.abs(a[1] - g.y - g.height) < .01) && Math.max(a[0], b[0]) > g.x + .01 && Math.min(a[0], b[0]) < g.x + g.width - .01;
        return (Math.abs(a[0] - g.x) < .01 || Math.abs(a[0] - g.x - g.width) < .01) && Math.max(a[1], b[1]) > g.y + .01 && Math.min(a[1], b[1]) < g.y + g.height - .01;
    });
    // Whether a step hugs an obstacle depends on the step alone, so it is worked out once per grid step.
    const hugCache = new Int8Array(W * Y.length * 4).fill(-1);
    const hugs = (a, b, node, d) => {
        const key = node * 4 + d;
        let v = hugCache[key];
        if (v < 0) {
            v = hugsNow(a, b) ? 1 : 0;
            hugCache[key] = v;
        }
        return v === 1;
    };
    const touches = (p, o) => {
        const lx = Math.min(o.a[0], o.b[0]) - .01, hx = Math.max(o.a[0], o.b[0]) + .01, ly = Math.min(o.a[1], o.b[1]) - .01, hy = Math.max(o.a[1], o.b[1]) + .01;
        return p[0] >= lx && p[0] <= hx && p[1] >= ly && p[1] <= hy;
    };
    const CELL = 64, OFF = 1 << 20, STRIDE = 1 << 21, REACH = .05;
    /**
     * Index of routed segments in square buckets. Returns a lookup from a grid step (identified by `key`, a node and
     * a direction) to the indices of the segments whose box, widened a little, meets the step's box, in ascending
     * order. Results are remembered per step for the length of one search. Falls back to every segment when a
     * coordinate is not a usable number.
     */
    const segmentIndex = (segs) => {
        const everyone = Int32Array.from(segs, (_, n) => n), memo = new Map();
        const ok = segs.every(s => [s.a[0], s.a[1], s.b[0], s.b[1]].every(v => Number.isFinite(v) && Math.abs(v) < 6e7));
        if (!ok || segs.length < 8)
            return () => everyone;
        const buckets = new Map(), cell = (v) => Math.floor(v / CELL), bucket = (cx, cy) => (cx + OFF) * STRIDE + (cy + OFF);
        segs.forEach((s, n) => {
            const x0 = cell(Math.min(s.a[0], s.b[0]) - REACH), x1 = cell(Math.max(s.a[0], s.b[0]) + REACH), y0 = cell(Math.min(s.a[1], s.b[1]) - REACH), y1 = cell(Math.max(s.a[1], s.b[1]) + REACH);
            for (let cx = x0; cx <= x1; cx++)
                for (let cy = y0; cy <= y1; cy++) {
                    const key = bucket(cx, cy), list = buckets.get(key);
                    if (list)
                        list.push(n);
                    else
                        buckets.set(key, [n]);
                }
        });
        const stamp = new Int32Array(segs.length);
        let query = 0;
        return (key, a, b) => {
            const known = memo.get(key);
            if (known)
                return known;
            const found = [];
            query++;
            const x0 = cell(Math.min(a[0], b[0]) - REACH), x1 = cell(Math.max(a[0], b[0]) + REACH), y0 = cell(Math.min(a[1], b[1]) - REACH), y1 = cell(Math.max(a[1], b[1]) + REACH);
            for (let cx = x0; cx <= x1; cx++)
                for (let cy = y0; cy <= y1; cy++)
                    for (const n of buckets.get(bucket(cx, cy)) ?? [])
                        if (stamp[n] !== query) {
                            stamp[n] = query;
                            found.push(n);
                        }
            const list = Int32Array.from(found).sort();
            memo.set(key, list);
            return list;
        };
    };
    const search = (k) => {
        const s = ends[k][0], t = ends[k][1], si = index(s.stub[0], X), sj = index(s.stub[1], Y), ti = index(t.stub[0], X), tj = index(t.stub[1], Y);
        if (si < 0 || sj < 0 || ti < 0 || tj < 0)
            return undefined;
        const startDir = dirOf(s.side), endDir = (dirOf(t.side) + 2) % 4, others = placed.filter(p => p.owner !== k);
        // The routed segments are put into square buckets, so a grid step is only tested against the segments near it.
        // A segment can cost something (cross, share a line, touch the step's end) only when its box meets the step's
        // box, so the segments tested are a superset of those that count, and they are visited in the same order as
        // before: the cost of a step is the same sum, added in the same order, to the last bit.
        const nearby = segmentIndex(others);
        const best = new Float64Array(W * Y.length * 4).fill(Infinity), from = new Int32Array(W * Y.length * 4).fill(-1);
        const heap = []; // [cost, state]
        const push = (c, st) => { heap.push([c, st]); let i = heap.length - 1; while (i) {
            const p = (i - 1) >> 1;
            if (heap[p][0] < heap[i][0] || heap[p][0] === heap[i][0] && heap[p][1] <= heap[i][1])
                break;
            [heap[p], heap[i]] = [heap[i], heap[p]];
            i = p;
        } };
        const pop = () => { const top = heap[0], last = heap.pop(); if (heap.length) {
            heap[0] = last;
            let i = 0;
            for (;;) {
                const l = 2 * i + 1, r = l + 1;
                let m = i;
                for (const c of [l, r])
                    if (c < heap.length && (heap[c][0] < heap[m][0] || heap[c][0] === heap[m][0] && heap[c][1] < heap[m][1]))
                        m = c;
                if (m === i)
                    break;
                [heap[m], heap[i]] = [heap[i], heap[m]];
                i = m;
            }
        } return top; };
        const start = id(si, sj) * 4 + startDir;
        best[start] = 0;
        push(0, start);
        let goal = -1;
        while (heap.length) {
            const [cost, st] = pop();
            if (cost > best[st])
                continue;
            const node = st >> 2, dir = st & 3, i = node % W, j = (node - i) / W;
            if (i === ti && j === tj) {
                if (dir === endDir) {
                    goal = st;
                    break;
                }
            }
            for (let d = 0; d < 4; d++) {
                if (d === (dir + 2) % 4 || !canMove(i, j, d))
                    continue;
                const ni = i + step[d][0], nj = j + step[d][1], a = [X[i], Y[j]], b = [X[ni], Y[nj]];
                let c = cost + Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1]) + (d === dir ? 0 : bendCost);
                // Running along an obstacle's margin, beside it, costs half again: long runs prefer open space.
                if (hugs(a, b, node, d))
                    c += (Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1])) * .5;
                for (const oi of nearby(node * 4 + d, a, b)) {
                    const o = others[oi];
                    if (segCross(a, b, o))
                        c += crossingCost;
                    else if (shares(a, b, o) > 0)
                        c += shares(a, b, o) * .5;
                    // Touching another connector (arriving on its line or at its end) reads as one joined line.
                    else if (touches(b, o))
                        c += crossingCost / 2;
                }
                // Arriving at the target stub: the last move must head into the target side.
                const nst = (id(ni, nj)) * 4 + d;
                if (c < best[nst]) {
                    best[nst] = c;
                    from[nst] = st;
                    push(c, nst);
                }
            }
            // A turn in place at the target to face it costs a bend.
            if (i === ti && j === tj && dir !== endDir) {
                const nst = node * 4 + endDir, c = cost + bendCost;
                if (c < best[nst]) {
                    best[nst] = c;
                    from[nst] = st;
                    push(c, nst);
                }
            }
        }
        if (goal < 0)
            return undefined;
        const path = [];
        for (let st = goal; st >= 0; st = from[st]) {
            const node = st >> 2, i = node % W, j = (node - i) / W, p = [X[i], Y[j]];
            if (!path.length || path[0][0] !== p[0] || path[0][1] !== p[1])
                path.unshift(p);
        }
        return path;
    };
    const order = connectors.map((_, k) => k).sort((a, b) => {
        const len = (k) => Math.abs(ends[k][0].stub[0] - ends[k][1].stub[0]) + Math.abs(ends[k][0].stub[1] - ends[k][1].stub[1]);
        return len(a) - len(b) || a - b;
    });
    const routes = connectors.map(() => undefined);
    const record = (k) => { placed = placed.filter(p => p.owner !== k); const g = routes[k]; if (!g)
        return; const r = simplify([ends[k][0].at, ...g, ends[k][1].at]); for (let i = 1; i < r.length; i++)
        placed.push({ a: r[i - 1], b: r[i], owner: k }); };
    for (const k of order) {
        routes[k] = search(k);
        record(k);
    }
    for (const k of order) {
        const again = search(k);
        if (again) {
            routes[k] = again;
            record(k);
        }
    }
    // Full polylines: attachment, stub, grid path, stub, attachment; straight runs merged.
    const lines = routes.map((r, k) => {
        const s = ends[k][0], t = ends[k][1];
        const raw = r ? [s.at, ...r, t.at] : [s.at, s.stub, t.stub, t.at];
        // At a fixed end, keep the short stub as its own segment so the rest of the line can still be spaced apart
        // from a parallel connector between the same fixed points (they share only the stubs, as before). The stub
        // point is doubled: when the middle moves, the zero-length piece between the copies becomes a square jog.
        const line = simplify(raw);
        if (s.fixed && line.length >= 2 && Math.hypot(line[1][0] - s.at[0], line[1][1] - s.at[1]) > Math.hypot(s.stub[0] - s.at[0], s.stub[1] - s.at[1]) + .5)
            line.splice(1, 0, s.stub, s.stub);
        if (t.fixed && line.length >= 2 && Math.hypot(line.at(-2)[0] - t.at[0], line.at(-2)[1] - t.at[1]) > Math.hypot(t.stub[0] - t.at[0], t.stub[1] - t.at[1]) + .5)
            line.splice(line.length - 1, 0, t.stub, t.stub);
        return line;
    });
    nudge(lines, ends.map(e => [e[0].fixed, e[1].fixed]), grown, spacing);
    orderSides(lines, ends.map((e, k) => [{ box: connectors[k].source.box, side: e[0].side, fixed: e[0].fixed }, { box: connectors[k].target.box, side: e[1].side, fixed: e[1].fixed }]), boxes, spacing);
    return lines.map((points, k) => ({ routed: !!routes[k], points, source: points[0], target: points.at(-1), sourceSide: ends[k][0].side, targetSide: ends[k][1].side }));
}
/** Merge collinear runs and drop repeated points. */
function simplify(points) {
    const out = [];
    for (const p of points) {
        if (out.length && Math.abs(out.at(-1)[0] - p[0]) < .01 && Math.abs(out.at(-1)[1] - p[1]) < .01)
            continue;
        if (out.length >= 2) {
            const a = out.at(-2), b = out.at(-1);
            if ((Math.abs(a[0] - b[0]) < .01 && Math.abs(b[0] - p[0]) < .01) || (Math.abs(a[1] - b[1]) < .01 && Math.abs(b[1] - p[1]) < .01))
                out.pop();
        }
        out.push(p);
    }
    return out;
}
/**
 * Spread overlapping parallel segments of different connectors apart by `spacing`, centred on their shared line.
 * A connector's end segment may move along its box side unless that end is fixed. Orders follow the direction each
 * segment turns to at its ends, so neighbours in a channel do not cross; declaration order breaks ties.
 */
function nudge(lines, fixed, grown, spacing) {
    for (const axis of [0, 1]) {
        // axis 0: vertical segments share an x; axis 1: horizontal segments share a y.
        const refs = [];
        lines.forEach((pts, line) => pts.slice(1).forEach((b, k) => {
            const a = pts[k], same = axis === 0 ? Math.abs(a[0] - b[0]) < .01 && Math.abs(a[1] - b[1]) > .01 : Math.abs(a[1] - b[1]) < .01 && Math.abs(a[0] - b[0]) > .01;
            if (!same)
                return;
            const first = k === 0, last = k === pts.length - 2, pinned = first && fixed[line][0] || last && fixed[line][1];
            const at = (p, q) => q ? p[1] : p[0], o = 1 - axis;
            refs.push({ line, i: k, lo: Math.min(at(a, o), at(b, o)), hi: Math.max(at(a, o), at(b, o)), key: at(a, axis), pinned });
        }));
        const groups = new Map();
        for (const r of refs) {
            const k = Math.round(r.key * 100) / 100;
            groups.set(k, [...groups.get(k) ?? [], r]);
        }
        for (const [key, list] of groups) {
            // Clusters of mutually overlapping spans on this line.
            list.sort((a, b) => a.lo - b.lo || a.line - b.line);
            const clusters = [];
            for (const r of list) {
                const c = clusters.at(-1);
                if (c && c.some(x => x.hi > r.lo + .5 && x.line !== r.line))
                    c.push(r);
                else
                    clusters.push([r]);
            }
            for (const cluster of clusters) {
                const lineCount = new Set(cluster.map(r => r.line)).size;
                if (lineCount < 2)
                    continue;
                // Order by where each segment goes next: turning toward lower coordinates goes first.
                const lean = (r) => { const pts = lines[r.line], before = pts[r.i - 1], after = pts[r.i + 2], o = (p) => p ? Math.sign(p[axis] - key) : 0; return o(after) - o(before); };
                const unique = [...new Map(cluster.map(r => [r.line, r])).values()], pinnedHere = unique.some(r => r.pinned);
                const members = unique.filter(r => !r.pinned).sort((a, b) => lean(a) - lean(b) || a.line - b.line);
                if (!members.length || members.length === 1 && !pinnedHere)
                    continue;
                // Free corridor around the shared line, limited by obstacles beside the overlapping span.
                const lo = Math.min(...members.map(r => r.lo)), hi = Math.max(...members.map(r => r.hi));
                let room = (members.length - 1) * spacing / 2 + spacing;
                for (const g of grown) {
                    const near = axis === 0 ? g.y < hi && g.y + g.height > lo : g.x < hi && g.x + g.width > lo;
                    if (!near)
                        continue;
                    const edgeLo = axis === 0 ? g.x : g.y, edgeHi = edgeLo + (axis === 0 ? g.width : g.height);
                    if (edgeHi <= key + .01)
                        room = Math.min(room, key - edgeHi + spacing * 2);
                    if (edgeLo >= key - .01)
                        room = Math.min(room, edgeLo - key + spacing * 2);
                }
                const gap = Math.max(4, Math.min(spacing, room * 2 / Math.max(1, members.length - 1)));
                // Slots: centred on the line; with a pinned (fixed) segment on the line, the centre is taken and the free
                // segments use the slots beside it, alternating sides outward.
                const slots = (count, mirror) => {
                    if (!pinnedHere)
                        return Array.from({ length: count }, (_, n) => (n - (count - 1) / 2) * gap);
                    const out = [];
                    for (let n = 1; out.length < count; n++) {
                        out.push((mirror ? -1 : 1) * Math.ceil(n / 2) * gap * (n % 2 ? 1 : -1));
                    }
                    return out.sort((x, y) => x - y);
                };
                let slotSet = slots(members.length, false);
                const apply = (order, sign) => order.forEach((r, n) => {
                    const offset = sign * slotSet[n], pts = lines[r.line];
                    for (const idx of [r.i, r.i + 1]) {
                        const p = pts[idx];
                        pts[idx] = axis === 0 ? [p[0] + offset, p[1]] : [p[0], p[1] + offset];
                    }
                });
                // Small channels try every order and keep the one with the fewest crossings among all lines;
                // larger ones keep the turn order. Ties keep the first order tried (turn order), so results are stable.
                let chosen = members, chosenSlots = slotSet;
                if (members.length <= 5) {
                    let best = Infinity;
                    const movedLines = new Set(members.map(r => r.line));
                    for (const mirror of pinnedHere && members.length % 2 ? [false, true] : [false]) {
                        slotSet = slots(members.length, mirror);
                        for (const candidate of orders(members)) {
                            apply(candidate, 1);
                            const count = crossingCount(lines, movedLines);
                            apply(candidate, -1);
                            if (count < best) {
                                best = count;
                                chosen = candidate;
                                chosenSlots = slotSet;
                            }
                        }
                    }
                }
                slotSet = chosenSlots;
                apply(chosen, 1);
            }
        }
    }
}
function orders(items) {
    if (items.length <= 1)
        return [[...items]];
    return items.flatMap((item, i) => orders([...items.slice(0, i), ...items.slice(i + 1)]).map(rest => [item, ...rest]));
}
/**
 * Proper crossings between segments of different lines (touching ends do not count). With `only`, just the pairs in
 * which at least one line is in that set are counted. A caller that tries moves of those lines compares candidates by
 * this partial count: pairs of lines that are all outside the set cross the same number of times in every candidate,
 * so the total is that fixed amount plus the partial count, and the same candidate wins (ties included) at a fraction
 * of the cost of counting every pair of lines for every candidate.
 */
function crossingCount(lines, only) {
    const t = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
    let count = 0;
    for (let a = 0; a < lines.length; a++)
        for (let b = a + 1; b < lines.length; b++) {
            if (only && !only.has(a) && !only.has(b))
                continue;
            for (let i = 1; i < lines[a].length; i++)
                for (let k = 1; k < lines[b].length; k++) {
                    const p = lines[a][i - 1], q = lines[a][i], r = lines[b][k - 1], u = lines[b][k];
                    if (t(p, q, r) * t(p, q, u) < 0 && t(r, u, p) * t(r, u, q) < 0)
                        count++;
                }
        }
    return count;
}
/**
 * Side ordering: on each box side, free ends are placed among the fixed ones (ports) in the order that gives the
 * fewest crossings. Candidate slots are spread evenly along the side, at least `spacing` from every fixed end and
 * from each other. A free end moves with its first segment, so the rest of its route keeps its shape.
 */
function orderSides(lines, info, boxes, spacing) {
    const groups = new Map();
    info.forEach((pair, line) => pair.forEach((e, end) => { const key = e.box + ':' + e.side; groups.set(key, [...groups.get(key) ?? [], { line, end: end }]); }));
    for (const [key, members] of groups) {
        const [boxIndex, side] = key.split(':'), box = boxes[Number(boxIndex)], along = side === 'north' || side === 'south' ? 0 : 1;
        const free = members.filter(m => !info[m.line][m.end].fixed), fixedAt = members.filter(m => info[m.line][m.end].fixed).map(m => endPoint(lines[m.line], m.end)[along]);
        if (!free.length || members.length < 2 || free.length > 4 || !fixedAt.length && free.length < 2)
            continue;
        const lo = (along ? box.y : box.x) + spacing / 2, hi = (along ? box.y + box.height : box.x + box.width) - spacing / 2;
        // Candidate slots: an even grid along the side, keeping clear of fixed ends.
        // Candidate slots every `spacing` along the side (thinned to at most 12), keeping clear of fixed ends, so a free
        // end can go on either side of a port.
        let slots = [];
        for (let v = lo; v <= hi + .01; v += spacing)
            if (fixedAt.every(f => Math.abs(f - v) >= spacing))
                slots.push(v);
        if (slots.length > 12)
            slots = Array.from({ length: 12 }, (_, n) => slots[Math.round(n * (slots.length - 1) / 11)]);
        if (slots.length < free.length)
            continue;
        const move = (m, to) => {
            const pts = lines[m.line], i = m.end === 0 ? 0 : pts.length - 1, j = m.end === 0 ? 1 : pts.length - 2, from = pts[i][along];
            for (const idx of [i, j]) {
                const p = pts[idx];
                pts[idx] = along ? [p[0], p[1] - from + to] : [p[0] - from + to, p[1]];
            }
            return from;
        };
        const original = free.map(m => endPoint(lines[m.line], m.end)[along]);
        const movedLines = new Set(free.map(m => m.line));
        let best = crossingCount(lines, movedLines), chosen;
        for (const pick of choose(slots, free.length))
            for (const order of orders(pick)) {
                free.forEach((m, n) => move(m, order[n]));
                const c = crossingCount(lines, movedLines);
                if (c < best) {
                    best = c;
                    chosen = order;
                }
                free.forEach((m, n) => move(m, original[n]));
            }
        if (chosen)
            free.forEach((m, n) => move(m, chosen[n]));
    }
}
const endPoint = (pts, end) => end === 0 ? pts[0] : pts.at(-1);
function choose(items, k) {
    if (k === 0)
        return [[]];
    if (items.length < k)
        return [];
    const [first, ...rest] = items;
    return [...choose(rest, k - 1).map(c => [first, ...c]), ...choose(rest, k)];
}
//# sourceMappingURL=connector-router.js.map