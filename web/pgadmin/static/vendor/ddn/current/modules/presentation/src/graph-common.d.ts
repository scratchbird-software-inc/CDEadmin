import type { Bounds, Diagnostic, ModelSnapshot, Primitive } from '@ddn/types';
import type { ProjectedRecord } from './project-core.js';
import { type LocatedRecord, type DataRecord } from './model.js';
import { type Point } from './graph-glyphs.js';
export interface GraphProjectionResult {
    readonly entries: readonly ProjectedRecord[];
    readonly diagnostics: readonly Diagnostic[];
    readonly unavailable: readonly string[];
}
export interface GraphProjectionOptions {
    readonly bounds?: Bounds;
    readonly viewProperties?: DataRecord;
    readonly ancestors?: readonly string[];
    readonly projectInline?: (snapshot: ModelSnapshot, targetView: LocatedRecord, bounds: Bounds, ancestors: readonly string[]) => GraphProjectionResult;
}
export declare const center: (b: Bounds) => Point;
export declare const identity: readonly [1, 0, 0, 1, 0, 0];
/** Unconnected palette drops wait outside the method layout until linked. */
export declare function provisionalNodes(entries: readonly ProjectedRecord[], all: readonly LocatedRecord[]): ProjectedRecord[];
export declare const finiteBounds: (a: Point, b: Point, padding?: number) => Bounds;
export declare const changed: (entry: ProjectedRecord, bounds: Bounds, primitives: readonly Primitive[], description?: string) => ProjectedRecord;
export declare function mark(owner: ProjectedRecord, target: LocatedRecord, suffix: string, bounds: Bounds, primitives: readonly Primitive[], description: string): ProjectedRecord;
export declare function memberRecords(entry: ProjectedRecord, all: readonly LocatedRecord[]): LocatedRecord[];
export declare function endEntry(edge: ProjectedRecord, at: number, nodes: readonly ProjectedRecord[], all: readonly LocatedRecord[]): ProjectedRecord | undefined;
export declare function endpoint(edge: ProjectedRecord, at: number, entry: ProjectedRecord, other: ProjectedRecord, all: readonly LocatedRecord[], shaped?: boolean): Point;
/** Styling reaches every generated graph label once, before any inline composition. */
export declare function resolvedText(entries: readonly ProjectedRecord[], profile: string): ProjectedRecord[];
/** Role defaults are subordinate to authored properties, including CSS. */
export declare function styled(entry: ProjectedRecord, key: string, fallback: unknown): unknown;
export declare function guardText(value: unknown): string;
export declare function edgeLabel(entry: ProjectedRecord, all?: readonly LocatedRecord[]): string;
export declare function orthogonalRoute(a: Point, b: Point, obstacles: readonly Bounds[]): Point[];
export declare function graphLabelBounds(value: string, x: number, y: number, size: number, anchor?: string): Bounds;
/**
 * Parts of a route a label should not sit beside. When a connector shares its first (or last) segment with sibling
 * connectors from the same box, that segment is a trunk: a label there reads as belonging to any of them. Stretches
 * lying on other connectors' routes are avoided for the same reason.
 */
export interface LabelAvoidance {
    readonly start?: boolean;
    readonly end?: boolean;
    readonly routes?: readonly (readonly Point[])[];
}
export declare function placeGraphLabel(value: string, points: readonly Point[], obstacles: readonly Bounds[], reserved: Bounds[], size: number, avoidRoute?: boolean, avoid?: LabelAvoidance): {
    bounds: Bounds;
    point: Point;
    leader?: Primitive;
};
export declare function roundedRoute(points: readonly Point[], radius: number): string;
export declare function cubicPoints(a: Point, c1: Point, c2: Point, b: Point): Point[];
export declare function roundedPoints(points: readonly Point[], radius: number): Point[];
export declare function routeIntersects(points: readonly Point[], bounds: Bounds): boolean;
/** Disconnect crossing tracks without changing semantic junctions/endpoints.
 * Arc-length intervals let a gap span sampled curve segments, including a
 * crossing exactly on a sample vertex. The source curve stays smooth elsewhere. */
export declare function crossingRoute(points: readonly Point[], prior: readonly (readonly Point[])[], mode: string): string;
export declare function cleanRoute(points: readonly Point[]): Point[];
/** Outward cardinal normal, including authored attachment sides. */
export declare function portDirection(edge: ProjectedRecord, at: number, node: ProjectedRecord, point: Point): Point;
/** Route between escape points; endpoint bodies remain obstacles for the middle
 * section. Rounded corners reserve extra length so their visible straight
 * segment still satisfies layout.port_clearance. Explicit waypoints bypass this. */
export declare function portRoute(a: Point, b: Point, from: ProjectedRecord, to: ProjectedRecord, source: Point, target: Point, obstacles: readonly Bounds[], clearance: number, objectClearance: number, radius: number, parallel: number, prior: readonly (readonly Point[])[]): Point[];
export declare function planRoutes(edges: readonly ProjectedRecord[], nodes: readonly ProjectedRecord[], all: readonly LocatedRecord[], profile: string, viewProperties: DataRecord): Map<ProjectedRecord, Point[]>;
/**
 * Safety net for the connector router: a score for drawn connectors (crossings and lines through boxes they do not
 * join; lower is better). The view keeps the router's drawing only when it scores no worse than the per-connector
 * routing, so no view gets worse than before.
 */
export declare function routingScore(edges: readonly ProjectedRecord[], nodes: readonly ProjectedRecord[]): number;
export declare function decorateEdge(edge: ProjectedRecord, nodes: readonly ProjectedRecord[], all: readonly LocatedRecord[], profile: string, frame: Bounds, labelObstacles: readonly Bounds[], reservedLabels: Bounds[], priorRoutes: Point[][], crossings: string, viewProperties?: DataRecord, attachments?: {
    readonly source?: Point;
    readonly target?: Point;
    readonly horizontal?: boolean;
    readonly sourceDirection?: Point;
    readonly targetDirection?: Point;
}, planned?: readonly Point[], otherPlanned?: readonly (readonly Point[])[]): ProjectedRecord;
export declare function boundaryPoint(bounds: Bounds, toward: Point): Point;
export declare function layoutNative(nodes: readonly ProjectedRecord[], edges: readonly ProjectedRecord[], all: readonly LocatedRecord[], view: LocatedRecord, frame: Bounds, effective?: DataRecord): ProjectedRecord[];
/** View regions and their drawn boxes. Shared by frame drawing and by
 * profiles whose arrows end on a scoped frame (wireframe.flow@1). */
export declare function regionFrames(view: LocatedRecord, nodes: readonly ProjectedRecord[], all: readonly LocatedRecord[], viewProperties?: DataRecord): {
    regions: DataRecord[];
    selection: (region: DataRecord) => ProjectedRecord[];
    regionBox: (region: DataRecord, trail?: Set<string>) => Bounds;
};
export declare function graphAdornments(entries: readonly ProjectedRecord[], view: LocatedRecord, all: readonly LocatedRecord[], profile: string, viewProperties?: DataRecord): ProjectedRecord[];
export declare function inlineInteractions(snapshot: ModelSnapshot, view: LocatedRecord, input: readonly ProjectedRecord[], all: readonly LocatedRecord[], options: GraphProjectionOptions, diagnostics: Diagnostic[], unavailable: string[], fallback?: (snapshot: ModelSnapshot, view: LocatedRecord, entries: readonly ProjectedRecord[], options: GraphProjectionOptions) => GraphProjectionResult, supportsFallback?: (profile: string) => boolean): ProjectedRecord[];
