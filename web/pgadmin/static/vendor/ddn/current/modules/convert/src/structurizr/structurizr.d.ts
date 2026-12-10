import { type ConversionResult } from '../common.js';
export interface StructurizrOptions {
    /** Which view of the workspace to convert: its number counting from 1, or its key (default: the first). */
    readonly view?: number | string;
}
/** Convert one view of a Structurizr DSL workspace to DDN (the first, or the one named by `options.view`). */
export declare function fromStructurizr(source: string, options?: StructurizrOptions): ConversionResult;
