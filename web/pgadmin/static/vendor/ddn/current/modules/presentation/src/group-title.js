import { label, line } from './graph-glyphs.js';
import { fitWithEllipsis } from './text-estimate.js';
export const SIDES = ['top', 'left', 'right', 'bottom'];
export const ALIGNS = ['start', 'center', 'end'];
export const BAND = 28;
export const isSide = (value) => typeof value === 'string' && SIDES.includes(value);
export const isAlign = (value) => typeof value === 'string' && ALIGNS.includes(value);
/** The text anchor, position and rotation of a title: the first baseline's anchor point, along the band as chosen. */
export function titlePlacement(side, align, b) {
    const anchor = align === 'start' ? 'start' : align === 'center' ? 'middle' : 'end';
    if (side === 'top' || side === 'bottom') {
        const x = align === 'start' ? b.x + 9 : align === 'center' ? b.x + b.width / 2 : b.x + b.width - 9;
        return { x, y: side === 'top' ? b.y + 20 : b.y + b.height - 8, anchor, rotate: 0 };
    }
    // On the left the text reads upward, so it starts at the bottom; on the right it reads downward, so it starts at the top.
    const along = side === 'left' ? { start: b.y + b.height - 9, center: b.y + b.height / 2, end: b.y + 9 } : { start: b.y + 9, center: b.y + b.height / 2, end: b.y + b.height - 9 };
    return { x: side === 'left' ? b.x + 20 : b.x + b.width - 20, y: along[align], anchor, rotate: side === 'left' ? -90 : 90 };
}
/** The title text of a group and, when `band` is set, the line across the inside edge of its band. An empty name draws neither. */
export function groupTitlePrimitives(name, side, align, b, band) {
    if (!name)
        return [];
    // A title on the left or right runs along the frame: it is cut with an ellipsis to the room between the two 9 margins (a title on the top or bottom is drawn in full).
    const shown = side === 'left' || side === 'right' ? fitWithEllipsis(name, 13, Math.max(0, b.height - 18)) : name;
    const at = titlePlacement(side, align, b), ps = [label(shown, at.x, at.y, 13, '#334155', { 'font-weight': 600, 'text-anchor': at.anchor, ...(at.rotate ? { rotate: at.rotate } : {}) })];
    if (band) {
        if (side === 'top')
            ps.push(line([b.x + 25, b.y + BAND], [b.x + b.width, b.y + BAND], '#94a3b8', 1));
        else if (side === 'bottom')
            ps.push(line([b.x, b.y + b.height - BAND], [b.x + b.width, b.y + b.height - BAND], '#94a3b8', 1));
        else if (side === 'left')
            ps.push(line([b.x + BAND, b.y], [b.x + BAND, b.y + b.height], '#94a3b8', 1));
        else
            ps.push(line([b.x + b.width - BAND, b.y], [b.x + b.width - BAND, b.y + b.height], '#94a3b8', 1));
    }
    return ps;
}
//# sourceMappingURL=group-title.js.map