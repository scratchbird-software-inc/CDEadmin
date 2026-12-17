/**
 * The rules of the grid settings (rendering-grid.md): sizes, columns, rows, cells and merges, for a panel grid, a record table or a matrix. `issue` reports one problem;
 * `shape` says what the grid is and what is known of it (the number of columns and rows, the fields of a table, the panel ids of a panel grid).
 */
export interface GridShape {
    kind: 'panels' | 'table' | 'matrix' | 'timeline';
    gantt?: boolean;
    columns?: number;
    rows?: number;
    ids?: Set<string>;
    fields?: readonly string[];
}
export declare function gridRules(raw: unknown, shape: GridShape, issue: (code: string, message: string) => void): void;
