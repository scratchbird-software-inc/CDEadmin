/** Length of an SVG path made of M/L/H/V/C/Q/Z commands (absolute or relative); curves are sampled. */
export function pathLength(d) {
    const tokens = d.match(/[MLHVCQZmlhvcqz]|-?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/g) ?? [];
    let i = 0, x = 0, y = 0, sx = 0, sy = 0, length = 0, command = 'M';
    const next = () => Number(tokens[i++]);
    const segment = (points) => { let px = x, py = y; for (const [qx, qy] of points) {
        length += Math.hypot(qx - px, qy - py);
        px = qx;
        py = qy;
    } };
    while (i < tokens.length) {
        if (/[A-Za-z]/.test(tokens[i]))
            command = tokens[i++];
        const relative = command === command.toLowerCase(), c = command.toUpperCase(), ox = relative ? x : 0, oy = relative ? y : 0;
        if (c === 'Z') {
            length += Math.hypot(sx - x, sy - y);
            x = sx;
            y = sy;
            continue;
        }
        if (c === 'M') {
            x = ox + next();
            y = oy + next();
            sx = x;
            sy = y;
            command = relative ? 'l' : 'L';
            continue;
        }
        if (c === 'L') {
            const nx = ox + next(), ny = oy + next();
            segment([[nx, ny]]);
            x = nx;
            y = ny;
            continue;
        }
        if (c === 'H') {
            const nx = ox + next();
            segment([[nx, y]]);
            x = nx;
            continue;
        }
        if (c === 'V') {
            const ny = oy + next();
            segment([[x, ny]]);
            y = ny;
            continue;
        }
        const controls = [];
        for (let n = c === 'C' ? 3 : 2; n > 0; n--)
            controls.push([ox + next(), oy + next()]);
        const p0 = [x, y], p1 = controls[0], p2 = controls[1], p3 = controls[2] ?? p2;
        const at = (t) => c === 'C'
            ? [(1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0], (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]]
            : [(1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]];
        segment(Array.from({ length: 24 }, (_, k) => at((k + 1) / 24)));
        [x, y] = controls.at(-1);
        if (!Number.isFinite(length))
            return 0;
    }
    return Number.isFinite(length) ? length : 0;
}
const round = (n) => Math.round(n * 1000) / 1000;
/** Appends the SMIL for a `ddn-motion` paint record to `group`, which already holds the route path. */
export function appendMotion(document, group, route, d, motion) {
    const m = (motion && typeof motion === 'object' && !Array.isArray(motion) ? motion : {});
    const ns = 'http://www.w3.org/2000/svg', el = (name, attrs) => { const e = document.createElementNS(ns, name); for (const [k, v] of Object.entries(attrs))
        e.setAttribute(k, String(v)); return e; };
    if (m.kind === 'pulse') {
        const stroke = route.getAttribute('stroke') ?? '#64748b';
        route.append(el('animate', { attributeName: 'stroke', values: `${stroke};${String(m.pulse)};${stroke}`, dur: '1.6s', repeatCount: 'indefinite' }));
        return;
    }
    if (m.kind !== 'flow')
        return;
    const length = pathLength(d), speed = Number(m.speed) || 60, rate = Math.max(1, Math.min(32, Math.round(Number(m.rate) || 1))), size = Number(m.size) || 8;
    if (length <= 0)
        return;
    const duration = round(length / speed);
    for (let i = 0; i < rate; i++) {
        const marker = m.marker === 'circle' || m.marker === undefined
            ? el('circle', { r: size / 2, cx: 0, cy: 0 })
            : el('rect', { x: -size / 2, y: m.marker === 'rect' ? -size / 4 : -size / 2, width: size, height: m.marker === 'rect' ? size / 2 : size });
        marker.setAttribute('fill', String(m.color));
        marker.setAttribute('pointer-events', 'none');
        marker.setAttribute('aria-hidden', 'true');
        marker.setAttribute('data-ddn-motion-marker', '');
        marker.append(el('animateMotion', { path: d, dur: duration + 's', begin: round(-i * duration / rate) + 's', repeatCount: 'indefinite', rotate: 'auto' }));
        group.append(marker);
    }
}
//# sourceMappingURL=motion.js.map