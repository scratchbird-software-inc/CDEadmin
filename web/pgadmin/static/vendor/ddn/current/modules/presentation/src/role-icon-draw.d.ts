import type { Bounds, Primitive } from '@ddn/types';
/** Scale a path by `s` and move it by (tx, ty). Absolute commands are moved, relative ones only scaled; arc radii are scaled and arc flags kept. */
export declare function transformPath(d: string, s: number, tx: number, ty: number): string;
/** The icon of an element role, drawn as an outline in the box (the 24 x 24 grid of the artwork is scaled to the shorter side of the box and centred). */
export declare function roleIcon(role: string, b: Bounds, color: string): Primitive[] | undefined;
