import { themeInfo, contrastRatio } from '../../defaults/src/index.js';
import { colors } from './data-common.js';
import { pathValue } from './model.js';
/** Dash style of chart series n (series 0 stays solid). */
export const seriesDashes = ['', '8 4', '2 3', '10 3 2 3', '4 4', '12 6', '6 2 1 2'];
/** Hatching of filled chart series n, as line directions in degrees (series 0 stays plain). */
export const seriesHatching = [[], [45], [-45], [0], [90], [45, -45], [0, 90]];
const seriesIndex = (value) => typeof value === 'string' ? colors.findIndex(colour => colour.toLowerCase() === value.toLowerCase()) : -1;
/** Parallel lines across a rectangle at an angle, `spacing` apart, clipped to it. */
function hatch(bounds, angle, spacing) {
    const radians = angle * Math.PI / 180, dx = Math.cos(radians), dy = Math.sin(radians), nx = -dy, ny = dx;
    const cx = bounds.x + bounds.width / 2, cy = bounds.y + bounds.height / 2, reach = Math.hypot(bounds.width, bounds.height) / 2;
    let d = '';
    for (let offset = -reach + spacing / 2; offset < reach; offset += spacing) {
        // Clip the line (cx,cy) + offset·n + t·d to the rectangle (Liang–Barsky).
        const px = cx + nx * offset, py = cy + ny * offset;
        let low = -Infinity, high = Infinity;
        for (const [p, q] of [[-dx, px - bounds.x], [dx, bounds.x + bounds.width - px], [-dy, py - bounds.y], [dy, bounds.y + bounds.height - py]]) {
            if (Math.abs(p) < 1e-9) {
                if (q < 0) {
                    low = 1;
                    high = 0;
                }
                continue;
            }
            const t = q / p;
            if (p < 0)
                low = Math.max(low, t);
            else
                high = Math.min(high, t);
        }
        if (high - low > .5)
            d += `M${(px + dx * low).toFixed(2)} ${(py + dy * low).toFixed(2)}L${(px + dx * high).toFixed(2)} ${(py + dy * high).toFixed(2)}`;
    }
    return d;
}
/** Relative luminance (0 black .. 1 white) of a #rgb or #rrggbb colour; undefined for anything else, such as `none`. */
function lightness(value) {
    const ratio = contrastRatio(value, '#000000');
    return ratio === undefined ? undefined : ratio * .05 - .05;
}
/**
 * Dark themes on drawn surfaces. Matrices, tables, canvases and panels paint their cells with fixed light colours.
 * Under a theme marked `dark` those colours are mapped to the theme: a near-white fill becomes the surface, a light
 * grey fill (a stripe) becomes the background, dark text becomes the ink, and light lines become the line
 * colour. Mid-tone colours (series, accents, authored colours) are left alone. Other
 * themes return the entry as is.
 */
export function darkSurfaces(entry) {
    const info = themeInfo(pathValue(entry.effective ?? {}, 'style.theme'));
    if (!info?.dark)
        return entry;
    const fill = (value) => { const l = lightness(value); return l === undefined ? value : l > .97 ? info.surface : l > .85 ? info.background : value; };
    const line = (value) => { const l = lightness(value); return l === undefined ? value : l > .6 ? info.rule : value; };
    const primitives = entry.item.primitives.map((primitive) => {
        if (primitive.kind === 'text') {
            return { ...primitive, runs: primitive.runs.map(run => { const l = lightness(run.style.fill); return l !== undefined && l < .25 ? { ...run, style: { ...run.style, fill: info.ink } } : run; }) };
        }
        if (!('paint' in primitive))
            return primitive;
        return { ...primitive, paint: { ...primitive.paint, ...(primitive.paint.fill !== undefined ? { fill: fill(primitive.paint.fill) } : {}), ...(primitive.paint.stroke !== undefined ? { stroke: line(primitive.paint.stroke) } : {}) } };
    });
    return { ...entry, item: { ...entry.item, primitives } };
}
/**
 * Apply a high-contrast theme to one projected item: line and outline widths × lineScale; chart series colours
 * replaced by the theme's colour-blind-safe set, with a dash style per series on lines and hatching per series on
 * filled bars; other lines below 4.5:1 against the surface take the theme's line colour; text below 7:1 against the
 * theme surface takes the theme ink. Other themes return the entry as is.
 */
export function highContrast(entry) {
    const info = themeInfo(pathValue(entry.effective ?? {}, 'style.theme'));
    if (!info?.lineScale && !info?.palette)
        return entry;
    const scale = info.lineScale ?? 1, palette = info.palette, primitives = [];
    for (const primitive of entry.item.primitives) {
        if (primitive.kind === 'text') {
            primitives.push({ ...primitive, runs: primitive.runs.map(run => { const fill = run.style.fill, ratio = contrastRatio(fill, info.surface); return ratio !== undefined && ratio < 7 ? { ...run, style: { ...run.style, fill: info.ink } } : run; }) });
            continue;
        }
        if (!('paint' in primitive)) {
            primitives.push(primitive);
            continue;
        }
        const paint = { ...primitive.paint }, fill = seriesIndex(paint.fill), stroke = seriesIndex(paint.stroke);
        if (palette && fill >= 0)
            paint.fill = palette[fill % palette.length];
        if (palette && stroke >= 0)
            paint.stroke = palette[stroke % palette.length];
        // Any other line or outline below 7:1 against the surface (a grey frame, say) takes the theme's line colour. A
        // line drawn light on purpose (below 3:1 against white, such as a grid line) keeps its width, so background
        // lines do not compete with the drawing's own lines.
        const faint = contrastRatio(primitive.paint.stroke, '#ffffff') !== undefined && contrastRatio(primitive.paint.stroke, '#ffffff') < 3;
        if (!(palette && stroke >= 0)) {
            const ratio = contrastRatio(paint.stroke, info.surface);
            if (ratio !== undefined && ratio < 7)
                paint.stroke = info.rule;
        }
        if (typeof paint['stroke-width'] === 'number' && !faint)
            paint['stroke-width'] = paint['stroke-width'] * scale;
        if (palette && stroke >= 0 && (paint.fill === 'none' || paint.fill === undefined || Number(paint['fill-opacity'] ?? 1) < .5) && paint['stroke-dasharray'] === undefined && seriesDashes[stroke % seriesDashes.length])
            paint['stroke-dasharray'] = seriesDashes[stroke % seriesDashes.length];
        primitives.push({ ...primitive, paint });
        if (palette && fill >= 0 && primitive.kind === 'rect' && primitive.bounds.width > 4 && primitive.bounds.height > 4) {
            const lines = seriesHatching[fill % seriesHatching.length].map(angle => hatch(primitive.bounds, angle, 6)).join('');
            if (lines)
                primitives.push({ kind: 'path', d: lines, paint: { fill: 'none', stroke: info.surface, 'stroke-width': 1.25, 'pointer-events': 'none' } });
        }
    }
    return { ...entry, item: { ...entry.item, primitives } };
}
//# sourceMappingURL=vision-aids.js.map