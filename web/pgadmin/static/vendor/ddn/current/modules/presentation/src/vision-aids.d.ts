import type { ProjectedRecord } from './project-core.js';
/** Dash style of chart series n (series 0 stays solid). */
export declare const seriesDashes: readonly string[];
/** Hatching of filled chart series n, as line directions in degrees (series 0 stays plain). */
export declare const seriesHatching: readonly (readonly number[])[];
/**
 * Dark themes on drawn surfaces. Matrices, tables, canvases and panels paint their cells with fixed light colours.
 * Under a theme marked `dark` those colours are mapped to the theme: a near-white fill becomes the surface, a light
 * grey fill (a stripe) becomes the background, dark text becomes the ink, and light lines become the line
 * colour. Mid-tone colours (series, accents, authored colours) are left alone. Other
 * themes return the entry as is.
 */
export declare function darkSurfaces(entry: ProjectedRecord): ProjectedRecord;
/**
 * Apply a high-contrast theme to one projected item: line and outline widths × lineScale; chart series colours
 * replaced by the theme's colour-blind-safe set, with a dash style per series on lines and hatching per series on
 * filled bars; other lines below 4.5:1 against the surface take the theme's line colour; text below 7:1 against the
 * theme surface takes the theme ink. Other themes return the entry as is.
 */
export declare function highContrast(entry: ProjectedRecord): ProjectedRecord;
