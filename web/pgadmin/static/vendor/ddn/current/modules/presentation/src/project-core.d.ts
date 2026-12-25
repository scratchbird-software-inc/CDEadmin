import type { Bounds, Matrix, SceneItem, ModelSnapshot, Ref, Json, Diagnostic, Coverage } from '@ddn/types';
import { type DataRecord, type LocatedRecord } from './model.js';
import { type StandalonePresentation, type AssetSize } from './symbol-presentation.js';
export { availableProjectionProfiles } from './adapters.js';
export { loadHanddrawn } from './sketch-scene.js';
export interface Resolved {
    readonly values: Record<string, Json>;
    readonly properties: readonly {
        path: string;
        value: Json;
        origin: string;
    }[];
    readonly diagnostics: readonly Diagnostic[];
}
export type Resolve = (target: Ref, context?: {
    view?: Ref;
    appearance?: Ref;
}) => Resolved;
export interface ProjectedRecord {
    readonly item: SceneItem;
    readonly definition: LocatedRecord;
    readonly view: LocatedRecord;
    readonly appearance?: LocatedRecord;
    readonly placement?: LocatedRecord;
    readonly effective: DataRecord;
    readonly propertyOrigins?: Readonly<Record<string, string>>;
    /** False for a context endpoint brought into a mind map by an external link. */
    readonly mindmapTopic?: boolean;
    readonly standalone?: StandalonePresentation;
    readonly wireWithoutLabel?: boolean;
    /** Profile restriction and stable per-view key, assigned before filtering. */
    readonly relationLabelAllowed?: boolean;
    readonly relationNumber?: string;
    /** Logical pre-surface world coordinates to rendered world coordinates. */
    readonly surfaceTransform?: Matrix;
    /** A continuation marker's destination view (appearance route.continue, item 1.14). */
    readonly continueTo?: Ref;
}
export interface Projection {
    readonly items: readonly SceneItem[];
    readonly entries: readonly ProjectedRecord[];
    readonly views: readonly LocatedRecord[];
    readonly bounds: Bounds;
    readonly coverage: Coverage;
    readonly diagnostics: readonly Diagnostic[];
    /** True when a view asks for the hand-drawn look and its drawing is not loaded yet: call `loadHanddrawn()`, then project again. */
    readonly needsSketch?: true;
}
export interface ProjectionOptions {
    readonly resolve: Resolve;
    /** The width of a text; `weight` (standard 400) is the font weight it will be drawn in. */
    readonly measure?: (text: string, size: number, font: string, weight?: number) => number;
    readonly preview?: Readonly<Record<string, Json>>;
    /** A viewer's own state of a view, by the view's `refKey`: values at paths, applied to that view as a preview is but never written to the file (the groups a person has opened or closed in a gantt chart). */
    readonly viewState?: Readonly<Record<string, Readonly<Record<string, Json>>>>;
    readonly supports?: (profile: string) => boolean;
    readonly geography?: ReadonlyMap<string, unknown>;
    readonly assetSizes?: ReadonlyMap<string, AssetSize>;
    readonly onlyView?: Ref;
    readonly profiles?: readonly string[];
    readonly inclusionPath?: readonly string[];
    readonly panelDepth?: number;
    readonly deferOpacity?: boolean;
}
export declare function unionBounds(items: readonly Bounds[]): Bounds;
export declare function projectSnapshot(snapshot: ModelSnapshot, options: ProjectionOptions): Projection;
