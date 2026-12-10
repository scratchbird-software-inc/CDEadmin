export type Point = readonly [number, number];
export interface Box {
    readonly x: number;
    readonly y: number;
    readonly width: number;
    readonly height: number;
}
export type Side = 'north' | 'south' | 'east' | 'west';
export interface RouterEnd {
    readonly box: number;
    readonly point?: Point;
    readonly side?: Side;
}
export interface RouterConnector {
    readonly source: RouterEnd;
    readonly target: RouterEnd;
}
export interface RouterOptions {
    readonly margin?: number;
    readonly spacing?: number;
    readonly bendCost?: number;
    readonly crossingCost?: number;
    readonly maxGrid?: number;
}
export interface RoutedConnector {
    readonly routed: boolean;
    readonly points: Point[];
    readonly source: Point;
    readonly target: Point;
    readonly sourceSide: Side;
    readonly targetSide: Side;
}
/** The side of `from` that faces `to`, weighting by box shape as the automatic endpoint rule does. */
export declare function facingSide(from: Box, to: Box): Side;
export declare function routeConnectors(boxes: readonly Box[], connectors: readonly RouterConnector[], options?: RouterOptions): RoutedConnector[] | undefined;
