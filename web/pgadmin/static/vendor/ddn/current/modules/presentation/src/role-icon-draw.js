import { ROLE_ICON_FAMILIES } from './role-icons.js';
/** The part of a role before its first dot is its family; a role without a dot belongs to `native`. The icons of a family are a module of their own. */
export const iconFamilyOf = (role) => role.includes('.') ? role.slice(0, role.indexOf('.')) : 'native';
const iconOf = {}, artwork = {}, installedFamilies = new Set();
/** Install the icons of a family. */
export function installRoleIcons(family, icons) { Object.assign(iconOf, icons.ROLE_ICONS); Object.assign(artwork, icons.ICON_PATHS); installedFamilies.add(family); }
/** Load the icons of the families of these roles (every family when none are given) before projecting. A family already loaded costs nothing. */
export async function loadRoleIcons(roles) {
    const wanted = new Set(roles ? [...roles].filter(Boolean).map(iconFamilyOf) : Object.keys(ROLE_ICON_FAMILIES));
    await Promise.all([...wanted].filter(family => !installedFamilies.has(family) && ROLE_ICON_FAMILIES[family]).map(async (family) => installRoleIcons(family, await ROLE_ICON_FAMILIES[family]())));
}
const NUMBER = /[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/y;
/** How many numbers each path command takes, and which of them (by position in the group) are coordinates of an x, a y, a radius or an arc flag. */
const ARITY = { m: 2, l: 2, h: 1, v: 1, c: 6, s: 4, q: 4, t: 2, a: 7, z: 0 };
/** Scale a path by `s` and move it by (tx, ty). Absolute commands are moved, relative ones only scaled; arc radii are scaled and arc flags kept. */
export function transformPath(d, s, tx, ty) {
    const out = [];
    let i = 0, command = '';
    const n = d.length;
    const skip = () => { while (i < n && /[\s,]/.test(d[i]))
        i++; };
    const number = () => { NUMBER.lastIndex = i; const m = NUMBER.exec(d); if (!m)
        throw new Error('Bad path data: ' + d.slice(i, i + 12)); i = NUMBER.lastIndex; return Number(m[0]); };
    const flag = () => { skip(); const c = d[i]; if (c !== '0' && c !== '1')
        throw new Error('Bad arc flag: ' + d.slice(i, i + 12)); i++; return Number(c); };
    const fmt = (v) => String(Math.round(v * 1000) / 1000);
    for (skip(); i < n; skip()) {
        const c = d[i];
        if (/[a-zA-Z]/.test(c)) {
            command = c;
            i++;
            out.push(c);
            if (command === 'z' || command === 'Z')
                continue;
            skip();
            if (i >= n || /[a-zA-Z]/.test(d[i]))
                continue;
        }
        const lower = command.toLowerCase(), abs = command !== lower, take = ARITY[lower];
        if (take === undefined || take === 0)
            throw new Error('Bad path command: ' + command);
        const v = [];
        for (let k = 0; k < take; k++) {
            skip();
            v.push(lower === 'a' && (k === 3 || k === 4) ? flag() : number());
        }
        const moved = v.map((value, k) => {
            if (lower === 'a')
                return k < 2 ? value * s : k === 5 ? value * s + (abs ? tx : 0) : k === 6 ? value * s + (abs ? ty : 0) : value;
            if (lower === 'h')
                return value * s + (abs ? tx : 0);
            if (lower === 'v')
                return value * s + (abs ? ty : 0);
            return value * s + (abs ? (k % 2 === 0 ? tx : ty) : 0);
        });
        const group = moved.map(fmt).join(' ');
        out.push(out.length && !/[a-zA-Z]$/.test(out[out.length - 1]) ? ' ' + group : group);
        if (lower === 'm')
            command = abs ? 'L' : 'l';
    }
    return out.join('');
}
/** The icon of an element role, drawn as an outline in the box (the 24 x 24 grid of the artwork is scaled to the shorter side of the box and centred). */
export function roleIcon(role, b, color) {
    const name = iconOf[role], parts = name ? artwork[name] : undefined;
    if (!parts)
        return undefined;
    const size = Math.min(b.width, b.height), s = size / 24, tx = b.x + (b.width - size) / 2, ty = b.y + (b.height - size) / 2;
    return parts.map(d => ({ kind: 'path', d: transformPath(d, s, tx, ty), paint: { fill: 'none', stroke: color, 'stroke-width': Math.max(1, 1.6 * s * 1.2), 'stroke-linecap': 'round', 'stroke-linejoin': 'round' } }));
}
//# sourceMappingURL=role-icon-draw.js.map