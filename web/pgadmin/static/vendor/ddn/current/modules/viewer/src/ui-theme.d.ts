/** Interface preferences only: these tokens never enter an SBN document. */
export declare const UI_THEME_NAMES: readonly ["light", "dark", "midnight", "warm", "forest", "graphite", "contrast-light", "contrast-dark"];
export type UIThemeName = typeof UI_THEME_NAMES[number];
declare const colourTokens: readonly ["bg", "surface", "input", "text", "muted", "border", "accent", "accent-text", "danger", "shadow"];
declare const metrics: {
    readonly 'font-size': readonly [13, 10, 40];
    readonly 'control-height': readonly [32, 24, 72];
    readonly 'focus-width': readonly [2, 2, 8];
    readonly radius: readonly [12, 0, 16];
    readonly 'dialog-width': readonly [480, 280, 560];
};
type TokenName = typeof colourTokens[number] | keyof typeof metrics;
export type UIThemeToken = `--sbn-ui-${TokenName}`;
export type UITokenOverrides = Partial<Record<UIThemeToken, string | number>>;
export declare const UI_THEME_TOKEN_NAMES: readonly UIThemeToken[];
/** Install once per document without overriding any inherited theme. */
export declare function installUITheme(host: HTMLElement): void;
/** Reject unknown/unbounded values atomically; switching theme clears old overrides. */
export declare function setUITheme(host: HTMLElement, name: UIThemeName, overrides?: UITokenOverrides): void;
/**
 * Display aids. A presentation profile sets text size, control size, focus-ring width, line spacing and motion
 * together; it is independent of the colour theme, except that the two high-contrast profiles also choose a
 * high-contrast theme. "system" follows the computer: light or dark, more contrast or forced colours, and reduced
 * motion. All values are SBN's own.
 */
export declare const UI_PRESENTATION_NAMES: readonly ["system", "standard", "comfortable", "contrast-light", "contrast-dark", "low-vision", "large-targets", "reduced-motion", "compact"];
export type UIPresentationName = typeof UI_PRESENTATION_NAMES[number];
export interface UIPreferences {
    /** A theme name, or "system" (the default) to follow the computer. */
    readonly theme?: UIThemeName | 'system';
    readonly presentation?: UIPresentationName;
    /** Text size as a percentage of the profile's size, 75–300. */
    readonly textScale?: number;
    /** Focus ring width in pixels, 2–8; overrides the profile. */
    readonly focusWidth?: number;
}
export interface AppliedUIPreferences {
    readonly theme: UIThemeName;
    readonly presentation: Exclude<UIPresentationName, 'system'>;
    readonly reduceMotion: boolean;
}
/** WCAG 2 contrast ratio of two #rrggbb colours (1 to 21); the same calculation the diagram renderer uses. */
export declare function contrastRatio(foreground: string, background: string): number;
/** The colours of a theme, by token name, for checking and repair. */
export declare function uiThemeColours(name: UIThemeName): Readonly<Record<string, string>>;
/** Resolve "system" choices against the computer's settings. */
export declare function resolveUIPreferences(preferences: UIPreferences, media: (query: string) => boolean): AppliedUIPreferences;
/** Apply display preferences live: theme, profile metrics, and data-sbn-motion. Unknown or out-of-range values are rejected. */
export declare function applyUIPreferences(host: HTMLElement, preferences?: UIPreferences): AppliedUIPreferences;
/** Re-apply when the computer's settings change; returns a function that stops watching. */
export declare function watchUIPreferences(host: HTMLElement, current: () => UIPreferences, changed?: (applied: AppliedUIPreferences) => void): () => void;
export {};
