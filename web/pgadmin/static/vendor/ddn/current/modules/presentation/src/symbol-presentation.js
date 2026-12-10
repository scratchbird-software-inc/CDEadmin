import { array, object, pathValue, num, str, resolveRecord, refKey, displayTitle } from './model.js';
import { roleDescriptor } from '../../profiles/src/core.js';
import { ICON_TERMINALS } from './icon-terminals.js';
import { nodeGlyph } from './graph-glyphs.js';
import { isShape, shapeLabelArea, shapePrimitives } from './shapes.js';
import { layoutTable } from './table.js';
import { markdownBlocks } from './markdown.js';
const text = (value, x, y, size, color, extra = {}, font = 'sans') => ({ kind: 'text', runs: [{ text: value, x, y, fontKey: font, style: { 'font-size': size, fill: color, ...extra } }] });
export function notePrimitives(value, x, y, width, size, color, measure, formatted, maxLines = 30, bodyFont = 'sans') {
    const primitives = [];
    let offset = 0;
    let count = 0;
    for (const block of markdownBlocks(value, formatted)) {
        const font = block.heading ? size * (1.55 - block.heading * .08) : size;
        const sourceRuns = [...(block.list ? [{ text: '• ' }] : block.quote ? [{ text: '› ' }] : []), ...block.runs];
        const label = sourceRuns.map(r => r.text).join('');
        let cursor = 0;
        const lines = layoutTable([{ id: 'text', max_lines: maxLines }], [[label]], width, value => measure(value) * font / size, { header: false, lineHeight: font * 1.3 }).rows[0]?.cells[0]?.lines ?? [label];
        for (const line of lines) {
            if (count++ >= maxLines) {
                primitives.push(text('…', x, y + offset, font, color));
                return { primitives, height: offset + font * 1.4 };
            }
            // Wrapped lines retain the overlapping Markdown runs. Trimming a
            // wrap separator must not turn bold/code/underline into plain text.
            const visible = line.endsWith('…') ? line.slice(0, -1) : line;
            const start = Math.max(cursor, label.indexOf(visible, cursor)), end = start + visible.length;
            let sourceOffset = 0;
            const runs = sourceRuns.flatMap(run => {
                const runStart = sourceOffset, runEnd = runStart + run.text.length;
                sourceOffset = runEnd;
                const from = Math.max(start, runStart), to = Math.min(end, runEnd);
                return to > from ? [{ ...run, text: run.text.slice(from - runStart, to - runStart) }] : [];
            });
            if (line.endsWith('…'))
                runs.push({ text: '…' });
            cursor = end;
            let dx = x;
            const textRuns = runs.map(run => { const result = { text: run.text, x: dx, y: y + offset + font - size, fontKey: run.code || block.code ? 'monospace' : bodyFont, style: { 'font-size': font, fill: color, ...(run.bold || block.heading ? { 'font-weight': 700 } : {}), ...(run.italic ? { 'font-style': 'italic' } : {}), ...(run.underline ? { 'text-decoration': 'underline' } : {}) } }; dx += measure(run.text) * font / size; return result; });
            primitives.push({ kind: 'text', runs: textRuns });
            offset += font * 1.4;
        }
    }
    return { primitives, height: offset };
}
/** Auto recognition is limited to declared artwork, never a decorative background alone. */
export function standaloneChoice(effective, definition, origins = {}) {
    const mode = str(pathValue(effective, 'symbol.mode'), 'auto');
    if (mode === 'card')
        return undefined;
    if (mode === 'text')
        return { mode };
    if (mode === 'box')
        return { mode };
    const icon = object(pathValue(definition.record, 'metadata.x_icon'));
    const image = pathValue(effective, 'symbol.image');
    const authoredNull = image === null && !!origins['symbol.image'] && !origins['symbol.image'].startsWith('standard:');
    const selected = image ?? (!authoredNull && Object.keys(icon).length ? pathValue(effective, 'background.image') : undefined);
    // A named shape, or another role's glyph, is a plain labelled box (symbol.shape / symbol.like); declared imagery still wins in auto.
    if (mode === 'auto' && !selected && (isShape(pathValue(effective, 'symbol.shape')) || typeof pathValue(effective, 'symbol.like') === 'string'))
        return { mode: 'box' };
    if (mode !== 'image' && !selected)
        return undefined;
    const iconName = str(icon.icon, str(icon.name));
    return { mode: 'image', image: selected, ...(icon.library === 'electrical-common@1' ? { electricalIcon: iconName } : {}), ...(typeof icon.library === 'string' && iconName ? { iconKey: icon.library + ':' + iconName } : {}) };
}
function union(boxes) {
    const x = Math.min(...boxes.map(b => b.x)), y = Math.min(...boxes.map(b => b.y));
    return { x, y, width: Math.max(...boxes.map(b => b.x + b.width)) - x, height: Math.max(...boxes.map(b => b.y + b.height)) - y };
}
function dimension(value) { return typeof value === 'number' && Number.isFinite(value) && value > 0 ? value : undefined; }
function rawNotes(definition) {
    return str(pathValue(definition.record, 'content.text')) || str(definition.record.description) || str(pathValue(definition.record, 'draft.text')) || array(definition.record.notes).filter(n => !str(object(n).title).startsWith('Additional source')).map(n => str(object(n).text)).join('\n\n');
}
/** Wrap a label on spaces and line breaks into lines no wider than `width`; null when a single word is wider. */
function wrapLabel(value, width, size, font, measure) {
    const lines = [];
    for (const paragraph of value.split('\n')) {
        let current = '';
        for (const word of paragraph.split(/\s+/).filter(Boolean)) {
            if (measure(word, size, font) > width)
                return null;
            const candidate = current ? current + ' ' + word : word;
            if (current && measure(candidate, size, font) > width) {
                lines.push(current);
                current = word;
            }
            else
                current = candidate;
        }
        lines.push(current);
    }
    return lines;
}
/** The largest whole font size from `size` down to `minFont` at which the label, wrapped, fits in the area (lines 1.25 times the size high). */
function fitLabel(value, area, size, minFont, measure, font) {
    for (let s = Math.floor(size); s >= Math.ceil(minFont); s--) {
        const lines = wrapLabel(value, area.width, s, font, measure);
        if (lines && lines.length * s * 1.25 <= area.height + 1e-6)
            return { size: s, lines };
    }
    return null;
}
/** One line cut to the width with a closing ellipsis. */
function ellipsize(value, width, size, measure, font) {
    const flat = value.replace(/\s+/g, ' ').trim();
    if (measure(flat, size, font) <= width)
        return flat;
    let out = flat;
    while (out.length > 1 && measure(out + '…', size, font) > width)
        out = out.slice(0, -1);
    return out + '…';
}
/** Produce paint bounds and routing/hit bounds independently. The latter must
 * never acquire caption margins when a graph lays out or routes this item. */
export function standaloneNode(input) {
    const { definition, appearance, effective, origins, all, x, y, measure } = input;
    const choice = standaloneChoice(effective, definition, origins);
    if (!choice)
        return undefined;
    const size = num(pathValue(effective, 'style.font_size'), 16), font = str(pathValue(effective, 'style.font'), 'sans'), color = str(pathValue(effective, 'text.color'), '#1f2933');
    const title = displayTitle(appearance, definition), primitives = [], diagnostics = [], unavailable = [];
    const presentation = { mode: choice.mode, ...(choice.electricalIcon !== undefined ? { electricalIcon: choice.electricalIcon } : {}), ...(choice.iconKey !== undefined ? { iconKey: choice.iconKey } : {}) };
    const requestedWidth = dimension(pathValue(effective, 'size.width')), requestedHeight = dimension(pathValue(effective, 'size.height'));
    const maxWidth = num(pathValue(effective, 'max_size.width'), 4000), maxHeight = num(pathValue(effective, 'max_size.height'), 4000);
    const clampWidth = (v) => Math.max(1, Math.min(maxWidth, Math.max(v, num(pathValue(effective, 'min_size.width'), 0))));
    const clampHeight = (v) => Math.max(1, Math.min(maxHeight, Math.max(v, num(pathValue(effective, 'min_size.height'), 0))));
    const caption = (label, placement, body) => {
        if (placement === 'none' || !label)
            return body;
        const gap = Math.max(0, num(pathValue(effective, 'symbol.label_gap'), 6));
        const lines = label.split('\n'), width = Math.max(1, ...lines.map(line => measure(line, size, font))), height = lines.length * size * 1.4;
        const left = placement.includes('left'), right = placement.includes('right'), top = placement.includes('top'), bottom = placement.includes('bottom');
        const x = left ? body.x - gap - width : right ? body.x + body.width + gap : body.x + (body.width - width) / 2;
        const y = top ? body.y - gap - height : bottom ? body.y + body.height + gap : body.y + (body.height - height) / 2;
        lines.forEach((line, index) => primitives.push(text(line, x, y + size + index * size * 1.4, size, color, {}, font)));
        return union([body, { x, y, width, height }]);
    };
    let body, bounds;
    if (choice.mode === 'box') {
        // A plain labelled shape of any size, without card chrome (SYMBOL-PRESENTATION.md, "Box mode"). Without an authored min_size the
        // smallest box is 8 x 8; without a requested size it is 120 x 60.
        const authoredMin = (key) => { const origin = origins['min_size.' + key] ?? origins['min_size']; return origin && !origin.startsWith('standard:') ? num(pathValue(effective, 'min_size.' + key), 8) : 8; };
        const width = Math.max(authoredMin('width'), Math.min(maxWidth, requestedWidth ?? 120)), height = Math.max(authoredMin('height'), Math.min(maxHeight, requestedHeight ?? 60));
        body = { x, y, width, height };
        bounds = body;
        const paint = { fill: str(pathValue(effective, 'symbol.fill'), '#edf3fb'), stroke: str(pathValue(effective, 'symbol.color'), '#42689f'), width: num(pathValue(effective, 'symbol.width'), 1.5) };
        const like = pathValue(effective, 'symbol.like'), rawShape = pathValue(effective, 'symbol.shape'), target = appearance?.ref ?? definition.ref;
        if (typeof like === 'string') {
            if (isShape(rawShape))
                diagnostics.push({ code: 'symbol-like-and-shape', severity: 'warning', message: `symbol.like "${like}" and symbol.shape "${rawShape}" are both set; the glyph of "${like}" is drawn and the shape is ignored.`, target });
            if (roleDescriptor(like))
                primitives.push(...nodeGlyph(like, definition.record, body, { fill: paint.fill, stroke: paint.stroke, width: paint.width, title, profile: input.profile ?? 'ddn@1' }));
            else {
                diagnostics.push({ code: 'symbol-like-unknown', severity: 'warning', message: `symbol.like "${like}" is not a known role; the element is drawn as a rectangle.`, target });
                primitives.push(...shapePrimitives('rectangle', body, paint));
            }
        }
        else {
            const shape = isShape(rawShape) ? rawShape : 'rectangle', placement = str(pathValue(effective, 'symbol.label'), 'auto'), minFont = Math.max(1, num(pathValue(effective, 'text.min_font'), 8));
            primitives.push(...shapePrimitives(shape, body, paint));
            if (title && placement !== 'none') {
                const area = shapeLabelArea(shape, body);
                const place = (lines, fontSize, lineHeight, within) => lines.forEach((line, index) => primitives.push(text(line, within.x + within.width / 2, within.y + (within.height - lines.length * lineHeight) / 2 + index * lineHeight + fontSize, fontSize, color, { 'text-anchor': 'middle' }, font)));
                if ((placement === 'auto' || placement === 'inside') && area) {
                    const fit = fitLabel(title, area, size, minFont, measure, font);
                    if (fit)
                        place(fit.lines, fit.size, fit.size * 1.25, area);
                    else if (placement === 'inside')
                        place([ellipsize(title, area.width, minFont, measure, font)], minFont, minFont * 1.25, area);
                    else
                        bounds = caption(title, 'bottom', body);
                }
                else
                    bounds = caption(title, placement === 'auto' || placement === 'inside' ? 'bottom' : placement, body);
            }
        }
    }
    else if (choice.mode === 'text') {
        const content = rawNotes(definition), placement = str(pathValue(effective, 'symbol.label'), 'auto'), showTitle = placement !== 'none';
        const inlineTitle = placement === 'auto' || placement === 'inside';
        const value = content ? (showTitle && inlineTitle && title ? title + '\n\n' : '') + content : showTitle ? title : '';
        const width = clampWidth(requestedWidth ?? Math.max(64, Math.min(320, ...value.split('\n').map(line => measure(line, size, font)))));
        const maxLines = Math.max(1, Math.floor((requestedHeight ?? maxHeight) / (size * 1.4)));
        const result = notePrimitives(value, x, y + size, width, size, color, line => measure(line, size, font), pathValue(effective, 'text.format') !== 'plain' && pathValue(definition.record, 'content.format') !== 'plain', maxLines, font);
        primitives.push(...result.primitives);
        body = { x, y, width, height: clampHeight(requestedHeight ?? Math.max(size * 1.4, result.height)) };
        bounds = content && showTitle && !inlineTitle ? caption(title, placement, body) : body;
    }
    else {
        const sourcePath = pathValue(effective, 'symbol.image') != null ? 'symbol.image' : 'background.image';
        const declaringFile = appearance && pathValue(appearance.record, sourcePath) !== undefined ? appearance.file : definition.file;
        const asset = choice.image ? resolveRecord(all, choice.image, declaringFile) : undefined;
        const intrinsic = object(asset?.record.intrinsic_size), natural = asset ? input.assetSizes?.get(refKey(asset.ref)) : undefined;
        const naturalWidth = dimension(intrinsic.width) ?? dimension(natural?.width), naturalHeight = dimension(intrinsic.height) ?? dimension(natural?.height);
        const aspect = naturalWidth && naturalHeight ? naturalWidth / naturalHeight : 1;
        const envelopeWidth = clampWidth(requestedWidth ?? (requestedHeight ? requestedHeight * aspect : 96));
        const envelopeHeight = clampHeight(requestedHeight ?? envelopeWidth / aspect);
        const width = Math.min(envelopeWidth, envelopeHeight * aspect), height = width / aspect;
        body = { x: x + (envelopeWidth - width) / 2, y: y + (envelopeHeight - height) / 2, width, height };
        bounds = body;
        if (asset?.owner === 'asset')
            primitives.push({ kind: 'image', assetId: refKey(asset.ref), bounds: body });
        else {
            diagnostics.push({ code: 'symbol-image-unavailable', severity: 'warning', message: 'The standalone image has no resolvable asset; its image cannot be displayed.', target: appearance?.ref ?? definition.ref });
            unavailable.push('symbol-image:' + refKey(appearance?.ref ?? definition.ref));
            primitives.push(text('Image unavailable', body.x + body.width / 2, body.y + body.height / 2, Math.min(size, 12), color, { 'text-anchor': 'middle' }, font));
        }
        const suppliedLabel = str(pathValue(effective, 'symbol.label'), 'auto');
        const placement = suppliedLabel === 'auto' ? choice.electricalIcon !== undefined ? 'none' : 'bottom' : suppliedLabel;
        bounds = caption(title, placement, body);
        if (effective.body === 'notes' || effective.body === 'draft') {
            const value = rawNotes(definition);
            if (value) {
                const top = bounds.y + bounds.height + 6, noteWidth = Math.max(body.width, Math.min(280, ...value.split('\n').map(line => measure(line, size, font))));
                const result = notePrimitives(value, body.x, top + size, noteWidth, size, color, line => measure(line, size, font), effective.body !== 'draft' && pathValue(effective, 'text.format') !== 'plain', 30, font);
                primitives.push(...result.primitives);
                bounds = union([bounds, { x: body.x, y: top, width: noteWidth, height: result.height }]);
            }
        }
    }
    // These are already resolved values; CSS and file origin priority is owned
    // by the resolver. Preserve inline Markdown when no explicit global style is set.
    const styles = {};
    for (const [key, attr] of [['weight', 'font-weight'], ['italic', 'font-style'], ['decoration', 'text-decoration'], ['variant', 'font-variant']]) {
        const value = pathValue(effective, 'text.' + key), origin = origins['text.' + key];
        if (value !== undefined && origin && !origin.startsWith('standard:'))
            styles[attr] = key === 'italic' ? value ? 'italic' : 'normal' : key === 'decoration' && value === 'strike' ? 'line-through' : key === 'variant' && value === 'small_caps' ? 'small-caps' : value;
    }
    for (let index = 0; index < primitives.length; index++) {
        const p = primitives[index];
        if (p.kind === 'text')
            primitives[index] = { ...p, runs: p.runs.map(run => ({ ...run, style: { ...run.style, ...styles } })) };
    }
    return { presentation, bounds, body, primitives, diagnostics, unavailable };
}
/** Terminals are the visible lead endpoints of the bundled 24-unit SVGs.
 * This is attachment geometry, not an electrical/circuit verification model. */
export function symbolTerminals(entry) {
    const key = entry.standalone?.iconKey ?? (entry.standalone?.electricalIcon !== undefined ? 'electrical-common@1:' + entry.standalone.electricalIcon : undefined);
    if (key === undefined)
        return [];
    const body = entry.item.hitTargets.find(hit => refKey(hit.target) === refKey(entry.definition.ref))?.bounds ?? entry.item.bounds;
    // The terminals come from the icon pack's data (standard/codex/icon-terminals.json); an icon without an entry has none.
    const entryTerminals = ICON_TERMINALS[key];
    if (!entryTerminals)
        return [];
    const grid = entryTerminals.grid, terminals = entryTerminals.terminals;
    return terminals.map(t => ({ id: t.id, point: [body.x + body.width * t.x / grid, body.y + body.height * t.y / grid], direction: t.side === 'north' ? [0, -1] : t.side === 'south' ? [0, 1] : t.side === 'west' ? [-1, 0] : [1, 0], side: t.side }));
}
export function symbolTerminal(entry, other, side = '', fraction = .5, terminal = '') {
    const terminals = symbolTerminals(entry);
    if (!terminals.length)
        return undefined;
    // A terminal the connector names by its id is used as it is; a name the icon does not have is ignored (the nearest is chosen).
    const named = terminal ? terminals.find(t => t.id === terminal) : undefined;
    if (named)
        return named.point;
    const body = entry.item.hitTargets.find(hit => refKey(hit.target) === refKey(entry.definition.ref))?.bounds ?? entry.item.bounds;
    const target = other.item.hitTargets.find(hit => refKey(hit.target) === refKey(other.definition.ref))?.bounds ?? other.item.bounds;
    const sameSide = terminals.filter(t => t.side === side);
    const targetPoint = sameSide.length ? [body.x + body.width * fraction, body.y + body.height * fraction] : [target.x + target.width / 2, target.y + target.height / 2];
    return [...(sameSide.length ? sameSide : terminals)].sort((a, b) => Math.hypot(a.point[0] - targetPoint[0], a.point[1] - targetPoint[1]) - Math.hypot(b.point[0] - targetPoint[0], b.point[1] - targetPoint[1]))[0]?.point;
}
export function electricalWireWithoutLabel(edge, from, to) {
    const title = str(edge.definition.record.title, str(edge.definition.record.name)).trim().toLowerCase();
    return edge.definition.record.role === 'assoc' && from.standalone?.electricalIcon !== undefined && to.standalone?.electricalIcon !== undefined && ['', 'associated with', 'assoc', 'association'].includes(title) && !pathValue(edge.appearance?.record, 'route.callout');
}
//# sourceMappingURL=symbol-presentation.js.map