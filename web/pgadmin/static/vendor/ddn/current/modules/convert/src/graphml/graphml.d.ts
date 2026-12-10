import { type ConversionResult } from '../common.js';
export interface GraphMlOptions {
    /** Which top-level graph of the file to convert, counting from 1, or its id (default: the first). */
    readonly graph?: number | string;
}
/** Convert one graph of a GraphML file to DDN. Never throws. */
export declare function fromGraphMl(source: string, options?: GraphMlOptions): ConversionResult;
