import type { Json } from '@ddn/types';
/** Length of an SVG path made of M/L/H/V/C/Q/Z commands (absolute or relative); curves are sampled. */
export declare function pathLength(d: string): number;
/** Appends the SMIL for a `ddn-motion` paint record to `group`, which already holds the route path. */
export declare function appendMotion(document: Document, group: SVGGElement, route: SVGPathElement, d: string, motion: Json): void;
