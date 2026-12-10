/** A connection point of an icon: a position in the icon's grid and the side its wire leaves by. */
export interface IconTerminal {
    readonly id: string;
    readonly x: number;
    readonly y: number;
    readonly side: 'north' | 'south' | 'west' | 'east';
}
/** The terminals of each icon, keyed by "library:icon"; `grid` is the icon's width and height (its viewBox). */
export declare const ICON_TERMINALS: Readonly<Record<string, {
    readonly grid: number;
    readonly terminals: readonly IconTerminal[];
}>>;
