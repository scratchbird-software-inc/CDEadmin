import type { Bounds, Primitive } from '@ddn/types';
export declare const SIDES: readonly ["top", "left", "right", "bottom"];
export declare const ALIGNS: readonly ["start", "center", "end"];
export type TitleSide = typeof SIDES[number];
export type TitleAlign = typeof ALIGNS[number];
export declare const BAND = 28;
export declare const isSide: (value: unknown) => value is TitleSide;
export declare const isAlign: (value: unknown) => value is TitleAlign;
/** The text anchor, position and rotation of a title: the first baseline's anchor point, along the band as chosen. */
export declare function titlePlacement(side: TitleSide, align: TitleAlign, b: Bounds): {
    x: number;
    y: number;
    anchor: 'start' | 'middle' | 'end';
    rotate: number;
};
/** The title text of a group and, when `band` is set, the line across the inside edge of its band. An empty name draws neither. */
export declare function groupTitlePrimitives(name: string, side: TitleSide, align: TitleAlign, b: Bounds, band: boolean): Primitive[];
