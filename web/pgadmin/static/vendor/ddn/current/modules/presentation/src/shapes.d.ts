import type { Bounds, Primitive } from '@ddn/types';
export declare const SHAPES: readonly ["rectangle", "rounded", "ellipse", "circle", "diamond", "hexagon", "parallelogram", "trapezoid", "cylinder", "document", "triangle", "cloud", "actor"];
export type ShapeName = typeof SHAPES[number];
export interface Paint {
    readonly fill: string;
    readonly stroke: string;
    readonly width: number;
}
export declare const isShape: (value: unknown) => value is ShapeName;
/** The outline of a shape, as drawing primitives. */
export declare function shapePrimitives(shape: ShapeName, b: Bounds, paint: Paint): Primitive[];
/** The rectangle inside a shape where its label is fitted; null when the label is always drawn below the shape (an actor). */
export declare function shapeLabelArea(shape: ShapeName, b: Bounds): Bounds | null;
