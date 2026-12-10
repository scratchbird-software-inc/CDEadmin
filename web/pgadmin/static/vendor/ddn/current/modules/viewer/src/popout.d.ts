import './messages-ui-en.js';
/**
 * Moves an existing panel into an in-page floating frame. The panel keeps its
 * DOM, listeners and state, so nothing is re-created. Docking returns the panel
 * to where it came from. (Pop-out windows were removed, designer plan D2.)
 */
export interface DetachOptions {
    /** Window and frame title. */
    readonly title: string;
    /** Stable key used to remember size and position in this browser. */
    readonly name: string;
    /** Class names for the wrapper, so ancestor-scoped panel styles still apply. */
    readonly hostClass?: string;
    readonly width?: number;
    readonly height?: number;
    /** Keys pressed inside the detached panel, so host shortcuts keep working. */
    readonly onKeydown?: (event: KeyboardEvent) => void;
    /** The panel came back (its window was closed) or left (it was removed). */
    readonly onReturn?: () => void;
}
export interface Detached {
    readonly kind: 'floating';
    readonly element: HTMLElement;
    /** Puts the panel back where it was and closes the frame. */
    dock(): void;
    focus(): void;
}
/** Detached panels of a document (for a Window menu). */
export declare function detachedPanels(document: Document): readonly Detached[];
/** Re-applies theme tokens after an interface theme change. */
export declare function floatPanel(element: HTMLElement, options: DetachOptions & {
    readonly actions?: readonly {
        label: string;
        title: string;
        run(): void;
    }[];
}): Detached;
