/** The light half of the hand-drawn look: which entries ask for it, and the numbering of their items. The drawing itself (handdrawn.ts) is a module of its own,
 * loaded the first time a drawing asks for the look, so a drawing without it never pays for its code. */
import { num, pathValue, str } from './model.js';
import { styled } from './graph-common.js';
export const viewLook = (values) => ({ look: str(pathValue(values, 'style.look')), seed: num(pathValue(values, 'style.seed'), 42), roughness: num(pathValue(values, 'style.roughness'), 1) });
let draw;
/** Load the drawing of the hand-drawn look. A host calls this when a projection reports `needsSketch`, then projects again. */
export async function loadHanddrawn() { draw ??= (await import('./handdrawn.js')).sketchPrimitive; }
/** The view of an item is the view it is drawn in: an item of a view drawn inside a panel belongs to the view that holds the panel. Items of one view are counted in the order of the scene. `pending` is true when an entry asks for the look and the drawing is not loaded yet (the entries are then unchanged). */
export function sketchEntries(entries, viewLookOf, key) {
    const counter = new Map();
    let pending = false;
    const result = entries.map(entry => {
        const id = key(entry.item.view), index = counter.get(id) ?? 0, inherited = viewLookOf(entry.item.view);
        counter.set(id, index + 1);
        if (styled(entry, 'style.look', inherited?.look) !== 'handdrawn')
            return entry;
        if (!draw) {
            pending = true;
            return entry;
        }
        const sketch = draw, seed = num(styled(entry, 'style.seed', inherited?.seed), 42), roughness = num(styled(entry, 'style.roughness', inherited?.roughness), 1);
        return { ...entry, item: { ...entry.item, primitives: entry.item.primitives.flatMap((p, j) => sketch(p, entry.item.layer, index, j, seed, roughness)) } };
    });
    return { entries: result, pending };
}
//# sourceMappingURL=sketch-scene.js.map