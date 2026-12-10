import './messages-parts-en.js';
export declare const paletteGroupOrder: string[];
export declare function paletteGroup(role: string): string;
/** The catalogue key for a group name from `paletteGroup` (or 'All elements'); undefined for an unknown name. */
export declare function paletteGroupKey(group: string): string | undefined;
/** The group's name in the current interface language (the English name if it has no catalogue entry). */
export declare function paletteGroupLabel(group: string): string;
