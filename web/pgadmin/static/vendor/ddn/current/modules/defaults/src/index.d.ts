import type { Diagnostic, Json, ModelSnapshot, Ref } from '../../types/src/core.js';
export interface DefaultSelector {
    owner?: string;
    category?: string;
    file?: string;
    method?: string;
    profile?: string;
    catalogue?: string;
    /** Typed selectors use an ancestor lineage; CSS scalar hooks match one ancestor. */
    subtype?: string | readonly string[];
    role?: string;
    classes?: readonly string[];
    id?: string;
}
export interface DefaultRule {
    selector: DefaultSelector;
    declarations: Readonly<Record<string, Json>>;
}
export interface StyleRule extends DefaultRule {
    important?: readonly string[];
    specificity?: number;
    /** Parser metadata: CSS ID, class/attribute, and type counts, compared lexicographically. */
    specificityTuple?: readonly [number, number, number];
}
export interface ResolutionContext {
    theme?: string;
    /** The reader's display aid (viewer only, never the build or export): a registered theme that replaces the file's
     * theme and its colours for this reader. The file is unchanged. */
    readerTheme?: string;
    /** Where an inherited theme was set: 'file:view' or 'file:workarea' (item 1.9). */
    themeOrigin?: string;
    /** Standard fallback inherited from a fixed dashboard view, before CSS/file settings. */
    surfacePreset?: string;
    surfaceTypography?: {
        font: string;
        fontSize: number;
    };
    file?: string;
    method?: string;
    profile?: string;
    subtype?: string | readonly string[];
    catalogue?: string;
    role?: string;
    category?: string;
    definition?: Record<string, Json>;
    appearance?: Record<string, Json>;
    fileDefaults?: readonly DefaultRule[];
    workareaDefaults?: readonly DefaultRule[];
    viewDefaults?: readonly DefaultRule[];
    styles?: readonly StyleRule[];
}
export interface Resolution {
    values: Record<string, Json>;
    properties: {
        path: string;
        value: Json;
        origin: string;
    }[];
    diagnostics: Diagnostic[];
}
/** A theme's paint. `dark`: a dark surface. `strict`: theme colours also replace a symbol's own rendering colours.
 * `lineScale`: line and outline widths are multiplied by it. `palette`: replaces the chart series colours in order,
 * and series also get distinct dash styles and hatching (meaning never carried by colour alone). */
export interface ThemePaint {
    readonly background: string;
    readonly surface: string;
    readonly ink: string;
    readonly rule: string;
    readonly accent: string;
    readonly dark?: boolean;
    readonly strict?: boolean;
    readonly lineScale?: number;
    readonly palette?: readonly string[];
}
/** Paint and behaviour of a registered theme; undefined for `default` and unknown names. */
export declare function themeInfo(name: unknown): ThemePaint | undefined;
/** WCAG 2 contrast ratio of two #rgb or #rrggbb colours; undefined when either is not such a colour. */
export declare function contrastRatio(foreground: unknown, background: unknown): number | undefined;
/** The minimum text contrast the renderer guarantees (WCAG 2 AA, normal text). */
export declare const minimumTextContrast = 4.5;
/** Registered theme names (item 1.9); `default` sets no colours. */
export declare const themeNames: readonly string[];
/** Checks a single supplied setting using the exact generated owner/role schema. */
export declare function validateProperty(owner: string, path: string, value: Json, context?: Pick<ResolutionContext, 'role' | 'profile' | 'category'>): Diagnostic[];
/** Resolves omission without mutating source or manufacturing missing semantic facts. */
export declare function resolve(record: Record<string, Json>, owner: string, context?: ResolutionContext): Resolution;
export declare function resolveProperties(snapshot: ModelSnapshot, target: Ref, context?: {
    view?: Ref;
    appearance?: Ref;
    styles?: readonly StyleRule[];
    /** Reader display aid (see ResolutionContext.readerTheme). */
    readerTheme?: string;
}): Resolution;
export declare const previewPaths: readonly string[];
export declare function validatePreview(value: Readonly<Record<string, Json>>): Diagnostic[];
export declare function createDefaultsResolver(options: {
    defaultsVersion: string;
    styles?: readonly StyleRule[];
}): {
    resolve: (record: Record<string, Json>, owner: string, context?: ResolutionContext) => Resolution;
};
/** Author percentages are retained; this returns the logical rendered allocations. */
export declare function allocateColumnPercentages(percentages: readonly (number | null | undefined)[]): number[];
/** Parse the registered virtual CSS hooks without DOM access or network loading. */
export declare function parseStylesheet(text: string): {
    rules: StyleRule[];
    diagnostics: Diagnostic[];
};
