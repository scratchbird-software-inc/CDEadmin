import './messages-parts-en.js';
export interface GridData {
    readonly name: string;
    readonly columns: readonly {
        readonly id: string;
        readonly type: 'text' | 'number';
    }[];
    readonly rows: readonly (readonly (string | number | null)[])[];
}
/** A column is a number column when every non-empty cell in it is a number. */
export declare function gridToData(name: string, cells: readonly (readonly string[])[]): GridData;
export declare function dataToGrid(data: Pick<GridData, 'columns' | 'rows'>): string[][];
/** Opens the grid editor; `done` receives the dataset when the user applies. */
export declare function openDataGrid(host: HTMLElement, options: {
    readonly title?: string;
    readonly name?: string;
    readonly initial?: Pick<GridData, 'columns' | 'rows'>;
    readonly done: (data: GridData) => void | Promise<void>;
}): void;
