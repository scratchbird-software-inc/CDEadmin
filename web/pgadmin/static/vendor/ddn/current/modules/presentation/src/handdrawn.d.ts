/** The hand-drawn look (`style.look handdrawn`): every drawn shape of a finished scene is redrawn with a small, repeatable wobble and a
 * second pass. Text, images and positions are not touched. The rules are written out in standard/presentation/rendering-handdrawn.md. */
import type { Primitive } from '@ddn/types';
/** One primitive: the primitives it becomes (itself when it stays). */
export declare function sketchPrimitive(primitive: Primitive, layer: string, itemIndex: number, primitiveIndex: number, seed: number, roughness: number): Primitive[];
