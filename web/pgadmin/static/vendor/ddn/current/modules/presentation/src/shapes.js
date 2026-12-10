import { line, oval, path, polygon, rounded } from './graph-glyphs.js';
export const SHAPES = ['rectangle', 'rounded', 'ellipse', 'circle', 'diamond', 'hexagon', 'parallelogram', 'trapezoid', 'cylinder', 'document', 'triangle', 'cloud', 'actor'];
export const isShape = (value) => typeof value === 'string' && SHAPES.includes(value);
/** The clearance a slanted or curved side takes: 20, or a quarter of the width when the shape is narrower than 80. */
const slant = (w) => Math.min(20, w / 4);
/** The depth of a cylinder's cap and of a document's wavy base: 12 and 10, or a quarter of the height when the shape is shorter than 48 and 40. */
const cap = (h) => Math.min(12, h / 4);
const wave = (h) => Math.min(10, h / 4);
const SQRT_HALF = Math.SQRT1_2;
/** A cloud is a cubic outline in the unit square (published control points), scaled to the bounds. */
const CLOUD = 'M.25,.8C.05,.8 .05,.5 .22,.5C.2,.25 .45,.15 .55,.3C.65,.1 .95,.2 .85,.5C1,.55 1,.8 .8,.8Z';
/** The outline of a shape, as drawing primitives. */
export function shapePrimitives(shape, b, paint) {
    const { x, y, width: w, height: h } = b, cx = x + w / 2, cy = y + h / 2, { fill, stroke, width } = paint;
    switch (shape) {
        case 'rectangle': return [path(`M${x},${y}H${x + w}V${y + h}H${x}Z`, fill, stroke, width)];
        case 'rounded': return [rounded(b, fill, stroke, 12, width)];
        case 'ellipse': return [oval(b, fill, stroke, width)];
        case 'circle': {
            const s = Math.min(w, h);
            return [oval({ x: cx - s / 2, y: cy - s / 2, width: s, height: s }, fill, stroke, width)];
        }
        case 'diamond': return [polygon([[cx, y], [x + w, cy], [cx, y + h], [x, cy]], fill, stroke, width)];
        case 'hexagon': {
            const i = slant(w);
            return [polygon([[x + i, y], [x + w - i, y], [x + w, cy], [x + w - i, y + h], [x + i, y + h], [x, cy]], fill, stroke, width)];
        }
        case 'parallelogram': {
            const i = slant(w);
            return [polygon([[x + i, y], [x + w, y], [x + w - i, y + h], [x, y + h]], fill, stroke, width)];
        }
        case 'trapezoid': {
            const i = slant(w);
            return [polygon([[x + i, y], [x + w - i, y], [x + w, y + h], [x, y + h]], fill, stroke, width)];
        }
        case 'cylinder': {
            const c = cap(h);
            return [path(`M${x},${y + c}C${x},${y - c / 3} ${x + w},${y - c / 3} ${x + w},${y + c}V${y + h - c}C${x + w},${y + h + c / 3} ${x},${y + h + c / 3} ${x},${y + h - c}Z`, fill, stroke, width),
                oval({ x, y, width: w, height: 2 * c }, fill, stroke, width)];
        }
        case 'document': {
            const k = wave(h);
            return [path(`M${x},${y}H${x + w}V${y + h - k}C${x + w * .66},${y + h - 2.6 * k} ${x + w * .4},${y + h + k} ${x},${y + h - .8 * k}Z`, fill, stroke, width)];
        }
        case 'triangle': return [polygon([[cx, y], [x + w, y + h], [x, y + h]], fill, stroke, width)];
        case 'cloud': return [path(CLOUD.replace(/(-?\.?\d*\.?\d+),(-?\.?\d*\.?\d+)/g, (_m, a, bb) => `${x + Number(a) * w},${y + Number(bb) * h}`), fill, stroke, width)];
        case 'actor': {
            // A head (radius 16, or a sixth of the height), a body and arms (half-width 24, or half the width), and two legs.
            const r = Math.min(16, h / 6), head = y + r + 5, arms = Math.max(head + r + 5, y + h * .4), a = Math.min(24, w / 2), neck = head + r, hip = y + h * .65;
            return [oval({ x: cx - r, y: head - r, width: 2 * r, height: 2 * r }, fill, stroke, width), line([cx, neck], [cx, hip], stroke, width),
                line([cx - a, arms], [cx + a, arms], stroke, width), line([cx, hip], [cx - a * .6, y + h], stroke, width), line([cx, hip], [cx + a * .6, y + h], stroke, width)];
        }
    }
}
/** The rectangle inside a shape where its label is fitted; null when the label is always drawn below the shape (an actor). */
export function shapeLabelArea(shape, b) {
    const { x, y, width: w, height: h } = b, cx = x + w / 2, cy = y + h / 2;
    const inner = (left, top, right, bottom) => ({ x: x + left, y: y + top, width: Math.max(0, w - left - right), height: Math.max(0, h - top - bottom) });
    switch (shape) {
        case 'rectangle': return inner(4, 4, 4, 4);
        case 'rounded': return inner(6, 6, 6, 6);
        case 'ellipse':
        case 'circle': {
            const aw = (shape === 'circle' ? Math.min(w, h) : w) * SQRT_HALF, ah = (shape === 'circle' ? Math.min(w, h) : h) * SQRT_HALF;
            return { x: cx - aw / 2, y: cy - ah / 2, width: aw, height: ah };
        }
        case 'diamond': return { x: cx - w / 4, y: cy - h / 4, width: w / 2, height: h / 2 };
        case 'hexagon':
        case 'parallelogram':
        case 'trapezoid': {
            const i = slant(w);
            return inner(i + 2, 4, i + 2, 4);
        }
        case 'cylinder': {
            const c = cap(h);
            return inner(4, 2 * c + 2, 4, c + 2);
        }
        case 'document': {
            const k = wave(h);
            return inner(4, 4, 4, k + 4);
        }
        case 'triangle': return { x: x + w / 4, y: y + h / 2, width: w / 2, height: Math.max(0, h / 2 - 4) };
        case 'cloud': return { x: x + .2 * w, y: y + .3 * h, width: .6 * w, height: .45 * h };
        case 'actor': return null;
    }
}
//# sourceMappingURL=shapes.js.map