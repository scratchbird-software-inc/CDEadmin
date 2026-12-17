import type { Json } from '@ddn/types';
import './messages-grid-en.js';
/** The grid panel (rendering-grid.md): a form over the `grid` settings of a view. It loads on demand; the DDN text stays the source of truth. */
type Panel = (title: string, build: (body: HTMLElement) => () => Promise<void>) => HTMLElement;
export interface GridPanelInput {
    readonly document: Document;
    readonly panel: Panel;
    /** The profile id decides what the form offers: kinds and fields for the gantt chart, merges for tables and matrices. */
    readonly profile: string;
    readonly options: {
        [key: string]: Json;
    };
    readonly commit: (options: {
        [key: string]: Json;
    }) => Promise<void>;
    /** The groups opened and closed in the viewer this session, and a way to forget them after they are written to the file. */
    readonly session?: () => {
        readonly open: readonly string[];
        readonly closed: readonly string[];
    };
    readonly forget?: () => void;
}
export declare const gridProfiles: (profile: string) => {
    gantt: boolean;
    merging: boolean;
};
export declare function openGridPanel(input: GridPanelInput): void;
export {};
