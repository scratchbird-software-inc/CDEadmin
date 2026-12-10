/** A tab: `label` is shown as given, or `key` names its catalogue entry (and the tab relabels live). */
export interface SideTab {
    readonly id: string;
    readonly label?: string;
    readonly key?: string;
    readonly count?: number;
    readonly icon?: string;
}
/** Accessible vertical navigation shared by palettes, inspector sections and navigator filters. */
export declare function sideTabs(container: HTMLElement, listLabel: string | {
    readonly key: string;
}, tabs: readonly SideTab[], selected: string, onSelect: (id: string) => void): {
    element: HTMLDivElement;
    select: (id: string) => void;
    connect(panel: HTMLElement): void;
    label(panel: HTMLElement): void;
};
